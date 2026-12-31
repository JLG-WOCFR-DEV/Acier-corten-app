"""Tests for P1.5 vector reinsertion outside AI retouch mask and provenance archiving."""

from PIL import Image, ImageDraw
import pytest
from shapely import wkt
from shapely.geometry import Polygon, box

from oxypanel import ai_retouch, corrections, projects
from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg, write_svg


def _make_panel_svg(path, *, extra_cutout=False, gap_mm=6.0):
    half = gap_mm / 2.0
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
        '<path fill-rule="evenodd" d="'
        "M0 0H200V300H0Z "
        f"M20 20H180V{150 - half:g}H20Z "
        f"M20 {150 + half:g}H130V280H20Z "
        "M140 220H170V260H140Z"
        + (" M40 60H80V90H40Z" if extra_cutout else "")
        + '"/>'
        "</svg>"
    )
    path.write_text(svg, encoding="utf8")


def _setup_project(tmp_path, *, with_brief=True):
    svg = tmp_path / "motif.svg"
    _make_panel_svg(svg)
    proj = tmp_path / "project"
    projects.new_project(
        proj,
        svg,
        {
            "panel_width_mm": 200.0,
            "panel_height_mm": 300.0,
            "thickness_mm": 3.0,
            "ligament_alert_mm": 10.0,
            "hole_alert_mm": 3.0,
            "tolerance_mm": 0.15,
        },
    )
    if with_brief:
        spec = {
            "width_mm": 200.0,
            "height_mm": 300.0,
            "thickness_mm": 3.0,
            "bridge_mm": 10.0,
            "hole_mm": 3.0,
            "border_mm": 20.0,
            "tolerance_mm": 0.15,
            "process": "laser",
            "material": "Acier Corten A",
            "supplier": "Oxymax",
            "protected_zones": [[0.0, 0.0, 18.0, 18.0]],
        }
        write_json(
            proj / "cutting-brief.json",
            {
                "schema_version": 1,
                "kind": "CuttingBrief",
                "prompt": "Panneau géométrique bambou",
                "description": "Test P1.5",
                "spec": spec,
                "source_sha256": file_digest(svg),
            },
        )
    projects.analyze_project(proj)
    return proj


def _draw_retouched_png(path, *, widen_bridge=True, stray_outside=True, corrupt_leaf_box=True, cut_frame_inside=False):
    # 4 px/mm => 800 x 1200 px
    scale = 4
    img = Image.new("RGB", (200 * scale, 300 * scale), "black")
    draw = ImageDraw.Draw(img)
    # Upper cutout: Y in [20, 147] normally, or narrowed inside left mask if widen_bridge=True
    upper_bottom = 147 * scale if not widen_bridge else 142 * scale
    draw.rectangle([20 * scale, 20 * scale, 180 * scale, upper_bottom], fill="white")
    draw.rectangle([20 * scale, 153 * scale, 130 * scale, 280 * scale], fill="white")
    # Preserve lower cutout [140, 220, 30, 40] -> X=[140,170], Y=[220,260]
    if not corrupt_leaf_box:
        draw.rectangle([140 * scale, 220 * scale, 170 * scale, 260 * scale], fill="white")
    # Deliberate massive AI drift OUTSIDE the mask zone (adds large filled bar in upper cutout)
    if stray_outside:
        draw.rectangle([30 * scale, 40 * scale, 170 * scale, 100 * scale], fill="black")
    # Deliberate frame break inside left mask [0, 130, 80, 40]
    if cut_frame_inside:
        draw.rectangle([0, 135 * scale, 15 * scale, 165 * scale], fill="white")
    img.save(path)


