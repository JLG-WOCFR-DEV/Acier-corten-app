from dataclasses import asdict

from PIL import Image, ImageDraw
import pytest
from shapely.geometry import box

from oxypanel import projects, corrections
from oxypanel.geometry import split_panels
from oxypanel.import_framing import Framing, mapping, set_framing, transform
from oxypanel.mechanical_case import file_digest
from oxypanel.model import InputError, Settings
from oxypanel.project_backup import backup_project, restore_project
from oxypanel.site_conditions import default_site
from oxypanel.source_import import metadata
from oxypanel.svg import read_svg


def picture(tmp_path, kind="alpha"):
    path = tmp_path / ("image.jpg" if kind == "exif" else "image.png")
    image = Image.new("RGBA" if kind == "alpha" else "RGB", (80, 40), (0, 0, 0, 0) if kind == "alpha" else "white")
    ImageDraw.Draw(image).rectangle((5, 5, 74, 34), fill=(0, 0, 0, 255) if kind == "alpha" else "black")
    if kind == "exif":
        exif = Image.Exif()
        exif[274] = 6
        image.save(path, exif=exif, quality=100)
    else:
        image.save(path)
    return path


def apply(root, snapshot, mode, dimensions=None, **options):
    project = snapshot["project"]
    return set_framing(
        root,
        project["updated_utc"],
        project["source"]["sha256"],
        asdict(Framing(mode, **options)),
        dimensions or {"panel_width_mm": 100, "panel_height_mm": 100, "panels": 3, "gap_mm": 10},
    )


@pytest.mark.parametrize("kind", ["alpha", "exif"])
@pytest.mark.parametrize("mode", ["crop", "pad", "adapt"])
def test_real_pixels_uniform_mapping_three_panels_and_source_recovery(tmp_path, kind, mode):
    source = picture(tmp_path, kind)
    original = source.read_bytes()
    root = tmp_path / "project"
    created = projects.new_project(root, source)
    info = metadata(source)
    dimensions = {"panel_width_mm": 100, "panel_height_mm": 100, "panels": 3, "gap_mm": 10}
    if mode == "adapt":
        dimensions["panel_height_mm"] = 320 * info["height"] / info["width"]
    configured = apply(root, created, mode, dimensions, margin=0.1 if mode == "pad" else 0)
    assert configured["project"]["dirty"] and configured["project"]["active_revision"] is None
    current = projects.analyze_project(root)
    contract = current["source_import"]["contract"]
    framing = contract["framing"]
    matrix = contract["physical_mapping"]["matrix"]
    scale = matrix[0]
    assert matrix[3] == scale and matrix[1] == matrix[2] == 0
    assert framing["clipped"] is (mode == "crop")
    assert framing["margin_fill"] == "void" and framing["recovery"] == "input"
    assert len(current["panels"]) == len(contract["panel_windows"]) == 3
    assert [w["bounds_mm"][0] for w in contract["panel_windows"]] == [0, 110, 220]
    _, folder, report = projects.active(*projects.load(root))
    pixel = read_svg(folder / "traced.svg", info["width"], info["height"], 0.001)
    expected = transform(
        pixel, {"physical_mapping": contract["physical_mapping"]}, Settings(**current["project"]["settings"])
    )
    candidate = read_svg(folder / contract["candidate"]["path"], 320, dimensions["panel_height_mm"], 0.001)
    assert candidate.symmetric_difference(expected).area < 1e-6
    assert report["raster"]["mm_per_pixel"] == report["raster"]["mm_per_pixel_y"] == scale
    if mode == "pad":
        assert candidate.area == pytest.approx(pixel.area * scale * scale)
        assert (
            box(32, dimensions["panel_height_mm"] * 0.1, 288, dimensions["panel_height_mm"] * 0.9)
            .buffer(1e-8)
            .covers(candidate)
        )
    assert original == source.read_bytes() == (root / current["project"]["source"]["path"]).read_bytes()
    assert current["source_import"]["state"] == "current"
    assert projects.snapshot(root)["source_import"] == current["source_import"]
    backup = backup_project(root, tmp_path / "backup.zip")
    restored = restore_project(backup["archive"], tmp_path / "restored")
    assert projects.snapshot(restored["directory"])["source_import"] == current["source_import"]


@pytest.mark.parametrize(
    "options",
    [
        {"mode": "stretch"},
        {"mode": "crop", "zoom": 0},
        {"mode": "crop", "zoom": 11},
        {"mode": "pad", "margin": 0.46},
        {"mode": "crop", "margin": 0.1},
        {"mode": "pad", "zoom": 2},
        {"mode": "adapt", "position_x": 0},
        {"mode": "crop", "position_y": float("nan")},
        {"mode": "crop", "zoom": True},
    ],
)
def test_invalid_framing_is_refused_without_saving(tmp_path, options):
    source = picture(tmp_path)
    root = tmp_path / "project"
    created = projects.new_project(root, source)
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        set_framing(
            root,
            created["project"]["updated_utc"],
            file_digest(source),
            options,
            {"panel_width_mm": 100, "panel_height_mm": 100, "panels": 1, "gap_mm": 0},
        )
    assert (root / "project.json").read_bytes() == before


