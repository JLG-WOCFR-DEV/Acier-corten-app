import math

import pytest
from shapely.geometry import Point, box
from shapely.ops import unary_union

from oxypanel.geometry import analyze
from oxypanel.model import Settings
from oxypanel.occlusion import occlusion, privacy_sightlines


def slots(width, pitch, count, margin=10, height=1000):
    return box(0, 0, margin * 2 + pitch * count, height).difference(
        unary_union([box(margin + i * pitch, 0, margin + i * pitch + width, height) for i in range(count)]))


@pytest.mark.parametrize("thickness", [1.5, 3, 6])
def test_vertical_slots_match_the_analytic_shadow_of_their_edges(thickness):
    w, p, n = 10, 25, 19
    panel_width = 20 + p * n
    result = occlusion(slots(w, p, n), panel_width, 1000, thickness)
    assert result["angles_deg"] == [0, 30, 45, 60]
    for angle, value in zip(result["angles_deg"], result["occluded"]):
        shade = thickness * math.tan(math.radians(angle))
        assert value == pytest.approx(1 - n * max(0, w - shade) / panel_width, abs=1e-9)


def test_slots_narrower_than_the_edge_shadow_close_completely():
    # 4 mm slots in 6 mm plate: closed beyond atan(4/6) ≈ 34°.
    result = occlusion(slots(4, 20, 10), 220, 1000, 6)
    assert result["occluded"][0] < result["occluded"][1] < 1
    assert result["occluded"][2:] == [1.0, 1.0]


def test_square_on_occlusion_is_the_metal_share_and_never_falls_with_the_angle():
    holes = unary_union([Point(30 + 40 * i, 30 + 40 * j).buffer(12) for i in range(12) for j in range(24)])
    geometry = box(0, 0, 500, 1000).difference(holes)
    result = occlusion(geometry, 500, 1000, 3)
    assert result["occluded"][0] == pytest.approx(geometry.area / 500_000, abs=2e-3)
    assert result["occluded"] == sorted(result["occluded"])


def test_full_and_empty_panels():
    assert occlusion(box(0, 0, 500, 1000), 500, 1000, 3)["occluded"] == [1.0] * 4
    assert occlusion(box(0, 0, 500, 1000).difference(box(0, 0, 500, 1000)), 500, 1000, 3)["occluded"] == [0.0] * 4


def test_a_slot_on_the_left_edge_is_shaded_only_by_its_right_side():
    # Metal from x = 10 to 100: rays entering in [10 - shade, 10] are stopped, never before x = 0.
    result = occlusion(box(10, 0, 100, 100), 100, 100, 20, angles_deg=(0, 45))
    assert result["occluded"] == pytest.approx([0.9, 1.0])


def test_analysis_publishes_occlusion_with_the_panel_thickness():
    settings = Settings(panel_width_mm=500, panel_height_mm=1000, panels=1, thickness_mm=3)
    report = analyze(slots(10, 25, 19, height=1000).intersection(box(0, 0, 500, 1000)), settings)
    occluded = report["metrics"]["occlusion"]
    assert occluded["thickness_mm"] == 3 and occluded["angles_deg"] == [0, 30, 45, 60]
    assert occluded["occluded"][0] == pytest.approx(report["metrics"]["metal_area_mm2"] / 500_000, abs=1e-6)


def test_report_html_lists_occlusion_and_reads_older_reports_without_it(tmp_path):
    from oxypanel.cli import process
    from oxypanel.report import occlusion_text, write_html
    assert occlusion_text({"angles_deg": [0, 45], "occluded": [0.62, 0.734]}) == "62 % de face · 73 % à 45°"
    source = tmp_path / "plain.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 310"><rect width="200" height="310"/></svg>')
    report = process(source, tmp_path / "output", Settings(panel_width_mm=200, panel_height_mm=310))
    page = tmp_path / "review.html"
    write_html(page, report, ["<svg/>"])
    assert "<dt>Occultation</dt><dd>100 % de face · 100 % à 30° · 100 % à 45° · 100 % à 60°</dd>" in page.read_text()
    del report["panels"][0]["metrics"]["occlusion"]
    write_html(page, report, ["<svg/>"])
    assert "Occultation" not in page.read_text().split("<script")[0]


