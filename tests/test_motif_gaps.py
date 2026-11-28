"""La table des écarts d'un motif, appliquée à un cadrage, contre `_close_cuts` sur la géométrie cadrée."""

from dataclasses import asdict
from itertools import combinations
import math

import pytest
from shapely.geometry import LinearRing, Point, Polygon, box
from shapely.ops import unary_union

from oxypanel import projects
from oxypanel.desktop_worker import dispatch
from oxypanel.geometry import _all_cutout_findings, _close_cuts, polygons, split_panels
from oxypanel.import_framing import Framing, mapping, transform
from oxypanel.model import InputError, Settings
from oxypanel.motif_gaps import estimate, table

BOX = (200.0, 100.0)
INFO = {"status": "known", "format": "svg", "units": "svg_user_unit", "viewport": [0, 0, *BOX]}
BRIDGE, BORDER, HOLE = 8.0, 6.0, 3.0


def shapes():
    """Découpes du motif, dans la boîte de la source : écarts variés, formes rondes et anguleuses."""
    squares = [box(x, 20, x + 10, 30) for x in (20, 31, 43.5, 58, 80)]  # écarts 1 · 2,5 · 4,5 · 12
    circles = [Point(x, 60).buffer(6, 32) for x in (30, 44, 62)]  # écarts ≈ 2 · 6
    slot = box(120, 40, 121.2, 70)  # ouverture étroite
    corner = box(150, 6, 170, 16)  # proche du haut de la boîte
    star = Polygon([(150, 60), (156, 50), (162, 60), (172, 62), (162, 66), (156, 80), (152, 66), (140, 64)])
    return [*squares, *circles, slot, corner, star]


def source(motif):
    """Géométrie lue par read_svg : le métal pour « metal », les formes elles-mêmes pour « cut »."""
    holes = unary_union(shapes())
    return holes if motif == "cut" else box(2, 2, BOX[0] - 2, BOX[1] - 2).difference(holes)


def framed(motif, settings, **options):
    record = {"schema_version": 1, "source_sha256": "0" * 64, "options": asdict(Framing(motif=motif, **options))}
    result = mapping(INFO, settings, record)
    scale, _, _, _, x, y = result["source_matrix"]
    return transform(source(motif), {**result, "framing": record}, settings), scale, (x, y)


def reference(geometry, settings, bridge=BRIDGE):
    """Écarts de `_close_cuts` par panneau : (panneau, nature, écart)."""
    rules = {"threshold_mm": bridge}, {"threshold_mm": BORDER}
    return sorted(
        (index, label, gap)
        for index, piece in enumerate(split_panels(geometry, settings))
        for part in polygons(piece)
        for label, _, gap, _ in _close_cuts(part, *rules)
    )


def estimated(result):
    return sorted(
        [(row["panel"], "autre découpe", row["gap_mm"]) for row in result["between"]]
        + [(row["panel"], "bord extérieur", row["gap_mm"]) for row in result["border"]]
    )


def same(left, right):
    assert [row[:2] for row in left] == [row[:2] for row in right]
    assert [row[2] for row in left] == pytest.approx([row[2] for row in right], abs=1e-9)


# Cadrages où aucune découpe n'est coupée par un bord : l'estimation est exacte.
WHOLE = [
    dict(mode="place", zoom=0.9),
    dict(mode="place", zoom=0.5, position_x=0.3, position_y=0.7),
    dict(mode="place", zoom=0.2, position_x=0.2, position_y=0.2),
    dict(mode="pad", margin=0.1),
    dict(mode="crop"),
]


@pytest.mark.parametrize("motif", ["cut", "metal"])
@pytest.mark.parametrize("options", WHOLE)
def test_scaled_table_equals_close_cuts_on_the_framed_geometry(motif, options):
    settings = Settings(panel_width_mm=400, panel_height_mm=200, tolerance_mm=0.01)
    geometry, scale, offset = framed(motif, settings, **options)
    gaps = table(source(motif), motif, reach=max(BRIDGE, BORDER) / scale)
    result = estimate(gaps, scale, offset, settings, BRIDGE, BORDER)
    assert result["clipped"] == 0 and result["covered"]
    assert result["inside"] == len(shapes())
    expected = reference(geometry, settings)
    assert expected, "le cadrage doit produire des écarts à comparer"
    same(estimated(result), expected)


def test_thresholds_only_reclassify_the_measured_gaps():
    settings = Settings(panel_width_mm=400, panel_height_mm=200, tolerance_mm=0.01)
    _, scale, offset = framed("cut", settings, mode="place", zoom=0.9)
    gaps = table(source("cut"), "cut", reach=30 / scale)
    counts = [len(estimate(gaps, scale, offset, settings, bridge, BORDER)["between"]) for bridge in (1, 3, 6, 12, 30)]
    assert counts == sorted(counts) and counts[0] < counts[-1]
    wide = estimate(gaps, scale, offset, settings, 30, BORDER)
    narrow = estimate(gaps, scale, offset, settings, 3, BORDER)
    assert {tuple(row["cutouts"]) for row in narrow["between"]} < {tuple(row["cutouts"]) for row in wide["between"]}


