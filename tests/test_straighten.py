"""Straightening of oblique photographs, on a drawn panel whose true cutouts are known."""

import json

import numpy as np
import pytest
from PIL import Image, ImageDraw

from oxypanel import corrections, projects, straighten
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import file_digest
from oxypanel.model import InputError
from oxypanel.project_variants import duplicate_project

PLATE = {"panel_width_mm": 600, "panel_height_mm": 1200, "panels": 1, "gap_mm": 0}
CORNERS = [[0.2, 0.1], [0.75, 0.22], [0.72, 0.8], [0.22, 0.95]]


def face_on(size=(600, 1200)):
    """True metal: a frame with eight openings, black on white."""
    picture = Image.new("RGB", size, "black")
    drawing = ImageDraw.Draw(picture)
    for row in range(4):
        for column in range(2):
            x, y = 60 + 260 * column, 60 + 280 * row
            drawing.ellipse((x, y, x + 220, y + 240), fill="white")
    return picture


def photograph(corners=CORNERS, size=(1200, 1400)):
    """The panel as seen at an angle, computed independently of the module: a linear system."""
    panel = face_on()
    seen = [(x * size[0], y * size[1]) for x, y in corners]
    system, target = [], []
    for (x, y), (u, v) in zip(seen, [(0, 0), (600, 0), (600, 1200), (0, 1200)]):
        system += [[x, y, 1, 0, 0, 0, -x * u, -y * u], [0, 0, 0, x, y, 1, -x * v, -y * v]]
        target += [u, v]
    matrix = np.linalg.solve(np.array(system, float), np.array(target, float)).tolist()
    return panel.transform(size, Image.Transform.PERSPECTIVE, matrix, Image.Resampling.BICUBIC, fillcolor="white")


def wrong(picture):
    expected = face_on().resize(picture.size, Image.Resampling.LANCZOS)
    return float(((np.asarray(picture.convert("L")) < 128) != (np.asarray(expected.convert("L")) < 128)).mean())


def created(tmp_path, picture=None):
    source = tmp_path / "photo.png"
    (picture or photograph()).save(source)
    return projects.new_project(tmp_path / "project", source, {"panel_width_mm": 600, "panel_height_mm": 1200})


def apply(snapshot, corners=CORNERS, dimensions=PLATE):
    project = snapshot["project"]
    return dispatch(
        {
            "operation": "straighten_photo",
            "path": snapshot["path"],
            "expected_updated_utc": project["updated_utc"],
            "expected_source_sha256": project["source"]["sha256"],
            "corners": corners,
            "dimensions": dimensions,
        }
    )


def test_perspective_is_removed():
    flat, record = straighten.straighten(photograph(), CORNERS, 0.5)
    assert flat.width / flat.height == pytest.approx(0.5, abs=1 / flat.height)
    assert record["size_px"] == list(flat.size)
    assert 0.3 < record["density"] < 1
    assert wrong(flat) < 0.004


def test_face_on_rectangle_is_a_plain_crop():
    picture = photograph([[0.25, 0.25], [0.75, 0.25], [0.75, 0.75], [0.25, 0.75]], (800, 1600))
    flat, record = straighten.straighten(picture, [[0.25, 0.25], [0.75, 0.25], [0.75, 0.75], [0.25, 0.75]], 0.5)
    assert flat.size == (400, 800) and record["density"] == pytest.approx(1)
    assert np.array_equal(np.asarray(flat), np.asarray(picture.crop((200, 400, 600, 1200))))


def test_result_is_bounded(monkeypatch):
    monkeypatch.setattr(straighten, "MAX_PIXELS", 50_000)
    flat, record = straighten.straighten(photograph(), CORNERS, 0.5)
    assert flat.width * flat.height <= 50_500
    assert record["density"] > 0.9 and wrong(flat) < 0.02


@pytest.mark.parametrize(
    "corners",
    [
        CORNERS[:3],
        [CORNERS[1], CORNERS[0], CORNERS[3], CORNERS[2]],  # seen from behind
        [CORNERS[0], CORNERS[2], CORNERS[1], CORNERS[3]],  # crossed
        [[0.2, 0.2], [0.8, 0.2], [0.4, 0.3], [0.2, 0.8]],  # folded inwards
        [[0.1, 0.1], [0.5, 0.1], [0.9, 0.1], [0.1, 0.9]],  # aligned
        [[-0.01, 0.1], *CORNERS[1:]],
        [[float("nan"), 0.1], *CORNERS[1:]],
        [[True, 0.1], *CORNERS[1:]],
        [[0.5, 0.5], [0.51, 0.5], [0.51, 0.51], [0.5, 0.51]],  # a dozen pixels
    ],
)
def test_impossible_corners_are_refused_and_nothing_is_written(tmp_path, corners):
    snapshot = created(tmp_path)
    before = (tmp_path / "project/project.json").read_bytes()
    with pytest.raises(InputError):
        apply(snapshot, corners)
    assert (tmp_path / "project/project.json").read_bytes() == before
    assert [p.name for p in (tmp_path / "project/sources").iterdir()] == ["original.png"]


