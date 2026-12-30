import math

import ezdxf
import numpy as np
import pytest
import shapely
from shapely.geometry import LinearRing, Point, Polygon, box
from shapely.ops import unary_union

from oxypanel.cli import process
from oxypanel import dxf
from oxypanel.dxf import INNER_LAYER, OUTER_LAYER, compare, dxf_arcs, read_dxf, write_dxf
from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg, write_svg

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


# Illustrator and Inkscape write a circle as four Bezier curves, with this handle length.
KAPPA = 0.5522847498


@pytest.mark.parametrize("radius", [3, 30, 70, 100, 250])
@pytest.mark.parametrize("drawing", ["circle", "arcs", "bezier"])
def test_a_circle_drawn_in_svg_is_exported_at_its_true_diameter(tmp_path, radius, drawing):
    x, y, r, k = 300, 400, radius, radius * KAPPA
    d = {"arcs": f"M{x-r} {y}A{r} {r} 0 1 1 {x+r} {y}A{r} {r} 0 1 1 {x-r} {y}Z",
         "bezier": f"M{x+r} {y}C{x+r} {y+k} {x+k} {y+r} {x} {y+r}S{x-r} {y+k} {x-r} {y}"
                   f"S{x-k} {y-r} {x} {y-r}S{x+r} {y-k} {x+r} {y}Z"}.get(drawing)
    hole = f'<path fill="white" d="{d}"/>' if d else f'<circle fill="white" cx="{x}" cy="{y}" r="{r}"/>'
    source = tmp_path / "hole.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="900mm" height="1800mm" viewBox="0 0 900 1800">'
                      f'<rect width="900" height="1800"/>{hole}</svg>')
    plate = read_svg(source, 900, 1800, TOLERANCE)
    path = tmp_path / "hole.dxf"
    write_dxf(path, plate, 1800, arc_tolerance_mm=ARCS)
    assert dxf_arcs(path) == {"circles": 1, "arc_segments": 0, "line_segments": 4}
    circle = ezdxf.readfile(path).modelspace().query("CIRCLE")[0]
    assert (circle.dxf.center.x, circle.dxf.center.y, circle.dxf.radius) == pytest.approx((x, 1800 - y, r), abs=2 * ARCS if drawing == "bezier" else 1e-6)
    assert compare(plate, read_dxf(path, 1800, TOLERANCE), TOLERANCE)["passed"]


def test_a_polygon_that_strays_from_its_circle_keeps_its_sides(tmp_path):
    # A drawn 24-sided opening: the middle of its sides is 0.43 mm inside the circle, beyond the tolerance.
    plate = box(0, 0, 900, 1800).difference(Point(450, 900).buffer(50, quad_segs=6))
    path = tmp_path / "polygon.dxf"
    write_dxf(path, plate, 1800, arc_tolerance_mm=ARCS)
    assert dxf_arcs(path) == {"circles": 0, "arc_segments": 0, "line_segments": 24 + 4}


@pytest.mark.parametrize("radius", [0.5, 70, 300, 2000])
def test_a_circle_is_reread_on_the_circle_itself(tmp_path, radius):
    doc = ezdxf.new("R2010")
    doc.units = 4
    doc.modelspace().add_circle((0, 0), radius)
    doc.saveas(tmp_path / "circle.dxf")
    ring = read_dxf(tmp_path / "circle.dxf", 0, TOLERANCE).exterior
    assert [math.hypot(x, y) for x, y in ring.coords] == pytest.approx([radius] * len(ring.coords))
    assert radius - ring.distance(Point(0, 0)) <= ARCS


