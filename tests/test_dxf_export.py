import math

import ezdxf
import pytest
from shapely.geometry import LinearRing, Point, Polygon, box
from shapely.ops import unary_union

from oxypanel.cli import process
from oxypanel import dxf
from oxypanel.dxf import INNER_LAYER, OUTER_LAYER, compare, dxf_arcs, read_dxf, write_dxf
from oxypanel.model import Settings
from oxypanel.svg import write_svg

TOLERANCE = 0.15
ARCS = TOLERANCE / 4


def entities(path):
    return list(ezdxf.readfile(path).modelspace())


def test_inner_contours_are_cut_before_the_outer_one_on_their_own_layers(tmp_path):
    holes = [box(x, y, x + 40, y + 40) for x in (100, 500) for y in (100, 900, 1500)]
    plate = box(0, 0, 900, 1800).difference(unary_union(holes))
    path = tmp_path / "panel.dxf"
    write_dxf(path, plate, 1800)
    found = entities(path)
    assert [e.dxf.layer for e in found] == [INNER_LAYER] * 6 + [OUTER_LAYER]
    # Physical orientation: holes clockwise, outer contour counter-clockwise (constant kerf side).
    rings = [LinearRing([(x, y) for x, y, *_ in e.get_points()]) for e in found]
    assert [ring.is_ccw for ring in rings] == [False] * 6 + [True]
    # Serpentine from the bottom of the physical sheet (y up): first band left to right.
    first = [Polygon([(x, y) for x, y, *_ in e.get_points()]).centroid for e in found[:2]]
    assert first[0].y < 300 and first[0].x < first[1].x
    assert compare(plate, read_dxf(path, 1800, TOLERANCE), TOLERANCE)["passed"]


def test_without_arc_tolerance_the_vertices_are_written_as_they_are(tmp_path):
    plate = box(0, 0, 900, 1800).difference(Point(450, 900).buffer(50, quad_segs=32))
    path = tmp_path / "mechanical.dxf"
    write_dxf(path, plate, 1800)
    assert dxf_arcs(path) == {"circles": 0, "arc_segments": 0, "line_segments": 128 + 4}
    assert compare(plate, read_dxf(path, 1800), 0.01)["passed"]


def test_round_holes_become_native_circles_at_their_physical_position(tmp_path):
    plate = box(0, 0, 900, 1800).difference(Point(200, 300).buffer(25, quad_segs=24))
    path = tmp_path / "circles.dxf"
    write_dxf(path, plate, 1800, arc_tolerance_mm=ARCS)
    circle = ezdxf.readfile(path).modelspace().query("CIRCLE")[0]
    assert circle.dxf.layer == INNER_LAYER
    assert (circle.dxf.center.x, circle.dxf.center.y) == pytest.approx((200, 1500), abs=0.01)
    assert circle.dxf.radius == pytest.approx(25, abs=0.05)
    assert compare(plate, read_dxf(path, 1800, TOLERANCE), TOLERANCE)["passed"]


def test_arc_runs_become_bulges_within_three_quarters_of_the_tolerance(tmp_path):
    # Slots with large rounded ends: straight sides stay lines, ends become arcs.
    slots = unary_union([Point(x, y).buffer(30, quad_segs=32).union(box(x - 30, y, x + 30, y + 300))
                         .union(Point(x, y + 300).buffer(30, quad_segs=32)) for x in (200, 450, 700) for y in (300, 1000)])
    plate = box(0, 0, 900, 1800).difference(slots)
    path = tmp_path / "slots.dxf"
    write_dxf(path, plate, 1800, arc_tolerance_mm=ARCS)
    counts = dxf_arcs(path)
    assert counts["arc_segments"] >= 12 and counts["line_segments"] < 100
    result = compare(plate, read_dxf(path, 1800, TOLERANCE), TOLERANCE)
    assert result["passed"] and result["boundary_deviation_mm"] <= 0.75 * TOLERANCE


def test_a_contour_whose_arc_would_cross_itself_keeps_its_vertices(tmp_path):
    # A thin crescent: both sides lie on nearly the same circle, closer than the arc tolerance.
    outer = [(450 + 100 * math.cos(a), 900 + 100 * math.sin(a)) for a in [math.pi * i / 40 for i in range(41)]]
    inner = [(450 + 99.95 * math.cos(a), 900 + 99.95 * math.sin(a)) for a in [math.pi * i / 40 for i in range(40, -1, -1)]]
    crescent = Polygon(outer + inner)
    assert crescent.is_valid
    plate = box(0, 0, 900, 1800).difference(crescent)
    path = tmp_path / "crescent.dxf"
    write_dxf(path, plate, 1800, arc_tolerance_mm=ARCS)
    assert compare(plate, read_dxf(path, 1800, TOLERANCE), TOLERANCE)["passed"]


def test_workshop_report_publishes_arc_counts_and_an_exact_reread(tmp_path):
    holes = unary_union([Point(100 + 70 * i, 200 + 70 * j).buffer(20, quad_segs=24) for i in range(11) for j in range(22)])
    source = tmp_path / "holes.svg"
    write_svg(source, box(0, 0, 900, 1800).difference(holes), 900, 1800)
    report = process(source, tmp_path / "report", Settings())
    panel = report["panels"][0]
    assert panel["dxf_roundtrip"]["passed"]
    assert panel["dxf_arcs"]["circles"] == 242
    assert panel["dxf_arcs"]["line_segments"] == 4


def plate_with_holes(shift=0.0):
    holes = [Point(40 + 30 * i, 50).buffer(10) for i in range(4)] + [Point(40, 120 + shift).buffer(10)]
    return box(0, 0, 200, 200).difference(unary_union(holes))


def test_contour_pairs_bound_the_distance_between_boundaries():
    original = plate_with_holes()
    # Same outline but one hole moved: the only pairs that bound it are the true ones.
    moved = plate_with_holes(0.02)
    exact = original.boundary.hausdorff_distance(moved.boundary)
    assert dxf._paired_deviation(original, moved) == pytest.approx(exact)
    assert dxf._paired_deviation(original, original) == 0


def test_a_contour_count_that_differs_has_no_pairing():
    assert dxf._paired_deviation(plate_with_holes(), box(0, 0, 200, 200)) is None
    assert dxf._paired_deviation(Polygon(), Polygon()) is None


def test_exact_distance_decides_when_the_pairs_cannot_accept(monkeypatch):
    original = plate_with_holes()
    moved = plate_with_holes(0.02)
    # Two nearby contours paired the wrong way give a large bound: the faithful file stays accepted.
    monkeypatch.setattr(dxf, "_paired_deviation", lambda *_: 3.0)
    accepted = compare(original, moved, 0.1)
    assert accepted["passed"]
    assert accepted["boundary_deviation_mm"] == pytest.approx(0.02)
    monkeypatch.setattr(dxf, "_paired_deviation", lambda *_: None)
    assert compare(original, moved, 0.1)["passed"]


def test_a_moved_contour_is_still_refused_with_its_exact_distance():
    original = plate_with_holes()
    moved = plate_with_holes(1.0)
    refused = compare(original, moved, 0.1)
    assert not refused["passed"]
    assert refused["boundary_deviation_mm"] == pytest.approx(original.boundary.hausdorff_distance(moved.boundary))