def test_project_keeps_the_photograph_and_analyses_the_straightened_panel(tmp_path):
    snapshot = created(tmp_path)
    photo = snapshot["project"]["source"]
    assert "source_image" not in snapshot
    straightened = apply(snapshot)
    project = straightened["project"]
    record = project["source"]["straightening"]
    assert record["photo_sha256"] == photo["sha256"] and record["corners"] == CORNERS
    assert project["source_versions"][0] == photo and project["source_cursor"] == 1 and project["dirty"]
    assert project["import_framing"]["source_sha256"] == project["source"]["sha256"]
    assert straightened["original_image"] == snapshot["original_image"] != straightened["source_image"]
    root = tmp_path / "project"
    assert file_digest(root / "sources/original.png") == photo["sha256"]
    analysed = projects.analyze_project(root)
    panel = analysed["panels"][0]
    opened = 1 - panel["metrics"]["metal_area_mm2"] / (600 * 1200)
    truth = float((np.asarray(face_on().convert("L")) > 127).mean())
    assert opened == pytest.approx(truth, abs=0.004)
    # The definition stated is the photograph's where it is coarsest, not the enlarged picture's.
    revision = projects.active(root, projects.load(root)[1])[2]
    raster = revision["raster"]
    assert raster["photo_mm_per_pixel"] == pytest.approx(raster["mm_per_pixel"] / record["density"])
    assert panel["rules"]["source_mm_per_pixel"] == raster["photo_mm_per_pixel"]


def test_straightening_again_starts_from_the_photograph(tmp_path):
    first = apply(created(tmp_path), [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]])
    second = apply(first)
    assert len(second["project"]["source_versions"]) == 3
    direct = straighten.straighten(photograph(), CORNERS, 0.5)[0]
    with Image.open(tmp_path / "project" / second["project"]["source"]["path"]) as saved:
        assert np.array_equal(np.asarray(saved), np.asarray(direct))


def test_undo_gives_back_the_photograph_its_placement_and_its_dimensions(tmp_path):
    snapshot = created(tmp_path)
    framed = dispatch(
        {
            "operation": "set_import_framing",
            "path": snapshot["path"],
            "expected_updated_utc": snapshot["project"]["updated_utc"],
            "expected_source_sha256": snapshot["project"]["source"]["sha256"],
            "options": {"mode": "crop", "zoom": 1.5},
            "dimensions": PLATE,
        }
    )
    root = tmp_path / "project"
    wide = {**PLATE, "panel_width_mm": 660}
    straightened = apply(framed, dimensions=wide)
    assert straightened["project"]["settings"]["panel_width_mm"] == 660
    projects.analyze_project(root)
    undone = corrections.history(root, -1)["project"]
    assert undone["source"] == framed["project"]["source"] and not undone["dirty"]
    assert undone["settings"] == framed["project"]["settings"]
    assert undone["import_framing"] == framed["project"]["import_framing"]
    redone = corrections.history(root, 1)["project"]
    assert redone["source"]["sha256"] == straightened["project"]["source"]["sha256"]
    assert redone["settings"]["panel_width_mm"] == 660
    assert redone["import_framing"] == straightened["project"]["import_framing"]
    projects.load(root)


def test_undo_before_any_placement_shows_the_photograph_without_analysing(tmp_path):
    snapshot = created(tmp_path)
    straightened = apply(snapshot)
    projects.analyze_project(tmp_path / "project")
    undone = corrections.history(tmp_path / "project", -1)
    assert undone["project"]["source"] == snapshot["project"]["source"] and undone["project"]["dirty"]
    assert "import_framing" not in undone["project"] and "source_image" not in undone
    redone = corrections.history(tmp_path / "project", 1)["project"]
    assert redone["import_framing"] == straightened["project"]["import_framing"] and not redone["dirty"]


def test_conflicts_other_sources_and_altered_records_are_refused(tmp_path):
    snapshot = created(tmp_path)
    straightened = apply(snapshot)
    with pytest.raises(InputError, match="a changé"):
        apply(snapshot)
    with pytest.raises(InputError, match="incomplètes"):
        apply(straightened, dimensions={"panel_width_mm": 600})
    root = tmp_path / "project"
    file = root / "project.json"
    saved = file.read_text()
    for change in ({"photo_sha256": "0" * 64}, {"corners": CORNERS[::-1]}, {"density": 0.0}, {"before": {}}):
        project = json.loads(saved)
        for version in (project["source"], project["source_versions"][1]):
            version["straightening"].update(change)
        with pytest.raises(InputError):
            projects._validate_project(root, project)
    drawing = tmp_path / "motif.svg"
    drawing.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 1200"><path d="M0 0H600V1200H0Z"/></svg>')
    vector = projects.new_project(tmp_path / "vector", drawing, {"panel_width_mm": 600, "panel_height_mm": 1200})
    with pytest.raises(InputError, match="photo importée"):
        apply(vector)


def test_a_copy_of_the_project_keeps_the_straightening(tmp_path):
    apply(created(tmp_path))
    analysed = projects.analyze_project(tmp_path / "project")
    copy = duplicate_project(tmp_path / "project", analysed["project"]["updated_utc"], root=tmp_path / "library")
    assert copy["project"]["source"]["straightening"]["corners"] == CORNERS
    undone = corrections.history(copy["path"], -1)
    assert "straightening" not in undone["project"]["source"]


def test_failed_save_leaves_no_picture_behind(tmp_path, monkeypatch):
    snapshot = created(tmp_path)

    def fail(*args, **kwargs):
        raise OSError("disque plein")

    monkeypatch.setattr(projects, "save", fail)
    with pytest.raises(OSError):
        apply(snapshot)
    assert [p.name for p in (tmp_path / "project/sources").iterdir()] == ["original.png"]
