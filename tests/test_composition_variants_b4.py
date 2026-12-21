"""Roadmap B4: pin/compare/derive rhythm/combine band with seam reconstruction and read-only guarantees."""
import pytest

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


def _project_files_snapshot(root):
    return sorted(
        (str(p.relative_to(root)), p.read_bytes())
        for p in root.rglob("*")
        if p.is_file()
    )


def test_compare_a_and_b_return_to_a_derive_c_and_close_changes_nothing_on_disk(tmp_path):
    root = _bamboo_project(tmp_path)
    before_proj = projects.load(root)[1]
    before_files = _project_files_snapshot(root)

    comp = cv.propose_composition_variants(root, 1, family="bamboo", base_seed=1, dense_zones="bottom", cane_count=4)
    assert len(comp["variants"]) == 2
    assert comp["density_kg_m3"] == 7850.0
    var_a, var_b = comp["variants"]
    assert var_a["consequences_vs_original"]["modified_area_mm2"] > 0
    assert var_b["consequences_vs_original"]["modified_area_mm2"] > 0

    # Derive C from A ("Varier le rythme") without touching the project.
    derived_c = cv.derive_composition_variant(
        root,
        1,
        action="vary_rhythm",
        source_parameters=var_a["parameters"],
        rhythm_step=1,
    )
    assert derived_c["action"] == "vary_rhythm"
    assert derived_c["density_kg_m3"] == 7850.0
    assert derived_c["thickness_mm"] == 3.0
    assert derived_c["variant"]["normalized_sha256"] != var_a["normalized_sha256"]
    cs = derived_c["consequences_vs_source"]
    assert cs["modified_area_mm2"] > 0
    assert 0.0 < cs["modified_area_percent"] <= 100.0
    assert isinstance(cs["piercings_delta"], int)
    assert cs["modified_bands"]
    assert cs["modified_bbox_mm"] is not None

    # A second rhythm step produces another variation deterministically.
    derived_c2 = cv.derive_composition_variant(
        root,
        1,
        action="vary_rhythm",
        source_parameters=var_a["parameters"],
        rhythm_step=2,
    )
    assert derived_c2["variant"]["normalized_sha256"] != derived_c["variant"]["normalized_sha256"]

    # Closing without applying leaves revisions, recipe and every file on disk untouched.
    after_proj = projects.load(root)[1]
    assert after_proj["active_revision"] == before_proj["active_revision"]
    assert after_proj["revisions"] == before_proj["revisions"]
    assert after_proj.get("recipe_id") is None
    assert _project_files_snapshot(root) == before_files


def test_combine_band_reconstructs_seam_passes_controls_and_replays_offline_when_applied(tmp_path):
    root = _bamboo_project(tmp_path)
    before_revs = len(projects.load(root)[1]["revisions"])

    comp = cv.propose_composition_variants(root, 1, family="bamboo", base_seed=3, dense_zones="bottom", cane_count=4)
    assert len(comp["variants"]) == 2
    var_a, var_b = comp["variants"]

    # Combine bottom of A with top of pinned B via worker dispatch.
    combined = desktop_worker.dispatch(
        {
            "operation": "derive_composition_variant",
            "path": str(root),
            "panel": 1,
            "action": "combine_band",
            "source_parameters": var_a["parameters"],
            "partner_parameters": var_b["parameters"],
            "keep_band": "bottom",
            "split_y_ratio": 0.5,
        }
    )
    assert combined["action"] == "combine_band"
    seam = combined["seam_summary"]
    assert seam["seam_y_mm"] == 900.0
    assert seam["seam_width_mm"] >= 12.0
    assert seam["keep_band"] == "bottom"
    assert seam["connected_to_frame"] is True
    assert seam["disconnected_finding"] is False
    assert "DISCONNECTED_METAL" not in combined["variant"]["findings_codes"]
    assert combined["consequences_vs_source"]["modified_area_mm2"] > 0
    assert combined["consequences_vs_partner"]["modified_area_mm2"] > 0
    assert combined["variant"]["normalized_sha256"] not in {var_a["normalized_sha256"], var_b["normalized_sha256"]}

    # Still read-only until explicit apply!
    assert len(projects.load(root)[1]["revisions"]) == before_revs

    # Apply combined composition via recipe and verify offline replay produces identical hash & DXF roundtrip.
    recipe.adopt(root)
    snap = recipe.add_step(root, "composition", 1, combined["variant"]["parameters"])
    step = snap["recipe"]["steps"][-1]
    assert step["status"] == "ok"
    assert step["report"]["combined"] is True
    assert step["report"]["normalized_sha256"] == combined["variant"]["normalized_sha256"]

    re_eval = recipe.evaluate(root, snap["recipe"]["id"])
    assert re_eval["steps"][-1]["output_sha256"] == step["output_sha256"]

    applied = recipe.apply_output(root)
    assert len(projects.load(root)[1]["revisions"]) == before_revs + 1
    assert applied["panels"][0]["dxf_roundtrip"]["passed"] is True
    assert "DISCONNECTED_METAL" not in {f["code"] for f in applied["panels"][0]["findings"]}


def test_combine_validation_is_fail_closed_and_enforces_a2_preserved_zones_and_clear_seam(tmp_path):
    settings = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=3)
    base_a = cr.validate_composition({"family": "bamboo", "generator_version": 2, "seed": 1, "layout": "offcenter_grove"}, settings)
    base_b = cr.validate_composition({"family": "bamboo", "generator_version": 2, "seed": 2, "layout": "diagonal_opening"}, settings)

    # Combine requires generator_version = 2.
    with pytest.raises(InputError, match="generator_version = 2"):
        cr.validate_composition({"generator_version": 1, "combine": {"top": base_b, "bottom": base_a}}, settings)

    # Nested combine is rejected fail-closed.
    nested = {**base_a, "combine": {"top": base_b, "bottom": base_a}}
    with pytest.raises(InputError, match="imbriquée"):
        cr.validate_composition({"generator_version": 2, "combine": {"top": nested, "bottom": base_b}}, settings)

    # Clear opening intersecting the horizontal seam rail (y=900) is refused — never cuts the seam rail!
    with pytest.raises(InputError, match="raccord horizontal"):
        cr.generate_bamboo_composition(
            settings,
            {
                "family": "bamboo",
                "generator_version": 2,
                "opening_zone": [200, 820, 300, 160],
                "opening_mode": "clear",
                "combine": {"top": base_b, "bottom": base_a, "split_y_ratio": 0.5},
            },
        )

    # A2 preserved zone with distinct original geometry blocks both vary_rhythm and combine_band.
    root = _bamboo_project(tmp_path)
    comp = cv.propose_composition_variants(root, 1, family="bamboo", base_seed=1, cane_count=4)
    var_a, var_b = comp["variants"]
    # Original panel is empty inside [150, 200, 600, 1400]; protecting that zone rejects bamboo canes entering it.
    protected = [[150, 200, 600, 1400]]
    with pytest.raises(InputError):
        cv.derive_composition_variant(
            root, 1, action="vary_rhythm", source_parameters=var_a["parameters"], preserved_zones=protected
        )
    with pytest.raises(InputError, match="protégée|modification"):
        cv.derive_composition_variant(
            root,
            1,
            action="combine_band",
            source_parameters=var_a["parameters"],
            partner_parameters=var_b["parameters"],
            keep_band="bottom",
            preserved_zones=protected,
        )