@pytest.mark.parametrize("motif", ["cut", "metal"])
@pytest.mark.parametrize(
    "options",
    [
        dict(mode="crop", zoom=1.6, position_x=0.33, position_y=0.4),
        dict(mode="place", zoom=1.3, position_x=0.7, position_y=0.5),
        dict(mode="place", zoom=0.9, position_x=0.08, position_y=0.5),
    ],
)
def test_cutouts_clipped_by_the_plate_never_hide_a_real_gap(motif, options):
    settings = Settings(panel_width_mm=400, panel_height_mm=200, tolerance_mm=0.01)
    geometry, scale, offset = framed(motif, settings, **options)
    gaps = table(source(motif), motif, reach=max(BRIDGE, BORDER) / scale)
    result = estimate(gaps, scale, offset, settings, BRIDGE, BORDER)
    assert result["clipped"] > 0
    expected, got = reference(geometry, settings), estimated(result)
    # Entre deux découpes entières, l'écart est exact.
    same([row for row in got if row[1] == "autre découpe"], [row for row in expected if row[1] == "autre découpe"])
    # Au bord, l'estimation ne manque aucun écart réel et n'en donne jamais un plus large.
    real = sorted(row[2] for row in expected if row[1] == "bord extérieur")
    mine = sorted(row[2] for row in got if row[1] == "bord extérieur")
    assert len(mine) >= len(real)
    assert all(a <= b + 1e-9 for a, b in zip(mine, real))


def test_panels_of_a_composition_are_separate_plates():
    settings = Settings(panel_width_mm=190, panel_height_mm=200, panels=2, gap_mm=20, tolerance_mm=0.01)
    geometry, scale, offset = framed("cut", settings, mode="place", zoom=0.95)
    bridge = 70.0  # assez large pour une paire dans le second panneau et une à cheval sur les deux
    gaps = table(source("cut"), "cut", reach=bridge / scale)
    result = estimate(gaps, scale, offset, settings, bridge, BORDER)
    assert {row["panel"] for row in result["between"]} == {0, 1}
    expected, got = reference(geometry, settings, bridge), estimated(result)
    same([row for row in got if row[1] == "autre découpe"], [row for row in expected if row[1] == "autre découpe"])
    assert len([row for row in got if row[1] == "bord extérieur"]) >= len(
        [row for row in expected if row[1] == "bord extérieur"]
    )
    for row in result["between"] + result["border"]:
        assert 0 <= row["position_mm"][0] <= settings.panel_width_mm
        assert 0 <= row["position_mm"][1] <= settings.panel_height_mm


def test_positions_are_the_middle_of_each_gap():
    settings = Settings(panel_width_mm=400, panel_height_mm=200, tolerance_mm=0.01)
    geometry, scale, offset = framed("cut", settings, mode="place", zoom=0.9)
    gaps = table(source("cut"), "cut", reach=BRIDGE / scale)
    result = estimate(gaps, scale, offset, settings, BRIDGE, BORDER)
    part = polygons(geometry)[0]
    rings = [LinearRing(r) for r in part.interiors]
    for row in result["between"]:
        point = Point(row["position_mm"])
        nearest = sorted(ring.distance(point) for ring in rings)[:2]
        assert nearest == pytest.approx([row["gap_mm"] / 2] * 2, abs=1e-9)
    for row in result["border"]:
        assert part.exterior.distance(Point(row["position_mm"])) == pytest.approx(row["gap_mm"] / 2, abs=1e-9)


@pytest.mark.parametrize("zoom", [0.9, 0.45])
def test_inscribed_width_predicts_the_small_cutouts_of_the_analysis(zoom):
    settings = Settings(panel_width_mm=400, panel_height_mm=200, tolerance_mm=0.01)
    geometry, scale, offset = framed("cut", settings, mode="place", zoom=zoom)
    gaps = table(source("cut"), "cut", reach=BRIDGE / scale)
    result = estimate(gaps, scale, offset, settings, BRIDGE, BORDER, HOLE)
    cutouts = [Polygon(r) for part in polygons(geometry) for r in part.interiors]
    real = [f for f in _all_cutout_findings(cutouts, {"threshold_mm": HOLE, "source": "x", "status": "x"})
            if f["code"] == "SMALL_CUTOUT"]
    assert len(result["small"]) == len(real) > 0
    assert sorted(row["width_mm"] for row in result["small"]) == pytest.approx(
        sorted(f["evidence"]["inscribed_width_mm"] for f in real), rel=0.02
    )


