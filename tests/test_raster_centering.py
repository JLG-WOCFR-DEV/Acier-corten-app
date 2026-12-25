"""The traced contour sits on the edge that was drawn, not on the outer corner of each pixel step."""

import numpy as np
import pytest
import shapely
from PIL import Image, ImageDraw
from shapely import affinity
from shapely.geometry import Point, Polygon, box

from oxypanel import raster
from oxypanel.geometry import _stepped_contours, polygons
from oxypanel.raster_centering import _successors, _untangle, _walk, center
from oxypanel.svg import read_svg

SIDE, FINE = 400, 8
MIDDLE = (200.3, 199.7)
SHAPES = {
    "straight bar": box(60, 190, 340, 210),
    "bar at 15 degrees": affinity.rotate(box(60, 190, 340, 210), 15, origin=MIDDLE),
    "bar at 30 degrees": affinity.rotate(box(60, 190, 340, 210), 30, origin=MIDDLE),
    "disc": Point(MIDDLE).buffer(90, 64),
}


def drawn(shape, path, opening):
    """An antialiased picture of a black shape on white, or of its opening in black metal."""
    image = Image.new("L", (SIDE * FINE, SIDE * FINE), 0 if opening else 255)
    ImageDraw.Draw(image).polygon([(x * FINE, y * FINE) for x, y in shape.exterior.coords], fill=255 if opening else 0)
    image.resize((SIDE, SIDE), Image.Resampling.BOX).save(path)
    return box(0, 0, SIDE, SIDE).difference(shape) if opening else shape


def error_per_edge(traced, truth):
    inside = box(1, 1, SIDE - 1, SIDE - 1)
    return (traced.area - truth.area) / truth.boundary.intersection(inside).length


@pytest.mark.parametrize("opening", [False, True], ids=["metal", "opening"])
@pytest.mark.parametrize("name", SHAPES)
def test_a_drawn_edge_is_found_where_it_was_drawn(tmp_path, name, opening):
    truth = drawn(SHAPES[name], tmp_path / "forme.png", opening)
    receipt = raster.vectorize(tmp_path / "forme.png", tmp_path / "forme.svg")
    traced = read_svg(tmp_path / "forme.svg", SIDE, SIDE, 0.001)
    raw = read_svg(tmp_path / "forme.raw.svg", SIDE, SIDE, 0.001)

    assert abs(error_per_edge(traced, truth)) < 0.06
    assert traced.boundary.hausdorff_distance(truth.boundary) < 0.9
    if name == "straight bar":
        assert traced.equals(raw)  # already exact: a frame keeps its size
    else:
        assert abs(error_per_edge(raw, truth)) > 0.25  # what the tracer leaves, kept beside it
    assert receipt["normalization"]["centering"]["vertices"] >= 4


def test_a_thin_slanted_stem_keeps_its_width(tmp_path):
    stem = affinity.rotate(box(60, 190, 340, 196), 30, origin=MIDDLE)
    voids = box(20, 20, 380, 380).difference(stem.union(box(180, 0, 190, 400)))
    image = Image.new("L", (SIDE * FINE, SIDE * FINE), 0)
    draw = ImageDraw.Draw(image)
    for part in polygons(voids):
        draw.polygon([(x * FINE, y * FINE) for x, y in part.exterior.coords], fill=255)
        for ring in part.interiors:
            draw.polygon([(x * FINE, y * FINE) for x, y in ring.coords], fill=0)
    image.resize((SIDE, SIDE), Image.Resampling.BOX).save(tmp_path / "tige.png")
    raster.vectorize(tmp_path / "tige.png", tmp_path / "tige.svg")

    window = affinity.rotate(box(230, 150, 300, 236), 30, origin=MIDDLE)
    width = [
        read_svg(tmp_path / name, SIDE, SIDE, 0.001).intersection(window).area / 70
        for name in ("tige.raw.svg", "tige.svg")
    ]
    assert width[1] == pytest.approx(6, abs=0.15)
    assert width[0] < 5.7


def test_a_finer_grid_gives_the_same_drawing_at_the_size_of_the_image():
    metal = np.zeros((40, 40), bool)
    metal[10:30, 10:30] = True
    centred, proof = center(box(5, 5, 15, 15), metal, 2)
    assert centred.equals(box(5, 5, 15, 15)) and proof["max_shift_px"] == 0


def test_a_contour_that_does_not_follow_the_pixels_is_left_alone():
    metal = np.zeros((40, 40), bool)
    metal[10:30, 10:30] = True
    for elsewhere in (box(2, 2, 7, 7), box(10.4, 10.4, 29.6, 29.6)):
        assert center(elsewhere, metal)[0].equals(elsewhere)


def test_a_ring_walked_the_wrong_way_is_left_at_once():
    metal = np.ones((60, 60), bool)
    metal[20:40, 20:40] = False
    chain, _ = _successors(metal)
    assert _walk(chain, [20 * 61 + 20, 20 * 61 + 40, 40 * 61 + 40, 40 * 61 + 20]) is None


def test_sides_that_would_cross_go_back_to_their_trace():
    outside = np.array([(0, 0), (60, 0), (60, 60), (0, 60)], float)
    slits = [np.array([(x, 10), (x + 4, 10), (x + 4, 50), (x, 50)], float) for x in (10, 15, 40)]
    moved = [outside, slits[0] + (1, 0), slits[1] - (1, 0), slits[2] + (0.5, 0)]
    assert not Polygon(moved[0], moved[1:]).is_valid

    shape, kept = _untangle([outside, *slits], moved)
    assert shape.is_valid and len(shape.interiors) == 3
    assert kept[1].any() or kept[2].any()
    # Only the place that crossed goes back: the third slit stays centred.
    assert not kept[3].any() and shape.interiors[2].bounds[0] == 40.5


def test_steps_left_by_a_finer_grid_are_taken_out():
    side = 120
    mask = Image.new("L", (side, side), 0)
    ImageDraw.Draw(mask).polygon([(20, 20), (100, 75), (92, 100), (24, 60)], fill=255)
    metal = np.asarray(mask.resize((side * 2, side * 2), Image.Resampling.NEAREST)) == 0
    # The drawing as the finer grid shows it: every step of the image is there, two units high.
    rows, edges = np.nonzero(np.diff(np.pad(metal, ((0, 0), (1, 1))).astype(np.int8), axis=1))
    stepped = shapely.union_all(shapely.box(edges[::2], rows[::2], edges[1::2], rows[::2] + 1))
    stepped = affinity.scale(stepped, 0.5, 0.5, origin=(0, 0)).simplify(0)
    assert _stepped_contours(polygons(stepped))

    centred, _ = center(stepped, metal, 2)
    assert shapely.get_num_coordinates(centred) < shapely.get_num_coordinates(stepped) / 4
    assert not _stepped_contours(polygons(centred))
    assert centred.area == pytest.approx(stepped.area, abs=0.1 * centred.interiors[0].length)
    assert centred.boundary.hausdorff_distance(stepped.boundary) < 1.5


def test_a_receipt_with_an_impossible_centring_is_refused():
    good = {"version": 1, "vertices": 8, "vertices_kept": 0, "max_shift_px": 0.7}
    assert raster._centering_consistent(good)
    for change in ({"max_shift_px": 9}, {"vertices_kept": 8}, {"vertices": 8.0}, {"version": 2}, {"other": 1}):
        assert not raster._centering_consistent({**good, **change})
