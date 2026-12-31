"""Roadmap B3: v2 opening rule, bounded variant generation, silhouette dedup and A2 protection."""
import json
import sys

import pytest
from shapely.affinity import translate
from shapely.geometry import box

from oxypanel import composition_recipe as cr, composition_variants as cv, desktop_worker, projects, recipe
from oxypanel.model import InputError, Settings


def _bamboo_project(tmp_path):
    svg = tmp_path / "base.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="900mm" height="1800mm" viewBox="0 0 900 1800">'
        '<path fill-rule="evenodd" d="M0 0H900V1800H0Z M45 95H855V1685H45Z"/></svg>',
        encoding="utf8",
    )
    root = tmp_path / "project"
    projects.new_project(root, svg, {"panel_width_mm": 900, "panel_height_mm": 1800, "thickness_mm": 3})
    projects.analyze_project(root)
    return root


def test_v1_replay_stays_identical_and_v2_clear_opening_enforces_zero_metal_without_cutting_bindings():
    settings = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=3)
    # Reference v1 seed 42 hash from 21 December verification must remain exact.
    _, rep_v1 = cr.generate_bamboo_composition(
        settings,
        dict(
            family="bamboo",
            generator_version=1,
            seed=42,
            layout="offcenter_grove",
            cane_count=4,
            dense_band="bottom",
            opening_zone=[480, 200, 320, 420],
            locked_zones=[[45, 1600, 120, 120]],
            source_links={"brief_sha256": "a" * 64, "deterministic": True},
        ),
    )
    # The fingerprint reads every decimal of the outline, and the last ones follow the system: same area on both.
    assert rep_v1["normalized_sha256"] == {
        "darwin": "e6ed812f339d7625fd76607822fe7c8d7c1aa54bec71419982615b86b5dce3f3",
    }.get(sys.platform, "bce28c6155c06699a4d4880495659743381e55d057de1164f90b1e58eca856e5")
    assert rep_v1["opening_mode"] == "leafless"
    assert rep_v1["opening_zone_metal_mm2"] == pytest.approx(23308.8794, rel=1e-4)

    # Requesting clear opening on v1 is refused fail-closed.
    with pytest.raises(InputError, match="generator_version = 2"):
        cr.validate_composition({"generator_version": 1, "opening_zone": [480, 180, 300, 320], "opening_mode": "clear"}, settings)

    # On v2, a clear window crossed by a binding (y = 612) is refused — never auto-cuts a binding!
    with pytest.raises(InputError, match="aucune attache"):
        cr.generate_bamboo_composition(
            settings,
            dict(
                family="bamboo",
                generator_version=2,
                seed=42,
                layout="offcenter_grove",
                opening_zone=[480, 200, 320, 420],
                opening_mode="clear",
            ),
        )

    # On v2, a clear window away from bindings produces 0.0 mm² of metal inside the rectangle.
    geom_v2, rep_v2 = cr.generate_bamboo_composition(
        settings,
        dict(
            family="bamboo",
            generator_version=2,
            seed=42,
            layout="offcenter_grove",
            opening_zone=[480, 180, 300, 320],
            opening_mode="clear",
        ),
    )
    assert rep_v2["opening_mode"] == "clear"
    assert rep_v2["opening_zone_metal_mm2"] == 0.0
    assert geom_v2.intersection(box(480, 180, 780, 500)).area <= cr.CLEAR_OPENING_AREA_TOLERANCE_MM2


def test_translation_aligned_silhouette_rejects_pure_translation_and_keeps_distinct_same_density():
    motif_a = box(100, 100, 150, 500).union(box(150, 250, 250, 300))
    translated = translate(motif_a, xoff=180, yoff=90)
    assert cv.translation_aligned_silhouette_distance(motif_a, translated) == 0.0

    # Same area & same vertical density, completely different shape -> high silhouette distance!
    distinct = box(100, 100, 150, 500).union(box(100, 100, 200, 150))
    assert cv.translation_aligned_silhouette_distance(motif_a, distinct) > cv.SILHOUETTE_MIN_DISTANCE


def test_propose_composition_variants_is_read_only_deterministic_and_surfaces_rejections(tmp_path):
    root = _bamboo_project(tmp_path)
    before_proj = (root / "project.json").read_bytes()

    # Add a D11 study arbitration to verify it propagates into the B3 response.
    (root / "cutting-brief.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "kind": "CuttingBrief",
                "prompt": "Bambou lumineux",
                "spec": {
                    "width_mm": 900,
                    "height_mm": 1800,
                    "thickness_mm": 3,
                    "bridge_mm": 3,
                    "hole_mm": 3,
                    "border_mm": 45,
                    "tolerance_mm": 0.5,
                    "process": "laser",
                    "material": "corten",
                    "supplier": "oxymax",
                },
                "arbitration": {
                    "schema_version": 1,
                    "code": "open_area_conflict",
                    "choice": "explore_study",
                    "author": "Jérôme",
                    "reason": "Étude lumineuse",
                    "decided_utc": "2026-12-21T12:00:00Z",
                    "before": {"target_percent": 30, "tolerance_points": 5, "min_open_percent": 65},
                    "after": {"target_percent": 30, "tolerance_points": 5, "min_open_percent": 65},
                    "unit": "%",
                    "rule_reference": {
                        "rule": "open_area",
                        "status": "provisional",
                        "max_open_percent": 50,
                        "source": "Repère provisoire",
                    },
                    "scope_key": "scope",
                },
            }
        )
    )

    res1 = desktop_worker.dispatch(
        {
            "operation": "propose_composition_variants",
            "path": str(root),
            "panel": 1,
            "family": "bamboo",
            "base_seed": 1,
            "dense_zones": "left",
        }
    )
    res2 = desktop_worker.dispatch(
        {
            "operation": "propose_composition_variants",
            "path": str(root),
            "panel": 1,
            "family": "bamboo",
            "base_seed": 1,
            "dense_zones": "left",
        }
    )
    # Strictly read-only: project.json untouched, no recipe created.
    assert (root / "project.json").read_bytes() == before_proj
    assert recipe.public_summary(root) is None

    # Deterministic ordering, witness + at most 2 alternatives, 9 tried, D11 Étude preserved, dense_zones='left' explained.
    assert res1["tried_count"] == 9
    assert 1 <= len(res1["variants"]) <= 2
    assert [v["id"] for v in res1["variants"]] == [v["id"] for v in res2["variants"]]
    assert res1["study_arbitration"]["choice"] == "explore_study"
    assert "indication d’image" in res1["dense_zone_note"]
    assert len(res1["variants"]) + len(res1["rejected"]) == 9

    # Protected drawing zone covering empty interior of the base frame causes all bamboo candidates
    # that draw metal into that zone to be explicitly rejected — never silently overwritten!
    strict_res = desktop_worker.dispatch(
        {
            "operation": "propose_composition_variants",
            "path": str(root),
            "panel": 1,
            "family": "bamboo",
            "base_seed": 1,
            "preserved_zones": [[400, 600, 100, 40]] ,  # Covers horizontal binding y=612 where base panel is empty void!
        }
    )
    assert len(strict_res["variants"]) == 0
    assert len(strict_res["rejected"]) == 9
    assert all(r["category"] == "constraint" for r in strict_res["rejected"])

    # Applying a chosen variant via recipe pipeline succeeds and updates the project cleanly.
    chosen = res1["variants"][0]
    recipe.adopt(root)
    recipe.add_step(root, "composition", 1, chosen["parameters"])
    applied = recipe.apply_output(root, panel=1)
    assert applied["panels"][0]["dxf_roundtrip"]["passed"] is True
