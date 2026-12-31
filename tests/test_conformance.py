"""Mise en conformité laser d'un PNG : jugée par le contrôle de découpe, jamais par elle-même."""

from pathlib import Path

import numpy as np
import pytest
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import Point, box

from oxypanel import conformance
from oxypanel.cutting_workflow import check_svg, validate_spec
from oxypanel.geometry import _stepped_contours, analysis_rules, polygons
from oxypanel.model import InputError
from oxypanel.svg import read_svg

PILOT = Path(__file__).parents[1] / "benchmarks/claustras-oxymax"
SPEC = conformance.default_spec()
SIDE, GRID = 800, 2  # 800 px pour 400 mm : 0,5 mm par pixel


def render(geometry, path, side=SIDE):
    """Rastérise une géométrie du panneau (mm) en PNG, comme le ferait un générateur : bords anticrénelés."""
    scale = side * 4 / 400
    image = Image.new("L", (side * 4, side * 4), 255)
    draw = ImageDraw.Draw(image)
    for polygon in polygons(geometry):
        draw.polygon([(x * scale, y * scale) for x, y in polygon.exterior.coords], fill=0)
        for ring in polygon.interiors:
            draw.polygon([(x * scale, y * scale) for x, y in ring.coords], fill=255)
    image.resize((side, side), Image.LANCZOS).save(path)
    return path


def canvas():
    image = Image.new("L", (SIDE * GRID, SIDE * GRID), 255)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, SIDE * GRID - 1, SIDE * GRID - 1], outline=0, width=44 * GRID)  # cadre de 22 mm
    return image, draw


def save(image, path):
    image.resize((SIDE, SIDE), Image.LANCZOS).save(path)
    return path


def geometry_codes(result):
    return {f["code"] for f in result["check"]["findings"] if f["code"] in conformance.GEOMETRY_CODES}


def test_a_conforming_drawing_is_barely_touched(tmp_path):
    geometry = read_svg(PILOT / "feuille-renforce.svg", 400, 400, 0.15)
    before = check_svg((PILOT / "feuille-renforce.svg").read_text(), SPEC)
    assert not {f["code"] for f in before["findings"]} & conformance.GEOMETRY_CODES
    result = conformance.conform_png(render(geometry, tmp_path / "renforce.png"), SPEC)
    assert result["report"]["accepted"] and not geometry_codes(result)
    assert result["report"]["changed_area_percent"] < 3
    assert result["report"]["bridges_added"] == result["report"]["islands_removed"] == 0


def test_a_two_millimetre_neck_is_widened_and_the_leaf_stays_attached(tmp_path):
    geometry = read_svg(PILOT / "feuille-fin.svg", 400, 400, 0.15)
    raw = check_svg((PILOT / "feuille-fin.svg").read_text(), SPEC)
    assert "THIN_METAL" in {f["code"] for f in raw["findings"]}
    result = conformance.conform_png(render(geometry, tmp_path / "fin.png"), SPEC)
    shape = result["geometry"]
    assert result["report"]["accepted"] and len(polygons(shape)) == 1
    # Le col mesure maintenant au moins le pont minimal de 8 mm, sans que la feuille ne se détache.
    assert shape.buffer(-3.9).contains(Point(35, 200))
    assert result["report"]["stems_widened"] >= 1 and result["report"]["bridges_added"] == 0
    assert result["report"]["changed_area_percent"] < 8


def test_floating_metal_is_bridged_and_dust_is_removed(tmp_path):
    image, draw = canvas()
    draw.ellipse([300 * GRID, 300 * GRID, 500 * GRID, 480 * GRID], fill=0)  # îlot de ~100 mm sans lien
    for x, y in ((120, 120), (640, 200), (200, 650)):
        draw.ellipse([x * GRID, y * GRID, (x + 3) * GRID, (y + 3) * GRID], fill=0)  # poussières de 1,5 mm
    result = conformance.conform_png(save(image, tmp_path / "ilot.png"), SPEC)
    report = result["report"]
    assert report["accepted"] and len(polygons(result["geometry"])) == 1
    assert report["bridges_added"] >= 1
    assert not any(
        result["geometry"].intersects(Point(x * 0.5 + 0.75, y * 0.5 + 0.75).buffer(2))
        for x, y in ((120, 120), (640, 200), (200, 650))
    )
    assert "DISCONNECTED_METAL" in report["before_codes"]