def test_height_bands_distinguish_bottom_and_eye_level_openings_at_equal_metal_share():
    # Two 900 x 1800 mm panels, both 50 % metal: A is open in the lower half (0..900 mm from bottom),
    # B is open in the upper half (900..1800 mm from bottom, eye level).
    plate = box(0, 0, 900, 1800)
    open_bottom = plate.difference(box(0, 900, 900, 1800))  # y in [900, 1800] is bottom in SVG y-down
    open_eye = plate.difference(box(0, 0, 900, 900))        # y in [0, 900] is top in SVG y-down
    occ_a = occlusion(open_bottom, 900, 1800, 3)
    occ_b = occlusion(open_eye, 900, 1800, 3)
    assert occ_a["occluded"][0] == pytest.approx(0.5, abs=1e-3)
    assert occ_b["occluded"][0] == pytest.approx(0.5, abs=1e-3)
    # Top band (1350..1800 mm from bottom): A is 100 % solid, B is 0 % solid.
    assert occ_a["height_bands"][-1]["occluded_0_deg"] == pytest.approx(1.0, abs=1e-6)
    assert occ_b["height_bands"][-1]["occluded_0_deg"] == pytest.approx(0.0, abs=1e-6)

    # Sightlines from a standing neighbour (eye 1650 mm) toward an eye-level target (1100..1700 mm):
    # same 50 % metal ratio, completely different geometric visibility!
    scene = dict(
        observer_distance_mm=3000,
        observer_eye_mm=1650,
        target_distance_mm=2000,
        target_width_mm=600,
        target_bottom_mm=1100,
        target_top_mm=1700,
    )
    view_a = privacy_sightlines([open_bottom], 900, 1800, 3, **scene)
    view_b = privacy_sightlines([open_eye], 900, 1800, 3, **scene)
    assert view_a["metal_ratio"] == pytest.approx(0.5, abs=1e-6)
    assert view_b["metal_ratio"] == pytest.approx(0.5, abs=1e-6)
    assert view_a["visible_fraction"] == pytest.approx(0.0, abs=1e-6)
    assert view_b["visible_fraction"] == pytest.approx(1.0, abs=1e-6)
    assert view_b["breakdown"]["through_cutout"] == pytest.approx(1.0, abs=1e-6)


def test_privacy_sightlines_cover_solid_panel_known_window_open_joint_post_and_frame_bypass():
    solid = box(0, 0, 900, 1800)
    # 1. Solid panel hiding the entire target -> 0 % visible.
    res_solid = privacy_sightlines(
        [solid], 900, 1800, 3,
        observer_distance_mm=2500, observer_eye_mm=1500,
        target_distance_mm=2500, target_width_mm=500, target_bottom_mm=900, target_top_mm=1500,
    )
    assert res_solid["visible_fraction"] == 0.0
    assert res_solid["occluded_fraction"] == 1.0

    # 2. Known central window (300 x 300 mm) at mid-distance (obs_dist == tgt_dist):
    # projection onto the target is 2x linear (600 x 600 mm) on a 1200 x 1200 mm target => 25 % visible!
    window = solid.difference(box(300, 750, 600, 1050))
    res_win = privacy_sightlines(
        [window], 900, 1800, 0.01,
        observer_distance_mm=2000, observer_eye_mm=900,
        target_distance_mm=2000, target_width_mm=1200, target_bottom_mm=300, target_top_mm=1500,
        grid_x=80, grid_z=80,
    )
    assert res_win["breakdown"]["through_cutout"] == pytest.approx(0.25, abs=0.02)

    # 3. Two solid panels with an 80 mm open joint crossing the line of sight -> visible through_gap;
    # adding an 80 mm opaque post closes the joint completely!
    open_joint = privacy_sightlines(
        [solid, solid], 900, 1800, 3, gap_mm=80, post_width_mm=0,
        observer_distance_mm=2000, observer_eye_mm=1300,
        target_distance_mm=2000, target_width_mm=800, target_bottom_mm=900, target_top_mm=1500,
    )
    closed_joint = privacy_sightlines(
        [solid, solid], 900, 1800, 3, gap_mm=80, post_width_mm=80,
        observer_distance_mm=2000, observer_eye_mm=1300,
        target_distance_mm=2000, target_width_mm=800, target_bottom_mm=900, target_top_mm=1500,
    )
    assert open_joint["breakdown"]["through_gap"] > 0.15
    assert open_joint["breakdown"]["through_cutout"] == 0.0
    assert closed_joint["breakdown"]["through_gap"] == 0.0
    assert closed_joint["visible_fraction"] == 0.0
    assert len(open_joint["by_panel"]) == 2

    # 4. High neighbour looking over the top edge of the panel -> around_frame > 0.
    over_top = privacy_sightlines(
        [solid], 900, 1800, 3,
        observer_distance_mm=2000, observer_eye_mm=3200,
        target_distance_mm=2000, target_width_mm=600, target_bottom_mm=1000, target_top_mm=1700,
    )
    assert over_top["breakdown"]["around_frame"] > 0.5
    assert over_top["breakdown"]["through_cutout"] == 0.0
