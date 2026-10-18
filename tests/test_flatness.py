import json
import time

import pytest
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from oxypanel.flatness import DEFAULTS, flatness
from oxypanel.geometry import analyze
from oxypanel.model import Settings

PLATE = box(0, 0, 900, 1800)


def codes(findings):
    return {f["code"] for f in findings}


def test_solid_plate_matches_the_closed_form_beam():
    settings = Settings(thickness_mm=3)
    metrics, findings = flatness(PLATE, settings)
    q = DEFAULTS["wind_pressure_kN_m2"] * 1e-3 * 1800  # N/mm along the 900 mm span
    inertia = 1800 * 3**3 / 12
    expected_deflection = 5 * q * 900**4 / (384 * DEFAULTS["E_MPa"] * inertia)
    expected_stress = q * 900**2 / 8 / (1800 * 3**2 / 6)
    posts = metrics["supports"]["vertical_edges"]
    assert posts["deflection_mm"] == pytest.approx(expected_deflection, rel=0.01)
    assert posts["max_stress_MPa"] == pytest.approx(expected_stress, rel=0.01)
    assert posts["critical_mm"] == pytest.approx(450, abs=5)
    assert metrics["max_local_open_percent"] == pytest.approx(0, abs=1e-9)
    assert findings == []


def test_vertical_stems_leave_only_the_borders_to_carry_the_wind():
    # 45 mm frame, then 10 mm vertical stems every 60 mm: between two posts the
    # bending moment crosses the plate through the top and bottom borders only.
    stems = unary_union([box(x, 45, x + 10, 1755) for x in range(75, 830, 60)])
    frame = PLATE.difference(box(45, 45, 855, 1755))
    metrics, findings = flatness(frame.union(stems), Settings(thickness_mm=3))
    posts = metrics["supports"]["vertical_edges"]
    assert posts["yield_ratio"] > 1
    assert "WIND_YIELD" in codes(findings)
    # Spanning top to bottom instead, the stems carry the load.
    assert metrics["supports"]["horizontal_edges"]["max_stress_MPa"] < posts["max_stress_MPa"] * 10


def test_thicker_plate_relieves_the_same_motif():
    stems = unary_union([box(x, 45, x + 10, 1755) for x in range(75, 830, 60)])
    shape = PLATE.difference(box(45, 45, 855, 1755)).union(stems)
    thin, _ = flatness(shape, Settings(thickness_mm=3))
    thick, findings = flatness(shape, Settings(thickness_mm=10))
    ratio = thin["supports"]["vertical_edges"]["max_stress_MPa"] / thick["supports"]["vertical_edges"]["max_stress_MPa"]
    assert ratio == pytest.approx((10 / 3) ** 2, rel=0.01)
    assert "WIND_YIELD" not in codes(findings)


def test_dense_cuts_on_thin_plate_risk_thermal_warping():
    holes = unary_union([Point(300 + 6 * i, 600 + 6 * j).buffer(2) for i in range(40) for j in range(40)])
    shape = PLATE.difference(holes)
    thin, thin_findings = flatness(shape, Settings(thickness_mm=2))
    assert "CUT_DENSITY" in codes(thin_findings)
    x, y = thin["max_local_cut_density_at_mm"]
    assert 300 <= x <= 540 and 600 <= y <= 840
    _, thick_findings = flatness(shape, Settings(thickness_mm=20))
    assert "CUT_DENSITY" not in codes(thick_findings)


def test_a_section_without_metal_reports_unbounded_values_as_json_null():
    # Two pieces side by side: no metal crosses x = 450.
    split = box(0, 0, 440, 1800).union(box(460, 0, 900, 1800))
    metrics, findings = flatness(split, Settings())
    posts = metrics["supports"]["vertical_edges"]
    assert posts["deflection_mm"] is None and posts["yield_ratio"] is None
    assert "WIND_YIELD" in codes(findings)
    json.dumps({"metrics": metrics, "findings": findings}, allow_nan=False)


def test_analysis_carries_flatness_metrics_and_stays_fast_on_dense_motifs():
    holes = unary_union([Point(15 + x * 21.75, 15 + y * 22.1).buffer(4) for x in range(40) for y in range(80)])
    shape = PLATE.difference(holes)
    started = time.perf_counter()
    metrics, _ = flatness(shape, Settings())
    assert time.perf_counter() - started < 3
    assert metrics["raster_step_mm"] <= 2.1
    report = analyze(PLATE, Settings())
    assert report["metrics"]["flatness"]["handling"] == "two_people"
    assert report["metrics"]["flatness"]["mass_kg"] == pytest.approx(report["metrics"]["mass_kg"])
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize("width,length", [(12, 400), (20, 600)])
def test_a_tongue_wider_than_the_bridge_rule_still_bends_by_hand(width, length):
    # Audit D1: wider than the 8 mm bridge, so not thin metal, yet 50 N at its tip bends it.
    tongue = PLATE.difference(box(100, 100, 800, 1700)).union(box(450 - width / 2, 100, 450 + width / 2, 100 + length))
    report = analyze(tongue, Settings())
    rows = [f for f in report["findings"] if f["code"] == "CANTILEVER"]
    assert len(rows) == 1 and "THIN_METAL" not in codes(report["findings"])
    evidence = rows[0]["evidence"]
    assert evidence["root_width_mm"] == pytest.approx(width, abs=0.5)
    assert evidence["stress_MPa"] == pytest.approx(6 * 50 * length / (width * 9), rel=0.05)


def test_overlapping_teeth_do_not_carry_the_wind_between_posts():
    # Audit D2: teeth overlap every column, but only the two 40 mm rails cross the span.
    frame = PLATE.difference(box(40, 40, 860, 1760))
    teeth = [box(x, 40, x + 30, 900) for x in range(60, 840, 40)] + [box(x + 20, 940, x + 50, 1760) for x in range(60, 820, 40)]
    metrics, findings = flatness(unary_union([frame, *teeth]), Settings())
    posts = metrics["supports"]["vertical_edges"]
    assert posts["yield_ratio"] > 2
    assert posts["all_metal_max_stress_MPa"] < 355
    assert "WIND_YIELD" in codes(findings)


def test_tapered_leaf_tips_are_not_cantilever_alarms():
    leaves = unary_union([PLATE.difference(box(45, 45, 855, 1755))] +
                         [Polygon([(450, 45), (520, 300), (450, 400), (380, 300)])])
    _, findings = flatness(leaves, Settings(), thin_metal_mm=8)
    assert "CANTILEVER" not in codes(findings)