def test_reinsert_outside_mask_strips_drift_protects_zones_archives_and_is_reversible(tmp_path):
    proj = _setup_project(tmp_path)
    _, project = projects.load(proj)
    _, folder, _ = projects.active(proj, project)
    initial_geom = wkt.loads((folder / "panel-01.wkt").read_text())

    retouch_png = tmp_path / "chatgpt_retouch.png"
    _draw_retouched_png(retouch_png, widen_bridge=True, stray_outside=True, corrupt_leaf_box=True)

    zone_mm = [20.0, 130.0, 80.0, 40.0]
    # Include a preserved zone intersecting the upper-right of the mask to prove preserved contour fidelity too
    preserved_zones = [[90.0, 130.0, 20.0, 40.0]]

    prop = ai_retouch.propose_ai_retouch(
        proj,
        1,
        retouch_png,
        zone_mm,
        prompt="Élargir le pont gauche sans toucher aux feuilles",
        provider="chatgpt_image",
        preserved_zones=preserved_zones,
    )
    assert prop["operation"] == "ai_retouch"
    assert prop["purpose"] == "proposal_only_not_applied"
    assert prop["parameters"]["provider"] == "chatgpt_image"
    assert prop["parameters"]["source_sha256"] == file_digest(retouch_png)

    summary = prop["junction_summary"]
    assert summary["outside_zone_change_mm2"] <= 1e-6
    assert summary["preserved_change_mm2"] <= 1e-6
    assert summary["preserved_zones_intact"] is True

    archive = prop["retouch_archive"]
    assert archive["discarded_outside_drift_mm2"] > 1000.0
    assert archive["provider"] == "chatgpt_image"
    assert archive["brief_sha256"] == file_digest(proj / "cutting-brief.json")
    archive_file = proj / archive["archive_path"]
    assert archive_file.is_file()
    stored = read_json(archive_file)
    assert stored["prompt"] == "Élargir le pont gauche sans toucher aux feuilles"
    assert stored["vectorization"]["format"] == "raster"
    assert stored["seam_restored_mm2"] == archive["seam_restored_mm2"] == 0
    assert (archive_file.parent / stored["archived_source"]).is_file()

    # Apply proposal -> becomes active revision without outside drift
    applied = corrections.apply(proj, prop["id"])
    assert applied["panels"][0]["geometry_status"] in ("review_required", "checked_in_supported_scope")
    _, project_after = projects.load(proj)
    _, folder_after, _ = projects.active(proj, project_after)
    after_geom = wkt.loads((folder_after / "panel-01.wkt").read_text())
    assert after_geom.symmetric_difference(initial_geom).difference(box(20.0, 130.0, 100.0, 170.0)).area <= 1e-6

    # Undo restores original geometry verbatim
    corrections.history(proj, -1)
    _, project_undone = projects.load(proj)
    _, folder_undone, _ = projects.active(proj, project_undone)
    undone_geom = wkt.loads((folder_undone / "panel-01.wkt").read_text())
    assert undone_geom.symmetric_difference(initial_geom).area <= 1e-9


def test_enforce_nominal_metal_restores_broken_frame_inside_retouch_mask(tmp_path):
    proj = _setup_project(tmp_path)
    retouch_png = tmp_path / "broken_frame.png"
    _draw_retouched_png(retouch_png, widen_bridge=True, stray_outside=False, corrupt_leaf_box=False, cut_frame_inside=True)

    # Mask covers the left frame edge [0..20] so cut_frame_inside would break the 20mm border if uncorrected
    prop = ai_retouch.propose_ai_retouch(
        proj,
        1,
        retouch_png,
        [0.0, 130.0, 80.0, 40.0],
        provider="comfyui",
        enforce_nominal_metal=True,
    )
    assert prop["retouch_archive"]["nominal_restored_mm2"] > 100.0
    after_codes = {f["code"] for f in prop["after"]["findings"]}
    assert "BORDER_INTERRUPTED" not in after_codes


def test_reject_if_aggravated_leaves_no_proposal_when_ai_detaches_island(tmp_path):
    proj = _setup_project(tmp_path)
    # Create an SVG retouch that punches an isolated square island inside the mask zone
    _, project = projects.load(proj)
    _, folder, _ = projects.active(proj, project)
    orig = wkt.loads((folder / "panel-01.wkt").read_text())
    # Inside box [30, 130, 40, 40], add an empty frame with a floating island in the center
    modified = orig.difference(box(30.0, 135.0, 70.0, 165.0)).union(box(42.0, 143.0, 58.0, 157.0))
    retouch_svg = tmp_path / "island_retouch.svg"
    write_svg(retouch_svg, modified, 200.0, 300.0)

    before_proposals = list((proj / "proposals").glob("*")) if (proj / "proposals").exists() else []
    with pytest.raises(InputError, match="aggrave"):
        ai_retouch.propose_ai_retouch(
            proj,
            1,
            retouch_svg,
            [25.0, 130.0, 50.0, 40.0],
            provider="manual",
            reject_if_aggravated=True,
        )
    after_proposals = list((proj / "proposals").glob("*")) if (proj / "proposals").exists() else []
    assert after_proposals == before_proposals


def _plate_with_slot():
    plate = box(0, 0, 200, 300)
    return Polygon(plate.exterior.coords, [box(60, 100, 140, 200).exterior.coords])


def test_polygon_zone_keeps_exact_contours_outside_an_l_shaped_mask():
    from shapely.ops import unary_union

    settings = Settings(panel_width_mm=200, panel_height_mm=300)
    original = _plate_with_slot()
    # The AI fills the slot and also drifts by cutting a hole far outside the mask.
    retouched = box(0, 0, 200, 300).difference(box(10, 250, 40, 280))
    zone = unary_union([box(50, 90, 100, 210), box(50, 90, 150, 140)])  # L-shaped, not a rectangle
    composited, info = ai_retouch.reinsert_outside_mask(original, retouched, settings, None, zone_geometry=zone)

    assert info["zone_coords"] is None
    assert info["outside_change_mm2"] <= 1e-6
    assert composited.symmetric_difference(original).difference(zone).area <= 1e-6
    assert info["discarded_outside_drift_mm2"] == pytest.approx(30 * 30 + 80 * 100 - zone.intersection(box(60, 100, 140, 200)).area)
    assert composited.area == pytest.approx(original.area + zone.intersection(box(60, 100, 140, 200)).area)


