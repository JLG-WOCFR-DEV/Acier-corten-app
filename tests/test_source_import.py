import json
import shutil

import pytest
from PIL import Image
from shapely.geometry import box

from oxypanel import projects, corrections
from oxypanel.cli import process
from oxypanel.dxf import write_dxf
from oxypanel.mechanical_case import digest, file_digest
from oxypanel.model import InputError, Settings
from oxypanel.source_import import metadata, orientation_mapping
from oxypanel.svg import read_svg


def point(matrix, xy):
    a, b, c, d, e, f = matrix
    x, y = xy
    return a * x + c * y + e, b * x + d * y + f


def svg(tmp_path, viewport="10 20 50 100"):
    source = tmp_path / "input.svg"
    source.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewport}">'
        '<rect x="10" y="20" width="50" height="100" fill="black"/></svg>'
    )
    return source


def test_svg_mapping_is_uniform_invertible_and_hashed(tmp_path):
    source = svg(tmp_path)
    original = source.read_bytes()
    root = tmp_path / "project"
    projects.new_project(root, source, {"panel_width_mm": 100, "panel_height_mm": 200})
    current = projects.analyze_project(root)
    contract = current["source_import"]["contract"]
    assert current["source_import"]["state"] == "current"
    assert contract["original"]["sha256"] == file_digest(source)
    assert contract["physical_mapping"]["mm_per_unit"] == 2
    matrix = contract["physical_mapping"]["matrix"]
    inverse = contract["physical_mapping"]["inverse"]
    assert point(matrix, (10, 20)) == (0, 0)
    assert point(matrix, (60, 120)) == (100, 200)
    for xy in [(10, 20), (60, 120), (17.5, 43)]:
        assert point(inverse, point(matrix, xy)) == pytest.approx(xy)
    assert contract["sha256"] == digest({k: v for k, v in contract.items() if k != "sha256"})
    _, folder, report = projects.active(*projects.load(root))
    assert json.loads((folder / "source-import.json").read_text()) == contract
    for stage in ("normalized", "candidate"):
        item = contract[stage]
        assert file_digest(folder / item["path"]) == item["sha256"]
    assert "source-import.json" in report["artifacts"]
    assert source.read_bytes() == original
    source.unlink()
    assert projects.snapshot(root)["project"]["import_origin"]["original"] == contract["original"]


@pytest.mark.parametrize("width,height", [(100, 200.5), (100.1, 200), (100, 150)])
def test_previous_small_anisotropic_tolerance_is_refused(tmp_path, width, height):
    source = svg(tmp_path)
    with pytest.raises(InputError, match="sans déformation"):
        read_svg(source, width, height)


@pytest.mark.parametrize("orientation", range(1, 9))
def test_all_exif_orientations_have_inverse_and_correct_canvas(orientation):
    mapping = orientation_mapping(orientation, 40, 20)
    points = [(0, 0), (40, 0), (40, 20), (0, 20)]
    normalized = [point(mapping["matrix"], xy) for xy in points]
    expected = (20, 40) if orientation >= 5 else (40, 20)
    assert min(x for x, y in normalized) == 0 and min(y for x, y in normalized) == 0
    assert max(x for x, y in normalized) == expected[0]
    assert max(y for x, y in normalized) == expected[1]
    for xy in points + [(12, 7)]:
        assert point(mapping["inverse"], point(mapping["matrix"], xy)) == pytest.approx(xy)


@pytest.mark.parametrize("orientation", range(1, 9))
def test_exif_mapping_matches_actual_normalized_pixels(tmp_path, orientation):
    from oxypanel.raster import normalized_image

    source = tmp_path / "oriented.png"
    image = Image.new("RGB", (4, 2))
    for x in range(4):
        for y in range(2):
            image.putpixel((x, y), (x * 40, y * 100, 10))
    exif = image.getexif()
    exif[274] = orientation
    image.save(source, exif=exif)
    mapping = orientation_mapping(orientation, 4, 2)["matrix"]
    with normalized_image(source) as normalized:
        for x in range(4):
            for y in range(2):
                u, v = point(mapping, (x + 0.5, y + 0.5))
                assert normalized.getpixel((int(u), int(v))) == image.getpixel((x, y))


