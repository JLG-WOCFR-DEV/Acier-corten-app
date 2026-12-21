"""Roadmap B2: deterministic, offline-reproducible bamboo composition recipes."""
import pytest
from shapely.geometry import box

from oxypanel import composition_recipe as cr, projects, recipe
from oxypanel.model import InputError, Settings


def _project(tmp_path):
    svg = tmp_path / "base.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="900mm" height="1800mm" viewBox="0 0 900 1800">'
        '<path fill-rule="evenodd" d="M0 0H900V1800H0Z M45 45H855V1755H45Z"/></svg>',
        encoding="utf8",
    )
    root = tmp_path / "project"
    projects.new_project(root, svg, {"panel_width_mm": 900, "panel_height_mm": 1800, "thickness_mm": 3})
    projects.analyze_project(root)
    return root


def test_deterministic_offline_replay_produces_identical_normalized_geometry():
    settings = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=3)
    params = {
        "family": "bamboo",
        "generator_version": 1,
        "seed": 42,
        "layout": "offcenter_grove",
        "cane_count": 4,
        "dense_band": "bottom",
        "opening_zone": [480, 200, 320, 420],
        "locked_zones": [[45, 1600, 120, 120]],
        "source_links": {"brief_sha256": "a" * 64, "deterministic": True},
    }
    geom1, rep1 = cr.generate_bamboo_composition(settings, params)
    geom2, rep2 = cr.generate_bamboo_composition(settings, params)
    assert geom1.wkt == geom2.wkt
    assert rep1["normalized_sha256"] == rep2["normalized_sha256"]
    assert rep1["deterministic"] is True
    assert rep1["generator_version"] == 1
    assert rep1["locked_zones_count"] == 1
    # Locked zone is guaranteed solid metal.
    assert box(45, 1600, 165, 1720).difference(geom1).area < 1e-6
    # Bottom dense band has more metal than top band where the opening window sits.
    bot, _mid, top = rep1["band_metal_ratios"]
    assert bot > top


def test_distinct_layouts_produce_distinct_silhouettes():
    settings = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=3)
    hashes = set()
    for layout in ("offcenter_grove", "vertical_curtain", "diagonal_opening"):
        _, rep = cr.generate_bamboo_composition(settings, {"family": "bamboo", "seed": 7, "layout": layout})
        hashes.add(rep["normalized_sha256"])
    assert len(hashes) == 3


def test_composition_validation_is_fail_closed():
    settings = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=3)
    with pytest.raises(InputError, match="inconnus"):
        cr.validate_composition({"unknown_key": 1}, settings)
    with pytest.raises(InputError, match="Version"):
        cr.validate_composition({"generator_version": 99}, settings)
    with pytest.raises(InputError, match="Mise en page"):
        cr.validate_composition({"layout": "spiral"}, settings)
    with pytest.raises(InputError, match="ten"):
        cr.validate_composition({"locked_zones": [[850, 0, 100, 100]]}, settings)
    with pytest.raises(InputError, match="SHA-256"):
        cr.validate_composition({"source_links": {"ai_archive_sha256": "not-a-hash"}}, settings)


def test_recipe_step_replays_and_applies_while_old_projects_stay_openable(tmp_path):
    root = _project(tmp_path)
    # Old project without recipe opens cleanly without forced adoption.
    assert recipe.public_summary(root) is None

    recipe.adopt(root)
    params = {
        "family": "bamboo",
        "generator_version": 1,
        "seed": 12,
        "layout": "diagonal_opening",
        "cane_count": 4,
        "dense_band": "bottom",
        "source_links": {"ai_archive_sha256": "b" * 64, "deterministic": False},
    }
    snap = recipe.add_step(root, "composition", 1, params)
    step = snap["recipe"]["steps"][-1]
    assert step["type"] == "composition"
    assert step["status"] == "ok"
    assert step["report"]["seed"] == 12
    assert step["report"]["source_links"]["ai_archive_sha256"] == "b" * 64

    # Re-evaluating offline produces the exact same output_sha256.
    first_sha = step["output_sha256"]
    re_eval = recipe.evaluate(root, snap["recipe"]["id"])
    assert re_eval["steps"][-1]["output_sha256"] == first_sha

    # Applying the recipe output updates the project cleanly.
    applied = recipe.apply_output(root)
    assert applied["panels"][0]["dxf_roundtrip"]["passed"] is True
