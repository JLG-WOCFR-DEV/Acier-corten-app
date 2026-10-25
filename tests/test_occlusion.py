import math

import pytest
from shapely.geometry import Point, box
from shapely.ops import unary_union

from oxypanel.geometry import analyze
from oxypanel.model import Settings
from oxypanel.occlusion import occlusion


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