def test_circles_that_would_touch_fall_back_to_a_faithful_file(tmp_path):
    # The coarse contours leave 0.1 mm of metal; the circles through their vertices overlap.
    turn = math.pi / 48
    def hole(x):
        return Polygon([(x + 70 * math.cos(turn * (2 * i + 1)), 900 + 70 * math.sin(turn * (2 * i + 1))) for i in range(48)])
    side = 70 * math.cos(turn)
    plate = box(0, 0, 900, 1800).difference(unary_union([hole(300), hole(300 + 2 * side + 0.1)]))
    path = tmp_path / "raw.dxf"
    write_dxf(path, plate, 1800, arc_tolerance_mm=ARCS)
    assert dxf_arcs(path)["circles"] == 2
    with pytest.raises(InputError, match="croisés"):
        read_dxf(path, 1800, TOLERANCE)
    source = tmp_path / "close.svg"
    write_svg(source, plate, 900, 1800)
    panel = process(source, tmp_path / "report", Settings())["panels"][0]
    assert panel["dxf_roundtrip"]["passed"] and panel["dxf_arcs"]["circles"] == 0


def drawn_plate(tmp_path, hole):
    source = tmp_path / "drawing.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="900mm" height="1800mm" viewBox="0 0 900 1800">'
                      f'<rect width="900" height="1800"/>{hole}</svg>')
    return read_svg(source, 900, 1800, TOLERANCE)


def inner_bulges(path):
    """(radius, sweep in degrees) of every arc of the inner contours, and their straight sides."""
    arcs, sides = [], 0
    for entity in ezdxf.readfile(path).modelspace().query(f'LWPOLYLINE[layer=="{INNER_LAYER}"]'):
        points = list(entity.get_points("xyb"))
        for (x, y, bulge), (x2, y2, _) in zip(points, points[1:] + points[:1]):
            sides += not bulge
            if bulge:
                arcs.append((math.hypot(x2 - x, y2 - y) * (1 + bulge ** 2) / (4 * abs(bulge)),
                             math.degrees(4 * math.atan(abs(bulge)))))
    return sorted(arcs), sides


@pytest.mark.parametrize("radius", [3, 5, 12, 30, 50, 200])
def test_a_drawn_slot_has_two_half_turns_and_two_sides(tmp_path, radius):
    plate = drawn_plate(tmp_path, f'<rect fill="white" x="200" y="300" width="{2 * radius}" height="900" rx="{radius}"/>')
    path = tmp_path / "slot.dxf"
    write_dxf(path, plate, 1800, arc_tolerance_mm=ARCS)
    arcs, sides = inner_bulges(path)
    assert sides == 2 and arcs == [pytest.approx((radius, 180), abs=1e-3)] * 2
    result = compare(plate, read_dxf(path, 1800, TOLERANCE), TOLERANCE)
    assert result["passed"] and result["boundary_deviation_mm"] <= TOLERANCE


def test_a_rounded_frame_and_a_keyhole_keep_their_radii(tmp_path):
    # Four quarter turns, then three quarters of a turn closed by two straight sides: written as two arcs.
    keyhole = "M 500 860 L 500 900 L 540 900 A 40 40 0 1 0 500 860 Z"
    plate = drawn_plate(tmp_path, '<rect fill="white" x="100" y="100" width="300" height="200" rx="25"/>'
                                  f'<path fill="white" d="{keyhole}"/>')
    path = tmp_path / "rounded.dxf"
    write_dxf(path, plate, 1800, arc_tolerance_mm=ARCS)
    arcs, sides = inner_bulges(path)
    assert sides == 4 + 2
    assert [a for a in arcs if a[0] < 30] == [pytest.approx((25, 90), abs=1e-3)] * 4
    assert sum(sweep for radius, sweep in arcs if radius > 30) == pytest.approx(270, abs=1e-3)
    assert all(sweep <= 180 + 1e-3 for _, sweep in arcs)
    assert compare(plate, read_dxf(path, 1800, TOLERANCE), TOLERANCE)["passed"]