def test_conflict_prevents_apply_and_another_users_settings_are_kept(tmp_path):
    source = picture(tmp_path)
    root = tmp_path / "project"
    created = projects.new_project(root, source)
    configured = apply(root, created, "crop")
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError) as error:
        apply(root, created, "pad")
    assert error.value.code == "import_framing_conflict"
    assert (root / "project.json").read_bytes() == before
    assert projects.snapshot(root)["project"]["import_framing"] == configured["project"]["import_framing"]


@pytest.mark.parametrize("mode", ["crop", "pad", "adapt", "place"])
def test_framing_keeps_the_panel_height_above_its_embedment(tmp_path, mode):
    root = tmp_path / "project"
    site = {**default_site(), "supports": "ground_stakes", "embedment_mm": 200}
    created = projects.new_project(root, picture(tmp_path), {"panel_height_mm": 500}, site=site)
    project_file = root / "project.json"
    before = project_file.read_bytes()
    # The 2:1 format also lets the adapt mode validate the source proportions.
    for height in (100, 200):
        dimensions = {"panel_width_mm": 2 * height, "panel_height_mm": height, "panels": 1, "gap_mm": 0}
        with pytest.raises(InputError, match="profondeur plantée .* rester inférieure") as error:
            apply(root, created, mode, dimensions)
        assert error.value.code == "schema"
        assert project_file.read_bytes() == before
    dimensions = {"panel_width_mm": 402, "panel_height_mm": 201, "panels": 1, "gap_mm": 0}
    apply(root, created, mode, dimensions)
    _, project = projects.load(root)
    assert project["settings"]["panel_height_mm"] == 201
    assert project["site"] == site
    assert project["import_framing"]["options"]["mode"] == mode


def test_adapt_requires_explicit_correct_physical_format_and_foreign_fields_are_rejected(tmp_path):
    source = picture(tmp_path)
    root = tmp_path / "project"
    created = projects.new_project(root, source)
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError) as error:
        apply(root, created, "adapt")
    assert error.value.code == "import_framing_ratio"
    for extra in ({"panels": 1.5}, {"panel_width_mm": True}, {"gap_mm": float("inf")}, {"thickness_mm": 4}):
        dimensions = {"panel_width_mm": 100, "panel_height_mm": 100, "panels": 1, "gap_mm": 0, **extra}
        with pytest.raises(InputError):
            apply(root, created, "crop", dimensions)
    assert (root / "project.json").read_bytes() == before


def test_crop_translation_inverse_zoom_and_gap_removal_are_exact():
    info = {"status": "known", "format": "raster", "units": "px", "width": 80, "height": 40}
    settings = Settings(panel_width_mm=100, panel_height_mm=100, panels=3, gap_mm=10)
    framed = mapping(
        info,
        settings,
        {"schema_version": 1, "source_sha256": "a" * 64, "options": asdict(Framing("crop", 0.25, 0.75, 2))},
    )
    forward = framed["physical_mapping"]["matrix"]
    inverse = framed["physical_mapping"]["inverse"]
    assert forward == [8, 0, 0, 8, -80, -165]
    for x, y in [(0, 0), (80, 40), (37.5, 22)]:
        tx, ty = forward[0] * x + forward[4], forward[3] * y + forward[5]
        assert (inverse[0] * tx + inverse[4], inverse[3] * ty + inverse[5]) == pytest.approx((x, y))
    result = transform(box(0, 0, 80, 40), framed, settings)
    assert result.bounds == (0, 0, 320, 100)


def test_framing_survives_correction_undo_redo_without_being_applied_twice(tmp_path):
    source = tmp_path / "full.png"
    image = Image.new("RGB", (80, 40), "black")
    ImageDraw.Draw(image).rectangle((35, 15, 44, 24), fill="white")
    image.save(source)
    root = tmp_path / "project"
    created = projects.new_project(root, source)
    apply(root, created, "crop", {"panel_width_mm": 100, "panel_height_mm": 100, "panels": 1, "gap_mm": 0}, zoom=2)
    original = projects.analyze_project(root)
    proposal = corrections.propose(root, 1, "remove_hole", {"center": [50, 50]})
    corrected = corrections.apply(root, proposal["id"])
    assert "framing" not in corrected["source_import"]["contract"]
    assert corrected["panels"][0]["metrics"]["metal_area_mm2"] == pytest.approx(10000)
    undone = corrections.history(root, -1)
    assert undone["source_import"]["contract"]["framing"] == original["source_import"]["contract"]["framing"]
    redone = corrections.history(root, 1)
    assert "framing" not in redone["source_import"]["contract"]


