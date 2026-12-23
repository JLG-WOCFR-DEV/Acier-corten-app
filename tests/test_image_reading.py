"""Reading of photographs: colour channels, doubt and proposals, on drawn scenes whose true metal is known."""

import json
import uuid

import numpy as np
import pytest
from PIL import Image, ImageDraw

from oxypanel import image_reading, projects, raster, settings_drafts
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError

RUST, FOLIAGE, WALL, WOOD, SLATE = (150, 80, 50), (62, 112, 50), (215, 218, 222), (205, 150, 100), (105, 108, 112)


def cutouts(size=(120, 240)):
    """True metal: a frame with twelve openings."""
    mask = Image.new("1", size, 1)
    drawing = ImageDraw.Draw(mask)
    for row in range(6):
        for column in range(2):
            drawing.ellipse((14 + 50 * column, 12 + 37 * row, 54 + 50 * column, 40 + 37 * row), fill=0)
    return np.asarray(mask)


def photograph(metal_colour, void_colour, light=(0.75, 1.25), seed=3):
    """Uneven light from top to bottom and sensor noise, as outdoors."""
    metal = cutouts()
    scene = np.where(metal[..., None], metal_colour, void_colour).astype(float)
    scene *= np.linspace(*light, metal.shape[0])[:, None, None]
    scene += np.random.default_rng(seed).normal(0, 3, scene.shape)
    return Image.fromarray(np.clip(scene, 0, 255).astype(np.uint8)), metal


def read(picture, options):
    level = np.asarray(image_reading.channel(picture, options.get("reading", "light")))
    # The application thresholds the inverted channel: same rule here.
    return (255 - level if options["invert"] else level) < options["threshold"]


def wrong(picture, metal, options):
    return float((read(picture, options) != metal).mean())


def test_light_reading_is_the_grey_level_used_so_far():
    picture, _ = photograph(RUST, WALL)
    assert np.array_equal(np.asarray(image_reading.channel(picture)), np.asarray(picture.convert("L")))


@pytest.mark.parametrize(
    ("void", "metal_colour", "invert"),
    [(FOLIAGE, RUST, False), (WOOD, SLATE, True)],
    ids=["rust_on_foliage", "slate_on_wood"],
)
def test_colour_separates_metal_that_light_confuses(void, metal_colour, invert):
    picture, metal = photograph(metal_colour, void, light=(0.6, 1.25))
    threshold = image_reading.automatic_threshold(np.asarray(picture.convert("L")))
    by_light = {"threshold": threshold, "invert": False}
    assert wrong(picture, metal, by_light) > 0.05
    assert image_reading.assess(picture, by_light)
    best = image_reading.candidates(picture)[0]
    assert best["reading"] != "light" and best["invert"] is invert
    assert wrong(picture, metal, best) < 0.02
    assert image_reading.assess(picture, best) is None


def test_clear_picture_keeps_light_first_and_raises_no_doubt():
    picture, metal = photograph(RUST, (250, 250, 250), light=(1, 1))
    best = image_reading.candidates(picture)[0]
    assert best["reading"] == "light" and not best["invert"]
    assert wrong(picture, metal, best) < 0.01
    assert image_reading.assess(picture, best) is None


def test_shadow_read_as_metal_is_caught_by_the_colour():
    """The dangerous case of the pilot (f5886): a cast shadow as dark as the metal, with sharp edges."""
    picture, metal = photograph(RUST, WALL, light=(1, 1))
    shaded = np.asarray(picture).copy()
    shadow = np.roll(metal, 18, axis=1) & ~metal
    shaded[shadow] = (70, 72, 76)
    picture = Image.fromarray(shaded)
    options = {"threshold": 150, "invert": False}
    doubt = image_reading.assess(picture, options)
    assert doubt["reasons"] == ["colour_conflict"] and doubt["conflict_percent"] > 10
    assert "deux dessins différents" in image_reading.doubt_message(doubt)
    assert wrong(picture, metal, options) > 0.1
    assert wrong(picture, metal, next(c for c in image_reading.candidates(picture) if c["reading"] == "red_blue")) < 0.03


@pytest.mark.parametrize("colour", ["black", "white", (120, 60, 40)])
def test_uniform_image_has_no_reading_and_no_false_alarm(colour):
    picture = Image.new("RGB", (40, 60), colour)
    assert image_reading.candidates(picture) == []
    assert image_reading.assess(picture, {"threshold": 128, "invert": False}) is None


def test_only_the_framed_part_counts():
    picture, _ = photograph(RUST, (250, 250, 250), light=(1, 1))
    scene = Image.new("RGB", (240, 240), FOLIAGE)
    scene.paste(picture, (0, 0))
    framed = image_reading.candidates(scene, (0, 0, 120, 240))[0]
    assert framed["threshold"] == image_reading.candidates(picture)[0]["threshold"]