def test_thin_openings_are_closed_but_wide_ones_stay(tmp_path):
    image, draw = canvas()
    draw.rectangle([250 * GRID, 150 * GRID, 550 * GRID, 650 * GRID], fill=0)
    draw.rectangle([398 * GRID, 200 * GRID, 402 * GRID, 600 * GRID], fill=255)  # fente de 2 mm
    draw.ellipse([300 * GRID, 220 * GRID, 360 * GRID, 280 * GRID], fill=255)  # trou de 30 mm
    result = conformance.conform_png(save(image, tmp_path / "ouvertures.png"), SPEC)
    shape = result["geometry"]
    assert result["report"]["accepted"]
    assert shape.contains(Point(200, 250)) and not shape.contains(Point(165, 125))  # la fente est fermée, le trou reste


def test_threshold_and_grey_background_are_handled_without_manual_tuning(tmp_path):
    image, draw = canvas()
    draw.ellipse([200 * GRID, 200 * GRID, 600 * GRID, 600 * GRID], fill=40)
    pixels = np.asarray(image.resize((SIDE, SIDE), Image.LANCZOS)).astype(float)
    pixels = np.where(pixels > 200, 215 + 25 * np.linspace(0, 1, SIDE)[None, :], pixels)  # fond gris dégradé
    path = tmp_path / "gris.png"
    Image.fromarray(pixels.astype(np.uint8)).save(path)
    result = conformance.conform_png(path, SPEC)
    assert result["report"]["accepted"] and 90 < result["report"]["threshold"] < 215
    assert result["geometry"].contains(Point(200, 200))


def test_a_blank_or_unreadable_image_is_refused(tmp_path):
    Image.new("L", (300, 300), 255).save(tmp_path / "blanc.png")
    (tmp_path / "faux.png").write_bytes(b"pas une image")
    for name in ("blanc.png", "faux.png"):
        with pytest.raises(InputError):
            conformance.conform_png(tmp_path / name, SPEC)


def framed_diagonal(path):
    image = Image.new("L", (100, 100), 255)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 99, 99), outline=0, width=6)
    draw.point([(40, 40), (41, 41)], fill=0)
    image.save(path)
    return path


def test_diagonally_touching_pixels_do_not_block_conformance(tmp_path):
    result = conformance.conform_png(framed_diagonal(tmp_path / "diagonale.png"), SPEC)

    # The mask is cleaned as little as needed, and the record says so: two pixels are not metal to keep.
    tracing = result["report"]["vectorization"]
    assert tracing["method"] == "vtracer" and tracing["mask_repair"]["metal_removed_px"] == 2
    assert len(polygons(result["raw"])) == 1 and result["raw"].is_valid
    assert conformance.describe_mask_repair(tracing["mask_repair"], 4).startswith(
        "Image nettoyée avant le tracé : les détails de moins de 12 mm"
    )


def refuse_every_trace(monkeypatch):
    def refuse(*_args, **_options):
        raise InputError("Dessin converti non vérifié", code="vectorization_output")

    monkeypatch.setattr("oxypanel.raster.vectorize", refuse)


def test_a_mask_no_trace_accepts_is_still_read_from_its_pixels(tmp_path, monkeypatch):
    refuse_every_trace(monkeypatch)
    result = conformance.conform_png(framed_diagonal(tmp_path / "diagonale.png"), SPEC)

    assert result["report"]["vectorization"]["method"] == "pixel_runs"
    assert len(polygons(result["raw"])) == 3
    assert result["raw"].is_valid
    assert result["report"]["photo_review_required"]
    assert result["geometry"].equals(result["raw"])
    assert not result["report"]["accepted"]


