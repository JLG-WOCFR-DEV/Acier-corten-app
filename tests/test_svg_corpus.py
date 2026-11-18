"""Small, named editor exports compared with independently authored geometry."""

from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys

import pytest
from shapely import from_wkt
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from oxypanel import svg
from oxypanel.geometry import analyze, polygons, split_panels
from oxypanel.model import InputError, Settings
from oxypanel.svg import MERGED_RUN, read_svg

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tests/corpus/svg"
CASES = json.loads((CORPUS / "cases.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["file"])
def test_editor_export_matches_geometry_or_explicit_refusal(case):
    source = CORPUS / case["file"]
    if "refusal" in case:
        with pytest.raises(InputError, match=case["refusal"]) as error:
            read_svg(source, case["width_mm"], case["height_mm"])
        assert error.value.code == case["code"]  # Current reader exposes no structured refusal code.
    else:
        actual = read_svg(source, case["width_mm"], case["height_mm"])
        expected = from_wkt(source.with_suffix(".wkt").read_text())
        assert actual.is_valid and actual.geom_type == expected.geom_type
        assert actual.symmetric_difference(expected).area < 1e-7
        assert actual.boundary.hausdorff_distance(expected.boundary) < 1e-7
        assert len(actual.interiors) == len(expected.interiors)


def test_corpus_manifest_covers_every_small_fixture():
    assert {case["file"] for case in CASES} == {p.name for p in CORPUS.glob("*.svg")}
    assert {Path(case["file"]).stem for case in CASES if "refusal" not in case} == {p.stem for p in CORPUS.glob("*.wkt")}
    assert all(p.stat().st_size < 4096 for p in CORPUS.iterdir())


def test_checking_corpus_never_regenerates_baselines():
    before = {p.name: p.read_bytes() for p in CORPUS.iterdir()}
    result = subprocess.run([sys.executable, str(ROOT / "scripts/check_svg_corpus.py")], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "area delta" in result.stdout and "expected refusal" in result.stdout
    assert before == {p.name: p.read_bytes() for p in CORPUS.iterdir()}


def _read_shapes(body, width=100, height=None, **options):
    height = width if height is None else height
    document = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">{body}</svg>'
    return read_svg(BytesIO(document.encode()), width, height, **options)


def _rect(x, y, w, h, fill="black"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>'


def _assert_same_geometry(actual, expected):
    if isinstance(expected, str):
        expected = from_wkt(expected)
    actual_pieces, expected_pieces = polygons(actual), polygons(expected)
    assert actual.is_valid
    assert actual.geom_type == expected.geom_type
    assert len(actual_pieces) == len(expected_pieces)
    assert [len(p.interiors) for p in actual_pieces] == [len(p.interiors) for p in expected_pieces]
    assert actual.area == expected.area
    assert actual.wkt == expected.wkt


@pytest.fixture
def union_sizes(monkeypatch):
    sizes = []

    def record_union(regions):
        sizes.append(len(regions))
        return unary_union(regions)

    monkeypatch.setattr(svg, "unary_union", record_union)
    return sizes


def test_surfaces_merged_together_keep_the_painting_order(union_sizes):
    """Les surfaces de métal consécutives sont fusionnées d'un coup ; un vide ne retire que ce qui est peint avant lui."""
    # 300 surfaces avant le vide (fusion groupée), 100 après (une à une, sous le seuil).
    squares = [(x, y) for x in range(2, 98, 5) for y in range(2, 98, 5)]
    assert len(squares[:300]) > MERGED_RUN > len(squares[300:]) > 0
    before = "".join(_rect(x, y, 3, 3) for x, y in squares[:300])
    after = "".join(_rect(x, y, 3, 3) for x, y in squares[300:])
    geometry = _read_shapes(
        f'{before}<rect x="0" y="0" width="100" height="50" fill="white"/>'
        f'<rect x="20" y="20" width="30" height="10"/>{after}',
        tolerance_mm=0.01,
    )
    expected = unary_union([Polygon(), *(box(x, y, x + 3, y + 3) for x, y in squares[:300])])
    expected = expected.difference(box(0, 0, 100, 50)).union(box(20, 20, 50, 30))
    for x, y in squares[300:]:
        expected = expected.union(box(x, y, x + 3, y + 3))
    assert union_sizes == [301]
    _assert_same_geometry(geometry, expected.intersection(box(0, 0, 100, 100)))
    assert geometry.covers(box(21, 21, 49, 29)) and not geometry.intersects(box(2.5, 2.5, 4.5, 4.5))
    assert geometry.covers(box(2.5, 52.5, 4.5, 54.5))


@pytest.mark.parametrize("count", [2, MERGED_RUN, MERGED_RUN + 1], ids=["short", "threshold", "long"])
def test_void_run_between_metal_runs_keeps_the_painting_order(count, union_sizes):
    squares = [(x, y) for y in range(2, 98, 5) for x in range(97, 1, -5)][:count]
    holes = "".join(_rect(x, y, 2, 2, "white") for x, y in squares)
    geometry = _read_shapes(
        '<rect width="55" height="100"/><rect x="50" width="50" height="100"/>'
        f'{holes}<rect x="98" y="2" width="1" height="2"/>'
        '<rect x="92" y="3" width="2" height="1"/>'
    )
    voids = [box(x, y, x + 2, y + 2) for x, y in squares]
    expected = Polygon().union(box(0, 0, 55, 100)).union(box(50, 0, 100, 100))
    if count > MERGED_RUN:
        assert union_sizes == [count]
        expected = expected.difference(unary_union(voids))
    else:
        assert union_sizes == []
        for region in voids:
            expected = expected.difference(region)
    expected = expected.union(box(98, 2, 99, 4)).union(box(92, 3, 94, 4))
    _assert_same_geometry(geometry, expected.intersection(box(0, 0, 100, 100)))


@pytest.mark.parametrize("count", [1, MERGED_RUN + 1], ids=["short", "long"])
def test_trailing_void_run_cuts_all_holes(count):
    squares = [(x, y) for y in range(2, 98, 5) for x in range(2, 98, 5)][:count]
    plate = box(0, 0, 100, 100)
    holes = [box(x, y, x + 2, y + 2) for x, y in squares]
    geometry = _read_shapes(_rect(0, 0, 100, 100) + "".join(_rect(x, y, 2, 2, "white") for x, y in squares))
    expected = Polygon().union(plate).difference(unary_union(holes) if count > MERGED_RUN else holes[0])
    _assert_same_geometry(geometry, expected.intersection(plate))


def test_alternating_fills_and_clipped_stroke_keep_the_painting_order():
    geometry = _read_shapes(
        '<defs><symbol id="bar"><line x2="26" y1="2" y2="2" stroke="white" stroke-width="8"/>'
        '</symbol></defs><rect width="40" height="30"/>'
        '<rect x="4" y="4" width="20" height="16" fill="white"/>'
        '<use href="#bar" x="2" y="10" width="20" height="4"/>'
        '<rect x="12" y="9" width="16" height="7" fill="white"/>',
        40, 30, strokes="metal",
    )
    plate = box(0, 0, 40, 30)
    expected = Polygon().union(plate).difference(box(4, 4, 24, 20))
    expected = expected.union(box(2, 10, 22, 14)).difference(box(12, 9, 28, 16))
    _assert_same_geometry(geometry, expected.intersection(plate))


def test_void_run_with_clipped_line_before_metal():
    geometry = _read_shapes(
        f'<defs><symbol id="s">{_rect(10, 0, 5, 5, "white")}</symbol></defs>'
        f'{_rect(20, 20, 2, 2, "white") * 256}<use href="#s" width="10" height="10"/>'
        f'{_rect(0, 0, 100, 100)}'
    )
    _assert_same_geometry(geometry, "POLYGON ((0 100, 100 100, 100 0, 0 0, 0 100))")


def test_overlapping_voids_erase_triangle_without_leaving_a_fragment():
    triangle = '<polygon points="13,14 18,15 12,1" fill="{}"/>'
    padding = [(x, y) for y in range(45, 77, 2) for x in range(50, 82, 2)][:255]
    geometry = _read_shapes(
        triangle.format("black") + '<polygon points="15,17 8,19 20,11" fill="white"/>'
        + triangle.format("white") + "".join(_rect(x, y, 1, 1, "white") for x, y in padding)
        + _rect(22, 22, 25, 25)
    )
    _assert_same_geometry(geometry, "POLYGON ((22 47, 47 47, 47 22, 22 22, 22 47))")
    settings = Settings(panel_width_mm=100, panel_height_mm=100)
    report = analyze(split_panels(geometry, settings)[0], settings)
    cutting = next(c for c in report["verdict"]["criteria"] if c["criterion"] == "cutting")
    assert cutting["status"] == "ok"


@pytest.mark.parametrize(("fill", "background", "expected"), [
    ("white", _rect(0, 0, 30, 30),
     "POLYGON ((30 30, 30 0, 0 0, 0 30, 30 30), (7 1, 12 4, 15 9, 7 1), "
     "(12 3, 20.45 8.85, 26 7, 22.636363636363637 10.363636363636363, 25 12, 22 23, "
     "18 15, 17 16, 5 14, 15.714285714285714 10.428571428571429, 15 9, 12 3))"),
    ("black", "",
     "MULTIPOLYGON (((7 1, 15 9, 12 4, 7 1)), "
     "((17 16, 18 15, 22 23, 25 12, 22.636363636363637 10.363636363636363, 26 7, 20.45 8.85, "
     "12 3, 15 9, 15.714285714285714 10.428571428571429, 5 14, 17 16)))"),
], ids=["void-holes", "metal-pieces"])
def test_overlapping_triangles_preserve_sequential_topology(fill, background, expected, union_sizes):
    geometry = _read_shapes(
        background + f'<polygon points="7,1 15,9 12,4" fill="{fill}"/>'
        + f'<polygon points="12,3 25,12 22,23" fill="{fill}"/>'
        + f'<polygon points="26,7 5,14 17,16" fill="{fill}"/>' * 255,
        30,
    )
    assert union_sizes == []
    _assert_same_geometry(geometry, expected)


@pytest.mark.parametrize("offset", [0, 100], ids=["inside", "outside"])
def test_clipped_void_line_erases_clipped_metal_point(offset):
    geometry = _read_shapes(
        f'<defs><symbol id="point">{_rect(10, 10, 2, 2)}</symbol>'
        f'<symbol id="line">{_rect(10, 0, 2, 15, "white")}</symbol></defs>'
        f'<use x="{offset}" y="{offset}" href="#point" width="10" height="10"/>'
        f'{_rect(20, 20, 2, 2, "white") * 256}'
        f'<use x="{offset}" y="{offset}" href="#line" width="10" height="15"/>'
        f'{_rect(30, 30, 3, 3)}'
    )
    _assert_same_geometry(geometry, "POLYGON ((30 33, 33 33, 33 30, 30 30, 30 33))")


@pytest.mark.parametrize("fill", ["white", "black"])
def test_crossing_strips_are_painted_sequentially(fill, union_sizes):
    x, y, side = (900, 900, 40) if fill == "white" else (0, 0, 1000)
    strips = [(2 + 3 * i, 0, 1, 800) for i in range(256)] + [(0, 2 + 3 * i, 800, 1) for i in range(256)]
    geometry = _read_shapes(_rect(x, y, side, side) + "".join(_rect(*strip, fill) for strip in strips), 1000)
    expected = Polygon().union(box(x, y, x + side, y + side))
    for x, y, w, h in strips:
        region = box(x, y, x + w, y + h)
        expected = expected.difference(region) if fill == "white" else expected.union(region)
    assert union_sizes == []
    _assert_same_geometry(geometry, expected.intersection(box(0, 0, 1000, 1000)))


def test_fully_clipped_voids_do_not_count_toward_batch_threshold(union_sizes):
    geometry = _read_shapes(
        f'<defs><symbol id="off">{_rect(20, 20, 1, 1, "white")}</symbol></defs>'
        f'{_rect(0, 0, 100, 100)}{_rect(97, 2, 2, 2, "white")}{_rect(92, 2, 2, 2, "white")}'
        + '<use href="#off" width="10" height="10"/>' * 255
    )
    assert union_sizes == []
    _assert_same_geometry(geometry, "POLYGON ((100 100, 100 0, 0 0, 0 100, 100 100), "
                          "(97 4, 97 2, 99 2, 99 4, 97 4), (94 4, 92 4, 92 2, 94 2, 94 4))")


@pytest.mark.parametrize("fill", ["white", "black"])
@pytest.mark.parametrize("special", ["line", "point", "touching"])
def test_unsafe_region_prevents_batching_disjoint_surfaces(fill, special, union_sizes):
    padding = [(x, y) for y in range(20, 98, 3) for x in range(20, 98, 3)][:MERGED_RUN]
    if special == "touching":
        x, y = padding[0]
        first = _rect(x - 1, y, 1, 1, fill)
        region = box(x - 1, y, x, y + 1)
    else:
        y = 10 if special == "point" else 0
        first = (f'<defs><symbol id="edge">{_rect(10, y, 2, 2, fill)}</symbol></defs>'
                 '<use href="#edge" width="10" height="10"/>')
        region = Point(10, 10) if special == "point" else LineString([(10, 2), (10, 0)])
    plate = box(0, 0, 100, 100)
    background = _rect(0, 0, 100, 100) if fill == "white" else ""
    geometry = _read_shapes(background + first + "".join(_rect(x, y, 1, 1, fill) for x, y in padding))
    expected = Polygon().union(plate) if fill == "white" else Polygon()
    for operand in [region, *(box(x, y, x + 1, y + 1) for x, y in padding)]:
        expected = expected.difference(operand) if fill == "white" else expected.union(operand)
    assert union_sizes == []
    _assert_same_geometry(geometry, expected.intersection(plate))


def test_disjoint_multipolygon_batches_despite_intersecting_bounds(union_sizes):
    padding = [(x, y) for y in range(20, 98, 3) for x in range(20, 98, 3)][:MERGED_RUN - 1]
    geometry = _read_shapes(
        _rect(0, 0, 100, 100)
        + '<path d="M2 2h2v2h-2z M8 2h2v2h-2z" fill="white"/>'
        + _rect(5, 2, 2, 2, "white")
        + "".join(_rect(x, y, 1, 1, "white") for x, y in padding)
    )
    plate = box(0, 0, 100, 100)
    holes = [box(x, 2, x + 2, 4) for x in (2, 5, 8)] + [box(x, y, x + 1, y + 1) for x, y in padding]
    expected = Polygon().union(plate).difference(unary_union(holes)).intersection(plate)
    assert union_sizes == [MERGED_RUN + 1]
    _assert_same_geometry(geometry.normalize(), expected.normalize())
