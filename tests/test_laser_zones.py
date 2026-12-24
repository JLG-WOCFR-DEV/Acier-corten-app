"""Roadmap F3: what is measured by zone, its threshold, and what no rule covers."""

from pathlib import Path

import pytest
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from test_format_adaptation import _project
from test_supplier_questions import complete_v7

from oxypanel import projects, workshop_profile as workshop
from oxypanel.desktop_worker import dispatch
from oxypanel.geometry import analysis_rules, analyze
from oxypanel.laser_zones import FREE_RATIO, inspect
from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg

BAMBOO = (Path(__file__).parents[1] / "benchmarks/claustras-oxymax/raster/recherche-renforts-2026-12-16"
          / "reprises/03-bambou/03-bambou-renforce.svg")
SQUARE = Settings(panel_width_mm=400, panel_height_mm=400, panels=1, thickness_mm=3)


def _rules(settings=SQUARE, **measured):
    profile = workshop.upgrade_v7(workshop.default_profile())
    for key, value in measured.items():
        profile["rules"][key]["measurement"] = value
    return analysis_rules(settings, workshop=workshop.validate(profile))


def test_a_straight_bridge_is_measured_with_its_free_length():
    # Two slots of 200 mm, 10 mm of metal between them, and a round hole further away.
    plate = box(0, 0, 400, 400) - box(100, 100, 300, 120) - box(100, 130, 300, 150) - Point(200, 300).buffer(20)
    report = inspect(plate, SQUARE, _rules())
    narrowest = report["narrowest"]
    assert narrowest["width_mm"] == pytest.approx(10) and narrowest["between"] == "cuts"
    x, y = narrowest["position_mm"]
    assert 100 <= x <= 300 and y == pytest.approx(125)
    # The edge counts as facing up to FREE_RATIO × the width: a little round both ends of the slot.
    assert narrowest["free_length_mm"] == pytest.approx(200, abs=2 * FREE_RATIO * 10 + 1)
    # 200 mm of length asks for the long bridge, not the short one.
    assert narrowest["threshold_mm"] == _rules()["long_bridges"]["threshold_mm"] == 12
    assert narrowest["level"] == "crossed" and narrowest["rule"]["status"] == "provisional"
    assert report["piercing"]["closed_contours"] == 4 and report["piercing"]["openings"] == 3


def test_a_neck_along_one_contour_is_found():
    bow = Polygon([(100, 100), (300, 100), (300, 300), (205, 200), (100, 300)])
    hourglass = box(0, 0, 400, 400) - box(0, 150, 190, 250) - box(196, 150, 400, 250)
    report = inspect(hourglass, SQUARE, _rules())
    assert report["narrowest"]["between"] == "neck"
    assert report["narrowest"]["width_mm"] == pytest.approx(6, abs=1e-6)
    assert report["narrowest"]["position_mm"] == pytest.approx([193, 200], abs=51)
    assert inspect(box(0, 0, 400, 400) - bow, SQUARE, _rules())["narrowest"]["between"] == "edge"


def test_the_bamboo_keeps_its_density_warning_once_its_necks_are_fixed():
    geometry = read_svg(BAMBOO, 400, 400, SQUARE.tolerance_mm)
    rules = _rules()
    report, analysis = inspect(geometry, SQUARE, rules), analyze(geometry, SQUARE, rules)
    density = report["density"]
    assert density["value_m_per_m2"] == pytest.approx(64.9, abs=0.05)
    assert density["value_m_per_m2"] == analysis["metrics"]["flatness"]["max_local_cut_density_m_per_m2"]
    assert density["limit_m_per_m2"] == 60 and density["level"] == "crossed"
    assert density["rule"]["status"] == "provisional" and "Estimation" in density["note"]
    # Its metal holds the bridge threshold: the two readings do not cancel each other.
    assert report["narrowest"]["width_mm"] >= rules["bridges"]["threshold_mm"]
    assert max(z["density_m_per_m2"] for z in report["zones"]) == density["value_m_per_m2"]
    assert report["piercing"]["closed_contours"] == analysis["metrics"]["closed_cut_contours"] == 21
    # No workshop rule: nothing is called sufficient.
    assert report["piercing"]["counts"] == {"enough": 0, "short": 0, "unknown": 20}
    assert report["piercing"]["rule"] is None


def test_a_declared_clearance_judges_each_opening():
    plate = box(0, 0, 400, 400) - Point(100, 100).buffer(3) - Point(300, 300).buffer(30)
    rules = _rules(lead_in={"unit": "mm", "value": 5})
    piercing = inspect(plate, SQUARE, rules)["piercing"]
    assert piercing["counts"] == {"enough": 1, "short": 1, "unknown": 0}
    assert piercing["smallest"][0]["clearance_mm"] == pytest.approx(3, abs=0.03)
    assert piercing["smallest"][0]["position_mm"] == pytest.approx([100, 100], abs=0.5)
    found = [f for f in analyze(plate, SQUARE, rules)["findings"] if f["code"] == "LEAD_IN_CLEARANCE"]
    assert len(found) == 1 and found[0]["evidence"]["threshold_mm"] == 5
    assert not [f for f in analyze(plate, SQUARE, _rules())["findings"] if f["code"] == "LEAD_IN_CLEARANCE"]


def test_a_declared_slot_width_is_checked_on_slots_only():
    plate = box(0, 0, 400, 400) - box(100, 100, 200, 104) - Point(300, 300).buffer(2)
    codes = [f["code"] for f in analyze(plate, SQUARE, _rules(slots={"unit": "mm", "value": 5}))["findings"]]
    assert codes.count("NARROW_SLOT") == 1


def test_a_confirmed_rule_names_its_source():
    profile = complete_v7()
    profile["rules"]["cut_density"]["measurement"] = {"unit": "m/m2", "value": 80}
    for row in profile["rules"].values():
        row["domain"] = {"grade": "S355J2WP", "thickness_mm": 3, "process": "laser_fibre"}
    profile["rules"]["process"]["measurement"] = {"process": "laser_fibre"}
    from oxypanel.mechanical_case import Material

    rules = analysis_rules(SQUARE, workshop=workshop.validate(profile), material=Material(grade="S355J2WP"))
    report = inspect(affinity.translate(box(0, 0, 400, 400) - Point(200, 200).buffer(20), 0, 0), SQUARE, rules)
    assert report["piercing"]["rule"]["status"] == "confirmed"
    assert report["narrowest"]["rule"]["label"] == "profil atelier, confirmé"


def test_zones_cover_the_panel_and_reading_changes_nothing(tmp_path):
    folder = _project(tmp_path)
    before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    report = dispatch({"operation": "inspect_laser_zones", "path": str(folder), "panel": 1})
    assert {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()} == before
    area = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in (z["bounds_mm"] for z in report["zones"]))
    assert area == pytest.approx(900 * 1800) and len({z["id"] for z in report["zones"]}) == len(report["zones"])
    assert sum(z["openings"] for z in report["zones"]) == report["piercing"]["openings"]
    with pytest.raises(InputError):
        dispatch({"operation": "inspect_laser_zones", "path": str(folder), "panel": 2})
    with pytest.raises(InputError):
        dispatch({"operation": "inspect_laser_zones", "path": str(folder), "panel": 1, "expected_revision": "autre"})
    _, project = projects.load(folder)
    project["dirty"] = True
    projects.save(folder, project)
    with pytest.raises(InputError):
        dispatch({"operation": "inspect_laser_zones", "path": str(folder), "panel": 1})
