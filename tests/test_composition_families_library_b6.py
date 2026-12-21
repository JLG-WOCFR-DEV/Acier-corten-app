"""Roadmap B6: 5 composition families, 3 draws per method, interrupted draw, 2 unknown briefs,
client-file exclusion, local library provenance, independent copy, offline reopen and export.
"""
import shutil

import pytest

from oxypanel import (
    composition_library as cl,
    composition_recipe as cr,
    composition_variants as cv,
    desktop_worker,
    projects,
    recipe,
)
from oxypanel.model import InputError


def _panel_project(tmp_path, name="project"):
    svg = tmp_path / f"{name}-base.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="900mm" height="1800mm" viewBox="0 0 900 1800">'
        '<path fill-rule="evenodd" d="M0 0H900V1800H0Z M45 95H855V1685H45Z"/></svg>',
        encoding="utf8",
    )
    root = tmp_path / name
    projects.new_project(root, svg, {"panel_width_mm": 900, "panel_height_mm": 1800, "thickness_mm": 3})
    projects.analyze_project(root)
    return root


def test_five_briefs_three_draws_each_and_two_unknown_briefs_fail_closed(tmp_path):
    """B6 criterion: 5 briefs (all 5 families), 3 draws per method, plus 2 unknown briefs kept separate."""
    root = _panel_project(tmp_path)
    briefs = [
        ("bamboo", "bottom"),
        ("branches", "top"),
        ("foliage", "bottom"),
        ("waves", "center"),
        ("lattice", "none"),
    ]
    for family, dense in briefs:
        # Three distinct draws per family.
        hashes = set()
        for draw_idx, base_seed in enumerate((1, 7, 19), 1):
            res = cv.propose_composition_variants(
                root, 1, family=family, base_seed=base_seed, dense_zones=dense, cane_count=4
            )
            assert res["tried_count"] == 9
            assert len(res["variants"]) >= 1, f"{family} draw {draw_idx} produced no admissible variant"
            for card in res["variants"]:
                assert card["parameters"]["family"] == family
                assert card["layout"] in cr.FAMILY_LAYOUTS[family]
                assert "DISCONNECTED_METAL" not in card["findings_codes"]
                hashes.add(card["normalized_sha256"])
        assert len(hashes) >= 3, f"{family} did not produce distinct draws across 3 seeds"

    # Two unknown briefs fail closed cleanly without touching the project.
    before_revs = projects.load(root)[1]["revisions"]
    for unknown_family in ("art_deco", "calligraphy"):
        with pytest.raises(InputError, match="inconnue"):
            cv.propose_composition_variants(root, 1, family=unknown_family, base_seed=1)
    assert projects.load(root)[1]["revisions"] == before_revs


def test_interrupted_draw_leaves_project_and_library_clean(tmp_path, monkeypatch):
    """B6 criterion: an interrupted draw preserves the project and leaves no stray files."""
    root = _panel_project(tmp_path)
    lib_dir = tmp_path / "library"
    before_files = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())

    calls = {"n": 0}
    real_gen = cv.generate_composition

    def interrupting_gen(settings, spec):
        calls["n"] += 1
        if calls["n"] == 3:
            raise KeyboardInterrupt("Tirage interrompu")
        return real_gen(settings, spec)

    monkeypatch.setattr(cv, "generate_composition", interrupting_gen)
    with pytest.raises(KeyboardInterrupt):
        cv.propose_composition_variants(root, 1, family="waves", base_seed=1, dense_zones="center")

    after_files = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())
    assert after_files == before_files
    assert cl.list_entries(library_dir=lib_dir)["entries"] == []