def test_a_slanted_edge_read_from_its_pixels_keeps_no_staircase(tmp_path, monkeypatch):
    refuse_every_trace(monkeypatch)
    image = Image.new("L", (400, 400), 0)
    ImageDraw.Draw(image).polygon([(60, 60), (330, 195), (300, 330), (90, 250)], fill=255)
    image.save(tmp_path / "biais.png")
    traced, *_, provenance = conformance.vectorize_mask(tmp_path / "biais.png", tmp_path)

    assert provenance["method"] == "pixel_runs" and provenance["changed_area_percent_of_mask"] < 1
    assert _stepped_contours(polygons(traced)) == []
    assert shapely.get_num_coordinates(traced) < 100  # 381 while the pixel steps were kept


def test_targeted_repair_retrims_close_edges_without_removing_the_openings():
    panel = box(0, 0, 400, 400)
    first, second = Point(180, 200).buffer(15), Point(214, 200).buffer(15)
    shape = panel.difference(first.union(second))
    before = check_svg(conformance._write(shape, SPEC), SPEC)
    assert "CLOSE_CUTS" in conformance._codes(before)

    rules = analysis_rules(validate_spec(SPEC), brief=SPEC)
    repaired, _, after, changed = conformance._targeted_refinement(shape, before, panel, rules, SPEC, None)

    assert not after["findings"]
    assert 0 < changed < 0.1
    assert len(polygons(repaired)[0].interiors) == 2


def test_another_aspect_ratio_is_placed_without_distortion(tmp_path):
    image = Image.new("L", (600, 400), 255)
    ImageDraw.Draw(image).ellipse([150, 100, 450, 300], fill=0)
    image.save(tmp_path / "large.png")
    placement = conformance.conform_png(tmp_path / "large.png", SPEC)["report"]["placement"]
    assert placement["mode"] == "contain" and placement["scale_mm_per_px"][0] == placement["scale_mm_per_px"][1]


def test_the_same_image_always_gives_the_same_file(tmp_path):
    geometry = read_svg(PILOT / "feuille-fin.svg", 400, 400, 0.15)
    path = render(geometry, tmp_path / "fin.png")
    assert conformance.conform_png(path, SPEC)["svg"] == conformance.conform_png(path, SPEC)["svg"]


def test_a_design_that_cannot_fit_is_reported_not_hidden(tmp_path):
    # Un feutrage de traits de 1 mm espacés de 3 mm : aucune mise en conformité douce n'existe.
    image, draw = canvas()
    for k in range(60, 740, 6):
        draw.line([(k * GRID, 60 * GRID), (k * GRID, 740 * GRID)], fill=0, width=2 * GRID)
    result = conformance.conform_png(save(image, tmp_path / "feutrage.png"), SPEC)
    report = result["report"]
    assert report["accepted"] is (not report["remaining_codes"])
    assert report["changed_area_percent"] > 20  # l'écart est chiffré


def test_provisional_density_preserves_every_opening():
    from shapely import union_all

    holes = [box(x - 13, y - 13, x + 13, y + 13) for x in range(40, 361, 40) for y in range(40, 361, 40)]
    shape = box(0, 0, 400, 400).difference(union_all(holes))
    before = check_svg(conformance._write(shape, SPEC), SPEC)
    assert {f["code"] for f in before["findings"]} == {"CUT_DENSITY"}
    fixed, _, check, report = conformance.conform_geometry(shape, SPEC)
    assert fixed.equals(shape)
    assert report["changed_area_percent"] == 0
    assert check["geometry_status"] == "review_required"
    assert conformance._regular_openings(shape, before, SPEC, None) is None


def test_local_repairs_count_the_new_frame_even_when_no_attachment_changes():
    panel = box(0, 0, 400, 400)
    thin_frame = panel.difference(box(5, 5, 395, 395))
    repaired, _, _, report = conformance.local_attachments(thin_frame, SPEC)
    added = repaired.difference(thin_frame).area
    assert report["frame_added_mm2"] == pytest.approx(added)
    assert added == pytest.approx(390**2 - 360**2)
    assert report["changed_area_percent"] == 0
    assert "cadre complété" in conformance.describe_repair(conformance.repair_summary(report))