def test_exif_raster_retains_bytes_normalized_pixels_and_uniform_scale(tmp_path):
    source = tmp_path / "portrait.jpg"
    image = Image.new("RGB", (40, 20), "black")
    exif = image.getexif()
    exif[274] = 6
    image.save(source, exif=exif, dpi=(300, 300))
    original = source.read_bytes()
    root = tmp_path / "project"
    projects.new_project(root, source, {"panel_width_mm": 100, "panel_height_mm": 200})
    current = projects.analyze_project(root)
    contract = current["source_import"]["contract"]
    assert contract["input_metadata"]["raw_pixels"] == [40, 20]
    assert (contract["normalized"]["width_px"], contract["normalized"]["height_px"]) == (20, 40)
    assert contract["physical_mapping"]["mm_per_unit"] == 5
    assert contract["original_metadata"]["physical_size_from_file"] is None
    assert contract["preprocessing"][0]["orientation_applied"] == 6
    assert contract["preprocessing"][1]["reversible_pixels"] is False
    assert contract["preprocessing"][2]["engine"] == "vtracer"
    _, folder, report = projects.active(*projects.load(root))
    with Image.open(folder / contract["normalized"]["path"]) as normalized:
        assert normalized.mode == "RGB" and normalized.size == (20, 40)
    assert report["raster"]["mm_per_pixel"] == report["raster"]["mm_per_pixel_y"] == 5
    assert source.read_bytes() == original


def test_multi_panel_gap_is_exact_and_master_remains_available(tmp_path):
    source = tmp_path / "master.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 80"><rect width="340" height="80"/></svg>'
    )
    settings = Settings(panel_width_mm=100, panel_height_mm=80, panels=3, gap_mm=20)
    report = process(source, tmp_path / "out", settings)
    contract = report["source_import"]
    assert contract["physical"]["width_mm"] == 340
    assert [w["bounds_mm"] for w in contract["panel_windows"]] == [
        [0, 0, 100, 80],
        [120, 0, 220, 80],
        [240, 0, 340, 80],
    ]
    assert report["composition"]["metal_removed_in_gaps_mm2"] == 40 * 80
    assert read_svg(tmp_path / "out" / contract["candidate"]["path"], 340, 80).area == 340 * 80
    for window in contract["panel_windows"]:
        assert point(window["to_composition"], point(window["to_panel"], (260, 17))) == pytest.approx((260, 17))


def test_dxf_keeps_mm_without_rescaling_and_inverts_y(tmp_path):
    source = tmp_path / "part.dxf"
    write_dxf(source, box(10, 20, 90, 180), 200)
    report = process(source, tmp_path / "out", Settings(panel_width_mm=100, panel_height_mm=200))
    contract = report["source_import"]
    assert contract["input_metadata"]["insunits"] == 4
    assert contract["physical_mapping"]["matrix"] == [1, 0, 0, -1, 0, 200]
    assert point(contract["physical_mapping"]["matrix"], (10, 180)) == (10, 20)


def test_missing_source_dimensions_are_explicit_and_do_not_approve_import(tmp_path):
    source = tmp_path / "missing.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg"><rect width="20" height="40"/></svg>')
    assert metadata(source)["status"] == "unreadable"
    created = projects.new_project(tmp_path / "project", source)
    assert created["project"]["import_origin"]["metadata"]["width"] is None
    assert created["project"]["dirty"] and not created["panels"]
    with pytest.raises(InputError):
        projects.analyze_project(tmp_path / "project")


def test_origin_survives_correction_undo_and_original_tampering_is_detected(tmp_path):
    source = tmp_path / "source.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><rect width="100" height="200"/><rect x="40" y="50" width="20" height="100" fill="white"/></svg>'
    )
    root = tmp_path / "project"
    projects.new_project(root, source, {"panel_width_mm": 100, "panel_height_mm": 200})
    first = projects.analyze_project(root)
    origin = first["source_import"]["contract"]["original"]
    proposal = corrections.propose(root, 1, "bridge", {"start": [10, 100], "end": [90, 100], "width_mm": 8})
    corrected = corrections.apply(root, proposal["id"])
    contract = corrected["source_import"]["contract"]
    assert contract["original"] == origin and contract["input"]["sha256"] != origin["sha256"]
    assert contract["input_version"]["correction"] == proposal["id"]
    assert corrections.history(root, -1)["source_import"]["contract"]["input"]["sha256"] == origin["sha256"]
    corrections.history(root, 1)
    (root / origin["path"]).write_text("tampered")
    with pytest.raises(InputError, match="originale modifiée"):
        projects.snapshot(root)