def test_local_library_provenance_excludes_client_files_and_independent_copy_reopens_and_exports_offline(tmp_path):
    """B6 criterion: full provenance, zero client files in shared library, independent copy, offline reopen & export."""
    root = _panel_project(tmp_path, name="client-source-project")
    lib_dir = tmp_path / "shared-library"

    comp = cv.propose_composition_variants(root, 1, family="branches", base_seed=5, dense_zones="top", cane_count=4)
    chosen = comp["variants"][0]

    # Reject any absolute client file path inside provenance.source.
    with pytest.raises(InputError, match="chemin de fichier client"):
        cl.save_entry(
            root,
            1,
            title="Ramures client",
            parameters=chosen["parameters"],
            provenance={"source": "/home/client/secret-facade.svg", "rights": "internal_project"},
            library_dir=lib_dir,
        )

    # Save with full provenance metadata (source, rights, provider, version, duration, known_cost, attempts).
    saved = desktop_worker.dispatch(
        {
            "operation": "save_composition_library_entry",
            "path": str(root),
            "panel": 1,
            "title": "Ramures canopée nord",
            "parameters": chosen["parameters"],
            "provenance": {
                "source": "brief ramures terrasse",
                "rights": "reusable_library",
                "client_asset_consent": False,
                "provider": "oxypanel.composition",
                "duration_ms": chosen["duration_ms"],
                "known_cost_eur": None,
                "attempts": comp["tried_count"],
            },
            "library_dir": str(lib_dir),
        }
    )
    assert saved["integrity"] == "verified"
    assert saved["provenance"]["client_file_excluded"] is True
    assert saved["provenance"]["attempts"] == 9
    assert saved["provenance"]["known_cost_eur"] is None
    assert saved["provenance"]["generator_version"] == chosen["parameters"]["generator_version"]

    # Confirm no client project files leaked into the library entry folder.
    entry_files = sorted(p.name for p in (lib_dir / saved["id"]).iterdir())
    assert entry_files == ["composition.svg", "entry.json"]

    # List verifies SHA-256 integrity.
    listing = desktop_worker.dispatch({"operation": "list_composition_library", "library_dir": str(lib_dir)})
    assert len(listing["entries"]) == 1
    assert listing["entries"][0]["id"] == saved["id"]
    assert listing["entries"][0]["integrity"] == "verified"

    # Create a completely independent project copy from the library entry.
    copy_dest = tmp_path / "independent-copy"
    copied_snap = desktop_worker.dispatch(
        {
            "operation": "create_project_from_composition",
            "entry_id": saved["id"],
            "destination": str(copy_dest),
            "title": "Copie indépendante Ramures",
            "library_dir": str(lib_dir),
        }
    )
    assert copied_snap["project"]["name"] == "Copie indépendante Ramures"
    assert copied_snap["panels"][0]["dxf_roundtrip"]["passed"] is True

    # Delete BOTH the original client project AND the shared library entry to prove total independence!
    shutil.rmtree(root)
    shutil.rmtree(lib_dir)

    # Reopen the independent copy offline, replay its recipe, and export DXF + SVG offline!
    reopened = desktop_worker.dispatch({"operation": "open_project", "path": str(copy_dest)})
    assert reopened["project"]["name"] == "Copie indépendante Ramures"
    re_eval = recipe.evaluate(copy_dest, reopened["project"]["recipe_id"])
    assert re_eval["output_ready"] is True

    dxf_out = tmp_path / "offline-export.dxf"
    svg_out = tmp_path / "offline-export.svg"
    rev_id = reopened["project"]["active_revision"]
    exp_dxf = desktop_worker.dispatch(
        {
            "operation": "export_panel_dxf",
            "path": str(copy_dest),
            "panel": 1,
            "destination": str(dxf_out),
            "expected_revision": rev_id,
        }
    )
    exp_svg = desktop_worker.dispatch(
        {
            "operation": "export_panel_svg",
            "path": str(copy_dest),
            "panel": 1,
            "destination": str(svg_out),
            "expected_revision": rev_id,
        }
    )
    assert dxf_out.is_file() and exp_dxf["format"] == "dxf"
    assert svg_out.is_file() and exp_svg["format"] == "svg"
