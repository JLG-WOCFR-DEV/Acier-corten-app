import pytest
from shapely.geometry import box
from shapely.ops import unary_union

from oxypanel.geometry import analyze
from oxypanel.model import Settings


def leaf_findings(length, width):
    frame = box(0, 0, 400, 400).difference(box(20, 20, 380, 380))
    stem = box(20, 200 - width / 2, 20 + length, 200 + width / 2)
    leaf = box(20 + length, 160, 220, 240)
    panel = unary_union([frame, stem, leaf])
    report = analyze(panel, Settings(panel_width_mm=400, panel_height_mm=400, ligament_alert_mm=8))
    return [f for f in report["findings"] if f["code"] == "THIN_METAL"]


@pytest.mark.parametrize("length", [2, 5, 30])
def test_nested_leaf_neck(length):
    candidates = leaf_findings(length, 2)
    assert len(candidates) == 1
    finding = candidates[0]
    x, y = finding["position_mm"]
    assert 20 < x < 20 + length
    assert y == pytest.approx(200)
    assert finding["evidence"]["measured_width_mm"] == pytest.approx(2)


@pytest.mark.parametrize("width", [12, 80])
def test_reinforced_leaf(width):
    assert not leaf_findings(30, width)


def test_notch_away_from_stem_midpoint_is_measured():
    frame = box(0, 0, 400, 400).difference(box(20, 20, 380, 380))
    stem = box(20, 197, 50, 203).difference(box(26, 198, 31, 205))
    report = analyze(
        unary_union([frame, stem, box(50, 160, 220, 240)]),
        Settings(panel_width_mm=400, panel_height_mm=400, ligament_alert_mm=8),
    )
    neck = next(f for f in report["findings"] if f["code"] == "THIN_METAL")
    assert neck["evidence"]["measured_width_mm"] == pytest.approx(1)
    assert 26 <= neck["position_mm"][0] <= 31


@pytest.mark.parametrize("half_notch", [1, 2, 4, 8])
def test_opposing_v_notches(half_notch):
    from shapely.geometry import Polygon

    frame = box(0, 0, 400, 400).difference(box(20, 20, 380, 380))
    y = 200
    stem = box(20, 180, 60, 220)
    for sign in (-1, 1):
        stem = stem.difference(
            Polygon([(40 - half_notch, y + 20 * sign), (40, y + sign), (40 + half_notch, y + 20 * sign)])
        )
    report = analyze(
        unary_union([frame, stem, box(60, 160, 220, 240)]),
        Settings(panel_width_mm=400, panel_height_mm=400, ligament_alert_mm=8),
    )
    assert any(
        f["code"] == "THIN_METAL"
        and f["evidence"].get("measured_width_mm") == pytest.approx(2)
        and f["position_mm"] == pytest.approx([40, 200])
        for f in report["findings"]
    )


def test_width_equal_to_threshold_does_not_imply_disconnection():
    frame = box(0, 0, 400, 400).difference(box(20, 20, 380, 380))
    report = analyze(
        unary_union([frame, box(20, 196, 50, 204), box(50, 160, 220, 240)]),
        Settings(panel_width_mm=400, panel_height_mm=400, ligament_alert_mm=8),
    )
    assert not {"THIN_METAL", "EROSION_DISCONNECTION"} & {f["code"] for f in report["findings"]}


@pytest.mark.parametrize("half_width", [4, 8])
def test_single_v_notch_against_a_flat_bank(half_width):
    from shapely.geometry import Polygon

    frame = box(0, 0, 400, 400).difference(box(20, 20, 380, 380))
    notch = Polygon([(40-half_width,220), (40,182), (40+half_width,220)])
    shape = unary_union([frame, box(20,180,60,220).difference(notch), box(60,160,220,240)])
    report = analyze(shape, Settings(panel_width_mm=400,panel_height_mm=400,ligament_alert_mm=8))
    assert any(f["code"]=="THIN_METAL" and f["position_mm"]==pytest.approx([40,181])
               and f["evidence"].get("measured_width_mm")==pytest.approx(2) for f in report["findings"])