def test_polygon_zone_touching_the_frame_restores_metal_without_overlay_errors():
    settings = Settings(panel_width_mm=200, panel_height_mm=300)
    original = _plate_with_slot()
    # The AI cuts into the 20 mm frame exactly along the mask edge.
    retouched = original.difference(box(0, 120, 30, 180))
    zone = box(0, 110, 30, 190)
    composited, info = ai_retouch.reinsert_outside_mask(
        original, retouched, settings, None, zone_geometry=zone, border_mm=20
    )
    assert info["nominal_restored_mm2"] == pytest.approx(20 * 60)
    assert composited.geom_type == "Polygon" and composited.is_valid


def test_polygon_zone_and_rectangle_are_exclusive():
    settings = Settings(panel_width_mm=200, panel_height_mm=300)
    with pytest.raises(InputError):
        ai_retouch.reinsert_outside_mask(
            _plate_with_slot(), box(0, 0, 200, 300), settings, [0, 0, 10, 10], zone_geometry=box(0, 0, 10, 10)
        )


@pytest.mark.parametrize("gap", [0.0, 5.7e-14])
def test_mask_seam_separates_holes_that_touch_at_svg_precision(tmp_path, gap):
    # A stepped mask cuts the sloping AI contour into two holes, as in 02-ramures.
    settings = Settings(panel_width_mm=400, panel_height_mm=400)
    original = box(0, 0, 400, 400)
    corner = (282.422, 210.156)
    zone = box(280, corner[1], 285, 215).union(box(corner[0], 208, 285, 215))
    removed = Polygon([(279, 207), (279, 212), (corner[0], corner[1]),
                       (corner[0], corner[1] - gap), (284, 207)])
    retouched = original.difference(removed)
    composited, info = ai_retouch.reinsert_outside_mask(
        original, retouched, settings, None, zone_geometry=zone
    )
    svg = tmp_path / "retouche.svg"
    write_svg(svg, composited, 400, 400)
    actual = read_svg(svg, 400, 400)
    assert len(actual.interiors) == 2
    assert actual.symmetric_difference(original).difference(zone).area < 1e-6
    restored = actual.difference(original.difference(removed.intersection(zone)))
    assert 0 < restored.area == pytest.approx(info["seam_restored_mm2"], abs=1e-6)
    assert restored.difference(box(282.27, 210, 282.58, 210.31)).area < 1e-6


def test_seam_repair_keeps_original_void_and_protected_drawing(tmp_path):
    settings = Settings(panel_width_mm=200, panel_height_mm=300, tolerance_mm=0.05)
    original = _plate_with_slot()
    # The protected slot ends at (140, 200), exactly where the new cut begins.
    retouched = box(0, 0, 200, 300).difference(box(140, 200, 180, 260))
    result, info = ai_retouch.reinsert_outside_mask(
        original, retouched, settings, [20, 20, 170, 260], preserved_zones=[[60, 100, 80, 100]]
    )
    assert info["preserved_change_mm2"] == 0
    assert 0 < info["seam_restored_mm2"] < 0.05**2
    assert result.difference(original).area == 0
    svg = tmp_path / "retouche.svg"
    write_svg(svg, result, 200, 300)
    assert len(read_svg(svg, 200, 300).interiors) == 2


def test_contact_far_from_seam_requires_explicit_correction():
    settings = Settings(panel_width_mm=200, panel_height_mm=300)
    retouched = _plate_with_slot().difference(box(140, 200, 180, 260))
    with pytest.raises(InputError, match="hors du bord du masque"):
        ai_retouch.reinsert_outside_mask(box(0, 0, 200, 300), retouched, settings, [10, 10, 180, 280])


def test_replay_does_not_forget_excess_outside_drift_from_first_round(tmp_path, monkeypatch):
    from scripts import benchmark_ai_reinsertion as bench

    spec = bench.conformance.default_spec()
    original = box(0, 0, 400, 400)
    first = original.difference(box(50, 50, 100, 100))
    second = first.difference(box(220, 220, 250, 250))
    monkeypatch.setattr(bench, "deflection", lambda *_: {"fleche_mm": 0.1})
    monkeypatch.setattr(bench, "check_svg", lambda *_: {"findings": []})
    _, row = bench.evaluate(second, first, box(200, 200, 300, 300), spec, 0.2, "second", tmp_path, original=original)
    assert row["hors_masque_pct"] == 0
    assert row["hors_masque_depuis_original_pct"] > bench.OUTSIDE_LIMIT_PERCENT
    assert not row["admis"]
    assert row["motif_refus"] == ["retouche hors masque depuis l’original"]