@pytest.mark.parametrize("points", [
    [(1.4 * math.cos(math.pi * i / 4), 1.4 * math.sin(math.pi * i / 4)) for i in range(5)] + [(-1.4, -30), (1.4, -30)],
    [(20 * math.cos(math.pi * i / 6), 20 * math.sin(math.pi * i / 6)) for i in range(7)] + [(-20, -30), (20, -30)],
    [(0, 0), (60, 0), (80, 8), (90, 28), (90, 90), (0, 90)],
], ids=["small octagon end", "faceted end", "chamfers"])
def test_drawn_corners_are_never_rounded(tmp_path, points):
    plate = box(0, 0, 900, 1800).difference(Polygon([(450 + x, 900 + y) for x, y in points]))
    path = tmp_path / "corners.dxf"
    write_dxf(path, plate, 1800, arc_tolerance_mm=ARCS)
    assert inner_bulges(path) == ([], len(points))


def test_a_straight_side_with_rounding_noise_is_written_as_a_line(tmp_path):
    noisy = [(900, 1800 * i / 9 + 0.0) for i in range(10)]
    noisy = [(x + 1e-9 * i * (9 - i), y) for i, (x, y) in enumerate(noisy)]
    plate = Polygon([(0, 0), *noisy, (0, 1800)])
    path = tmp_path / "side.dxf"
    write_dxf(path, plate, 1800, arc_tolerance_mm=ARCS)
    assert dxf_arcs(path) == {"circles": 0, "arc_segments": 0, "line_segments": 4}


@pytest.mark.parametrize("bulge", [1e-15, 1e-9, 1e-4])
def test_a_nearly_straight_bulge_is_reread_without_loss(tmp_path, bulge):
    doc = ezdxf.new("R2010")
    doc.units = 4
    doc.modelspace().add_lwpolyline([(0, 0, 0), (900, 0, bulge), (900, 1800, 0), (0, 1800, 0)], format="xyb", close=True)
    doc.saveas(tmp_path / "side.dxf")
    west, south, east, north = read_dxf(tmp_path / "side.dxf", 0, TOLERANCE).bounds
    assert (west, south, north) == pytest.approx((0, -1800, 0)) and east == pytest.approx(900 + bulge * 900, abs=1e-6)


@pytest.mark.parametrize("sweep", [40, 180, 300])
def test_a_bulge_is_reread_on_its_arc(tmp_path, sweep):
    radius, half = 300, math.radians(sweep) / 2
    doc = ezdxf.new("R2010")
    doc.units = 4
    ends = [(radius * math.cos(half), -radius * math.sin(half)), (radius * math.cos(half), radius * math.sin(half))]
    doc.modelspace().add_lwpolyline([(*ends[0], math.tan(half / 2)), (*ends[1], 0)], format="xyb", close=True)
    doc.saveas(tmp_path / "bulge.dxf")
    ring = read_dxf(tmp_path / "bulge.dxf", 0, TOLERANCE).exterior
    assert [math.hypot(x, y) for x, y in ring.coords] == pytest.approx([radius] * len(ring.coords))
    area = radius ** 2 / 2 * (2 * half - math.sin(2 * half))
    assert Polygon(ring).area == pytest.approx(area, rel=2e-3)


def plate_with_holes(shift=0.0):
    holes = [Point(40 + 30 * i, 50).buffer(10) for i in range(4)] + [Point(40, 120 + shift).buffer(10)]
    return box(0, 0, 200, 200).difference(unary_union(holes))


def exact_deviation(original, moved, step=0.02):
    """Independent reference: both boundaries sampled every `step`, so at most `step` / 2 below the exact distance."""
    a, b = original.boundary.segmentize(step), moved.boundary.segmentize(step)
    return max(shapely.distance(shapely.points(shapely.get_coordinates(x)), y).max()
               for x, y in ((a, moved.boundary), (b, original.boundary)))


@pytest.mark.parametrize("seed", range(12))
def test_deviation_covers_the_whole_contours_and_is_never_understated(seed):
    random = np.random.default_rng(seed)
    angles = np.sort(random.uniform(0, 2 * math.pi, 40))

    def star(radii):
        return Polygon(np.c_[30 + radii * np.cos(angles), 30 + radii * np.sin(angles)])
    radii = random.uniform(8, 20, 40)
    original, moved = star(radii), star(radii + random.normal(0, [0.05, 2][seed % 2], 40))
    tolerance = 0.1
    found, exact = compare(original, moved, tolerance)["boundary_deviation_mm"], exact_deviation(original, moved)
    assert exact - 1e-9 <= found <= exact + 0.01 + tolerance / 200