def test_table_is_complete_below_the_reach_it_reports():
    holes = [box(x, y, x + 4, y + 4) for x in range(0, 120, 6) for y in range(0, 60, 6)]
    geometry = unary_union(holes)
    brute = sorted(a.distance(b) for a, b in combinations(polygons(geometry), 2))
    full = table(geometry, "cut", reach=9)
    assert not full["truncated"] and full["reach"] == 9
    assert full["pairs"]["gap"] == pytest.approx([gap for gap in brute if gap <= 9])
    capped = table(geometry, "cut", reach=9, max_pairs=400)
    assert capped["truncated"] and capped["reach"] < 9
    assert 0 < capped["pairs"]["count"] <= 400
    assert capped["pairs"]["gap"] == pytest.approx([gap for gap in brute if gap < capped["reach"]])
    # Une portée de la taille du motif n'énumère pas toutes les paires.
    huge = table(geometry, "cut", reach=1000, max_pairs=400)
    assert huge["truncated"] and huge["pairs"]["count"] <= 400
    assert huge["pairs"]["gap"] == pytest.approx([gap for gap in brute if gap < huge["reach"]])
    settings = Settings(panel_width_mm=400, panel_height_mm=200)
    assert not estimate(capped, 1.0, (10, 10), settings, 9, 9)["covered"]
    assert estimate(full, 1.0, (10, 10), settings, 9, 9)["covered"]


def test_reach_requested_at_the_threshold_covers_the_placement():
    scale, threshold = 0.576, 20
    reach = threshold / scale
    gaps = table(source("cut"), "cut", reach=reach)
    settings = Settings(panel_width_mm=400, panel_height_mm=200)
    assert not gaps["truncated"] and gaps["reach"] == reach
    assert estimate(gaps, scale, (10, 10), settings, threshold, threshold)["covered"]


def test_pairs_belong_to_one_metal_piece_and_islands_are_counted():
    left = box(0, 0, 40, 40).difference(unary_union([box(5, 5, 15, 15), box(17, 5, 27, 15)]))
    right = box(41, 0, 80, 40).difference(box(43, 5, 53, 15))
    metal = table(unary_union([left, right]), "metal", reach=30)
    assert metal["cutouts"]["count"] == 3 and metal["pairs"]["count"] == 1 and metal["pieces"] == 2
    assert metal["pairs"]["gap"] == pytest.approx([2])
    assert sorted(metal["cutouts"]["outline_gap"]) == pytest.approx([2, 5, 5])
    cut = table(unary_union([left, right]), "cut", reach=30)
    assert cut["cutouts"]["count"] == 2 and cut["islands"] == 3 and cut["pieces"] == 4
    assert cut["cutouts"]["outline_gap"] is None
    assert table(Polygon(), "cut", reach=1)["cutouts"]["count"] == 0


@pytest.mark.parametrize("reach", [0, -1, math.inf, math.nan, True, "3"])
def test_reach_must_be_a_positive_finite_number(reach):
    with pytest.raises(InputError):
        table(source("cut"), "cut", reach)
    with pytest.raises(InputError):
        table(source("cut"), "outline", 1)


def test_worker_serves_the_table_of_a_vector_source_without_changing_the_project(tmp_path):
    path = tmp_path / "motif.svg"
    rects = "".join(f'<rect x="{x}" y="20" width="10" height="10"/>' for x in (20, 31, 43.5, 58, 80))
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100">{rects}</svg>')
    root = tmp_path / "project"
    created = projects.new_project(root, path)
    before = (root / "project.json").read_bytes()
    result = dispatch({"operation": "motif_gaps", "path": str(root), "motif": "cut", "reach": 5})
    assert result["status"] == "available" and result["kind"] == "MotifGaps"
    assert result["source_sha256"] == created["project"]["source"]["sha256"]
    assert result["source_box"] == [200, 100]
    assert result["cutouts"]["count"] == 5
    assert result["pairs"]["gap"] == pytest.approx([1, 2.5, 4.5])
    assert (root / "project.json").read_bytes() == before
    with pytest.raises(InputError):
        dispatch({"operation": "motif_gaps", "path": str(root), "motif": "cut"})
    with pytest.raises(InputError):
        dispatch({"operation": "motif_gaps", "path": str(root), "motif": "other", "reach": 5})


def test_an_image_has_no_table_before_it_is_vectorised(tmp_path):
    from PIL import Image

    path = tmp_path / "image.png"
    Image.new("RGB", (80, 40), "white").save(path)
    root = tmp_path / "project"
    projects.new_project(root, path)
    result = dispatch({"operation": "motif_gaps", "path": str(root), "motif": "cut", "reach": 5})
    assert result["status"] == "unavailable" and result["reason"] == "vector_source_required"