def test_changed_configuration_marks_frozen_contract_stale(tmp_path):
    root = tmp_path / "project"
    projects.new_project(root, svg(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    first = projects.analyze_project(root)
    project = first["project"]
    project["settings"]["panel_width_mm"] = 200
    project["settings"]["panel_height_mm"] = 400
    changed = projects.configure(root, project["settings"], project["mechanical"], project["raster"])
    assert changed["source_import"]["state"] == "stale"
    assert changed["source_import"]["contract"] == first["source_import"]["contract"]
    analyzed = projects.analyze_project(root)
    assert analyzed["source_import"]["state"] == "current"
    assert analyzed["source_import"]["contract"]["physical_mapping"]["mm_per_unit"] == 4


def test_legacy_project_is_read_without_rewrite_and_unknown_provenance_is_explicit(tmp_path):
    root = tmp_path / "project"
    projects.new_project(root, svg(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    path = root / "project.json"
    data = json.loads(path.read_text())
    del data["import_origin"]
    # The current constructor also creates a journal. A legacy fixture has
    # neither its pointer nor its files; deleting origin alone is tampering.
    data.pop("review_journal")
    shutil.rmtree(root / "review-journal")
    path.write_text(json.dumps(data))
    before = path.read_bytes()
    projects.snapshot(root)
    assert path.read_bytes() == before
    analyzed = projects.analyze_project(root)
    assert analyzed["source_import"]["contract"]["provenance"]["kind"] == "unknown"
    assert "import_origin" not in analyzed["project"]


@pytest.mark.parametrize("stage", ["normalized", "candidate"])
def test_changed_normalized_or_candidate_artifact_is_not_presented_as_current(tmp_path, stage):
    root = tmp_path / "project"
    projects.new_project(root, svg(tmp_path), {"panel_width_mm": 100, "panel_height_mm": 200})
    current = projects.analyze_project(root)
    _, folder, _ = projects.active(*projects.load(root))
    (folder / current["source_import"]["contract"][stage]["path"]).write_text("changed")
    with pytest.raises(InputError, match="contrat d’import modifiée"):
        projects.snapshot(root)


def test_declared_svg_mm_are_preserved_without_overriding_project_scale(tmp_path):
    source = tmp_path / "sized.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="200mm" viewBox="0 0 100 200"><rect width="100" height="200"/></svg>'
    )
    report = process(source, tmp_path / "out", Settings(panel_width_mm=200, panel_height_mm=400))
    assert report["source_import"]["original_metadata"]["physical_size_from_file"] == {
        "width_mm": 100,
        "height_mm": 200,
    }
    assert report["source_import"]["physical_mapping"]["mm_per_unit"] == 2


def test_manual_generated_svg_has_explicit_provenance_without_connected_provider(tmp_path):
    from oxypanel.cutting_workflow import create_svg_draft

    value = '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="200mm" viewBox="0 0 100 200"><rect width="100" height="200"/></svg>'
    spec = {
        "width_mm": 100,
        "height_mm": 200,
        "thickness_mm": 3,
        "bridge_mm": 8,
        "hole_mm": 3,
        "border_mm": 10,
        "tolerance_mm": 0.15,
        "material": "acier",
        "process": "laser",
        "supplier": "à confirmer",
    }
    created = create_svg_draft(value, spec, "Créer un panneau", root=tmp_path / "drafts")
    provenance = created["source_import"]["contract"]["provenance"]
    assert provenance == {"kind": "generated_manual", "reference": "ChatGPT copier-coller", "provider_connected": False}


def test_source_changed_during_read_is_not_published_as_frozen(tmp_path, monkeypatch):
    from oxypanel import cli

    source = svg(tmp_path)
    read = cli.read_svg

    def changing(*args, **kwargs):
        geometry = read(*args, **kwargs)
        source.write_text(source.read_text().replace('fill="black"', 'fill="white"'))
        return geometry

    monkeypatch.setattr(cli, "read_svg", changing)
    with pytest.raises(InputError, match="Source modifiée pendant"):
        process(source, tmp_path / "out", Settings(panel_width_mm=100, panel_height_mm=200))
    assert not (tmp_path / "out" / "report.json").exists()


def test_unreadable_raster_keeps_an_explicit_unchecked_origin_without_fake_preview(tmp_path):
    source = tmp_path / "broken.png"
    source.write_bytes(b"not pixels")
    created = projects.new_project(tmp_path / "project", source)
    assert created["project"]["import_origin"]["metadata"]["status"] == "unreadable"
    assert created["project"]["import_origin"]["metadata"]["width"] is None
    assert "original_image" not in created and created["project"]["dirty"]
    with pytest.raises(InputError):
        projects.analyze_project(tmp_path / "project")