@pytest.mark.parametrize("width", [0.25, 0.5, 0.8])
def test_a_deep_notch_between_two_corners_is_refused(tmp_path, width):
    # Every corner of the V lies within 0.1 mm of the plate's outline, its sides up to 100 mm away.
    plate = box(0, 0, 200, 300)
    notched = Polygon([(0, 0), (100 - width / 2, 0), (100, 299.9), (100 + width / 2, 0), (200, 0), (200, 300), (0, 300)])
    path = tmp_path / "notch.dxf"
    write_dxf(path, notched, 300)
    reread = read_dxf(path, 300)
    for pair in ((plate, reread), (reread, plate)):
        result = compare(*pair, TOLERANCE)
        assert not result["passed"]
        assert result["boundary_deviation_mm"] == pytest.approx(100, abs=0.3)


@pytest.mark.parametrize("shift,passed", [(0.0999, True), (0.09999, True), (0.10001, False), (0.1001, False)])
def test_the_published_margin_never_decides(shift, passed):
    original, moved = plate_with_holes(), plate_with_holes(shift)
    assert compare(original, moved, 0.1)["passed"] is passed


def test_identical_shapes_have_no_deviation_and_empty_ones_never_pass():
    original = plate_with_holes()
    same = compare(original, original, 0.1)
    assert same["passed"] and same["boundary_deviation_mm"] == same["symmetric_difference_mm2"] == 0
    assert not compare(Polygon(), Polygon(), 0.1)["passed"]


def test_area_between_paired_contours_matches_the_whole_overlay():
    original, moved = plate_with_holes(), plate_with_holes(0.02)
    whole = original.symmetric_difference(moved).area
    assert dxf._paired_difference(dxf._rings(original), dxf._rings(moved)) == pytest.approx(whole)
    assert compare(original, moved, 0.1)["symmetric_difference_mm2"] == pytest.approx(whole)
    # Islands inside holes belong to the region too.
    island = original.union(Point(40, 50).buffer(4)), moved.union(Point(40, 50.01).buffer(4))
    assert dxf._paired_difference(*map(dxf._rings, island)) == pytest.approx(island[0].symmetric_difference(island[1]).area)


def test_a_wrong_or_missing_pairing_falls_back_to_the_whole_overlay(monkeypatch):
    original, moved = plate_with_holes(), plate_with_holes(0.02)
    whole = original.symmetric_difference(moved).area
    assert dxf._paired_difference(dxf._rings(original), dxf._rings(box(0, 0, 200, 200))) is None
    for wrong in (None, 1e6):
        monkeypatch.setattr(dxf, "_paired_difference", lambda *_: wrong)
        result = compare(original, moved, 0.1)
        assert result["passed"] and result["symmetric_difference_mm2"] == pytest.approx(whole)


def test_a_moved_contour_is_still_refused_with_its_distance():
    original, moved = plate_with_holes(), plate_with_holes(1.0)
    refused = compare(original, moved, 0.1)
    assert not refused["passed"]
    assert refused["boundary_deviation_mm"] == pytest.approx(exact_deviation(original, moved), abs=0.011)


def test_entities_are_counted_during_the_checked_read(tmp_path):
    path = tmp_path / "counts.dxf"
    write_dxf(path, plate_with_holes(), 200, arc_tolerance_mm=TOLERANCE / 4)
    region, counts = read_dxf(path, 200, TOLERANCE, return_arcs=True)
    assert counts == dxf_arcs(path) == {"circles": 5, "arc_segments": 0, "line_segments": 4}
    assert region.equals(read_dxf(path, 200, TOLERANCE))