def test_new_layout_invalidates_old_analysis_and_recoverable_draft_base(tmp_path):
    source = picture(tmp_path)
    root = tmp_path / "project"
    created = projects.new_project(root, source)
    first = apply(root, created, "crop")
    analyzed = projects.analyze_project(root)
    second = apply(root, analyzed, "crop", zoom=2)
    assert second["source_import"]["state"] == "stale"
    assert first["settings_base_sha256"] != second["settings_base_sha256"]
    assert second["project"]["active_revision"] == analyzed["project"]["active_revision"]
    with pytest.raises(InputError, match="Analyser"):
        projects.active(*projects.load(root))


def logo(tmp_path):
    path = tmp_path / "logo.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="256px" height="256px" viewBox="10 10 256 256">'
        '<path d="M10 10H266V266H10Z M60 60V216H216V60Z" fill-rule="evenodd"/></svg>'
    )
    return path


@pytest.mark.parametrize("motif", ["metal", "cut"])
def test_svg_with_other_proportions_is_placed_freely_on_the_plate(tmp_path, motif):
    source = logo(tmp_path)
    root = tmp_path / "project"
    created = projects.new_project(root, source)
    assert created["original_image"].startswith("data:image/svg+xml;base64,")
    plate = {"panel_width_mm": 900, "panel_height_mm": 1800, "panels": 1, "gap_mm": 0}
    apply(root, created, "place", plate, position_x=0.5, position_y=0.25, zoom=0.5, motif=motif)
    current = projects.analyze_project(root)
    contract = current["source_import"]["contract"]
    side = 900 * 0.5
    assert contract["framing"]["source_bounds_mm"] == pytest.approx([225, 450 - side / 2, 675, 450 + side / 2])
    assert contract["framing"]["margin_fill"] == ("metal" if motif == "cut" else "void")
    scale = side / 256
    assert contract["physical_mapping"]["matrix"] == pytest.approx([scale, 0, 0, scale, 225 - 10 * scale, 225 - 10 * scale])
    ring = side**2 - (156 * scale) ** 2
    expected = 900 * 1800 - ring if motif == "cut" else ring
    assert current["panels"][0]["metrics"]["metal_area_mm2"] == pytest.approx(expected, rel=1e-6)
    assert current["source_import"]["state"] == "current"


def test_placed_motif_is_clipped_at_the_plate_edge_and_invalid_placements_are_refused():
    info = {"status": "known", "format": "svg", "units": "svg_user_unit", "width": 100, "height": 50,
            "viewport": [0, 0, 100, 50]}
    settings = Settings(panel_width_mm=200, panel_height_mm=200, panels=1, gap_mm=0)
    framing = {"schema_version": 1, "source_sha256": "a" * 64,
               "options": asdict(Framing("place", 1, 0.5, 1, motif="metal"))}
    framed = mapping(info, settings, framing)
    assert framed["framing"]["clipped"] is True
    assert transform(box(0, 0, 100, 50), framed, settings).bounds == pytest.approx((100, 50, 200, 150))
    for options in ({"mode": "place", "zoom": 0.01}, {"mode": "place", "margin": 0.1}, {"mode": "crop", "motif": "hole"}):
        with pytest.raises(InputError):
            Framing(**options)


@pytest.mark.parametrize("panels", [1, 2])
def test_crop_flush_with_a_cutout_keeps_only_metal(tmp_path, panels):
    """The clip shares an edge with the cutout: GEOS then returns that edge beside the metal."""
    source = tmp_path / "flush.png"
    image = Image.new("RGB", (100, 240), "white")
    drawing = ImageDraw.Draw(image)
    drawing.rectangle((0, 0, 99, 19), fill="black")
    drawing.rectangle((0, 40, 99, 199), fill="black")
    image.save(source)
    root = tmp_path / "project"
    created = projects.new_project(root, source)
    width = 900 if panels == 1 else 440
    size = {"panel_width_mm": width, "panel_height_mm": 1800, "panels": panels, "gap_mm": 0 if panels == 1 else 20}
    apply(root, created, "crop", size)
    result = projects.analyze_project(root)
    assert len(result["panels"]) == panels
    assert result["source_import"]["contract"]["cleanup"]["after"]["area_mm2"] == pytest.approx(900 * 160 * 9)


def test_panel_window_flush_with_a_cutout_keeps_only_metal():
    settings = Settings(panel_width_mm=100, panel_height_mm=100, panels=2, gap_mm=10)
    metal = box(0, 0, 210, 100).difference(box(80, 20, 130, 80)).difference(box(110, 0, 140, 10))
    touching = metal.union(box(100, 40, 120, 60))
    for piece in split_panels(touching, settings):
        assert piece.geom_type in ("Polygon", "MultiPolygon") and piece.area > 0