def test_colour_receipt_is_recorded_and_checked(tmp_path):
    picture, _ = photograph(RUST, FOLIAGE)
    source = tmp_path / "photo.png"
    picture.save(source)
    light = raster.vectorize(source, tmp_path / "light.svg", 100, repair=True)
    assert "reading" not in light
    colour = raster.vectorize(source, tmp_path / "colour.svg", 110, repair=True, reading="red_green")
    assert colour["reading"] == "red_green" and colour["normalization"]["holes"] == 12
    with pytest.raises(InputError):
        raster.vectorize(source, tmp_path / "other.svg", reading="blue")
    paths = raster._outputs(tmp_path / "stage.svg")
    receipt = raster._vectorize(source, paths["svg"], 110, repair=True, reading="red_green")
    child = type("Child", (), {"returncode": 0})()
    info = raster.image_metadata(source)
    message = json.dumps({"event": "result", "data": receipt})
    arguments = (child, paths, receipt["source_sha256"], info, 110, True, raster.DEFAULT_LIMITS, True)
    assert raster._decode_result(message, *arguments, "red_green")["reading"] == "red_green"
    with pytest.raises(InputError, match="incompatible"):
        raster._decode_result(message, *arguments, "light")


@pytest.fixture
def photo_project(tmp_path):
    picture, _ = photograph(RUST, FOLIAGE)
    source = tmp_path / "photo.png"
    picture.save(source)
    root = tmp_path / "project"
    return root, projects.new_project(root, source, {"panel_width_mm": 600, "panel_height_mm": 1200})["project"]


def configure(root, project, **options):
    return projects.configure(root, project["settings"], project["mechanical"], {**project["raster"], **options})


def test_project_warns_then_clears_once_a_proposed_reading_is_applied(photo_project):
    root, project = photo_project
    proposed = dispatch(
        {
            "operation": "suggest_readings",
            "path": str(root),
            "expected_source_sha256": project["source"]["sha256"],
            "settings": project["settings"],
        }
    )
    best = proposed["readings"][0]
    assert best["reading"] == "red_green" and best["thumbnail"].startswith("data:image/png;base64,")
    assert not any(key.startswith("_") for key in best)
    assert projects.load(root)[1]["raster"] == project["raster"], "nothing is applied"

    configure(root, project, threshold=90)
    doubtful = projects.analyze_project(root)["panels"][0]
    finding = next(f for f in doubtful["findings"] if f["code"] == "IMAGE_READING")
    assert finding["severity"] == "warning" and "essayez une autre lecture" in finding["message"]
    cutting = next(line for line in doubtful["verdict"]["criteria"] if line["criterion"] == "cutting")
    assert cutting["status"] != "ok" and "IMAGE_READING" in cutting["codes"]

    configure(root, project, **{key: best[key] for key in ("reading", "threshold", "invert")})
    clear = projects.analyze_project(root)
    assert "IMAGE_READING" not in {f["code"] for f in clear["panels"][0]["findings"]}
    assert clear["panels"][0]["metrics"]["holes"] == 12
    assert clear["source_import"]["contract"]["preprocessing"][2]["reading"] == "red_green"
    with pytest.raises(InputError):
        image_reading.project_candidates(root, "0" * 64, project["settings"])


def test_doubtful_candidate_can_still_be_prepared_and_applied(photo_project):
    from oxypanel import import_candidates

    root, project = photo_project
    candidate = import_candidates.prepare(
        root, project["updated_utc"], project["source"]["sha256"], project["active_revision"],
        project["settings"], project["mechanical"], {**project["raster"], "threshold": 90},
    )
    assert any(f["code"] == "IMAGE_READING" for f in candidate["after_panels"][0]["findings"])
    applied = import_candidates.apply(
        root, candidate["id"], candidate["sha256"], project["updated_utc"], project["source"]["sha256"],
        project["active_revision"],
    )
    assert any(f["code"] == "IMAGE_READING" for f in applied["panels"][0]["findings"])


def test_reading_survives_an_editing_copy_and_unknown_ones_are_refused(photo_project):
    root, _ = photo_project
    current = projects.snapshot(root)
    values = settings_drafts.values(current["project"])
    values["raster"] = {**values["raster"], "reading": "red_blue"}
    settings_drafts.save_draft(root, str(uuid.uuid4()), 1, current["settings_base_sha256"], values)
    assert projects.snapshot(root)["settings_drafts"][0]["values"]["raster"]["reading"] == "red_blue"
    values["raster"] = {**values["raster"], "reading": "blue"}
    with pytest.raises(InputError):
        settings_drafts.save_draft(root, str(uuid.uuid4()), 1, current["settings_base_sha256"], values)
    with pytest.raises(InputError):
        configure(root, current["project"], reading="blue")
