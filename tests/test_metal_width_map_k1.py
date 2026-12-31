"""Roadmap K1: continuous metal-width map accuracy on known strips, sub-grid « à mesurer » and project read."""

import pytest
from shapely import affinity
from shapely.geometry import box

from oxypanel import metal_width_map, projects
from oxypanel.model import InputError


@pytest.mark.parametrize("angle", [0, 30, 45, 90])
@pytest.mark.parametrize("width_mm", [2.5, 4.0, 6.3, 10.0, 16.0])
def test_known_strip_width_error_stays_strictly_below_displayed_step(angle, width_mm):
    """K1 acceptance criterion: on bands of known width, error < displayed grid step."""
    strip = box(40.0, 90.0, 160.0, 90.0 + width_mm)
    if angle:
        strip = affinity.rotate(strip, angle, origin=(100.0, 100.0))
    result = metal_width_map.compute(strip, 200.0, 200.0, threshold_mm=6.0)
    assert result["has_sub_grid_metal"] is False
    assert abs(result["max_measured_mm"] - width_mm) < result["step_mm"]
    assert result["image_png"].startswith("data:image/png;base64,")


def test_strip_narrower_than_grid_step_is_marked_to_measure_while_square_frame_is_not():
    """K1 acceptance criterion: narrower than grid -> « à mesurer », no false alarm on wide 90° corners."""
    # Wide 30 mm border frame on 400 x 400 mm panel: must NOT trigger sub-grid « à mesurer ».
    wide_frame = box(0, 0, 400, 400).difference(box(30, 30, 370, 370))
    clean = metal_width_map.compute(wide_frame, 400.0, 400.0, threshold_mm=8.0)
    assert clean["has_sub_grid_metal"] is False
    assert clean["min_label"] != "à mesurer"
    assert clean["min_measured_mm"] is not None
    assert abs(clean["min_measured_mm"] - 30.0) < clean["step_mm"]

    # Add a 0.4 mm bridge across the opening (narrower than step_mm ≈ 1.33 mm): must report « à mesurer ».
    thin_bridge = wide_frame.union(box(30, 199.8, 370, 200.2))
    flagged = metal_width_map.compute(thin_bridge, 400.0, 400.0, threshold_mm=8.0)
    assert flagged["has_sub_grid_metal"] is True
    assert flagged["min_label"] == "à mesurer"
    assert flagged["min_measured_mm"] is None
    assert flagged["sub_grid_count"] >= 1
    assert flagged["narrowest_position_mm"] is not None


def test_project_metal_width_map_reads_without_mutating_and_rejects_stale_revision(tmp_path):
    svg = tmp_path / "panel.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="300mm" height="400mm" viewBox="0 0 300 400">'
        '<path fill-rule="evenodd" d="M0 0H300V400H0Z M30 30H270V195H30Z M30 201H270V370H30Z"/></svg>'
    )
    root = tmp_path / "proj"
    projects.new_project(root, svg, settings={"panel_width_mm": 300, "panel_height_mm": 400, "thickness_mm": 3})
    snap = projects.analyze_project(root)
    rev = snap["project"]["active_revision"]

    result = metal_width_map.inspect_project(root, 1, expected_revision=rev)
    assert result["kind"] == "MetalWidthMap"
    assert result["revision"] == rev
    assert result["panel"] == 1
    assert result["rule"] is not None
    # Central 6 mm bridge is below the 8 mm default bridge threshold -> « below » band is non-zero.
    by_key = {b["key"]: b for b in result["bands"]}
    assert by_key["below"]["area_percent"] > 0
    assert abs(result["min_measured_mm"] - 6.0) < result["step_mm"]
    # Exact analysis findings are untouched.
    assert projects.snapshot(root)["panels"][0]["findings"] == snap["panels"][0]["findings"]

    with pytest.raises(InputError, match="révision a changé"):
        metal_width_map.inspect_project(root, 1, expected_revision="rev-stale")
