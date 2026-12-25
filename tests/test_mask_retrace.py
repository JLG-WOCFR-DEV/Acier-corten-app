"""A drawing imported before the contours were centred is traced again from the image the project keeps."""

import json
import math

import pytest
from PIL import Image, ImageDraw

from oxypanel import conformance, corrections, desktop_worker, mask_trace, projects
from oxypanel import cutting_workflow as workflow
from oxypanel.model import InputError
from oxypanel.svg import read_svg

SPEC = dict(
    width_mm=200, height_mm=300, thickness_mm=3, border_mm=20, bridge_mm=8, hole_mm=8, tolerance_mm=0.15,
    process="laser", material="S355J2W", supplier="Oxymax",
)  # fmt: skip


def picture(path):
    """Black metal with one slanted leaf-shaped opening, wide enough to be cut."""
    image = Image.new("L", (800, 1200), 0)
    leaf = [
        (400 + 190 * math.cos(t) - 60 * math.sin(t), 600 + 330 * math.sin(t) + 90 * math.cos(t))
        for t in (k * math.pi / 90 for k in range(180))
    ]
    ImageDraw.Draw(image).polygon(leaf, fill=255)
    image.save(path)
    return path


def create(root, source, **options):
    mask = dict(spec=SPEC, description="Feuille", prompt="Masque", target=70, tolerance=20, **options)
    workflow.create_mask_project(root, source, mask)
    projects.analyze_project(root)
    return root


@pytest.fixture
def former(tmp_path, monkeypatch):
    """The same image as an older version of the app kept it: along its pixels."""

    def refused(*_args, **_kwargs):
        raise InputError("trop de contours", code="vectorization_output")

    with monkeypatch.context() as patch:
        patch.setattr("oxypanel.raster.vectorize", refused)
        patch.setattr(conformance, "FALLBACK_SIMPLIFY_PX", 0)
        return create(tmp_path / "ancien", picture(tmp_path / "feuille.png"))


def drawn(root):
    source = projects.load(root)[1]["source"]
    return read_svg(root / source["path"], 200, 300, 0.15)


def codes(root):
    _, _, report = projects.active(root, projects.load(root)[1])
    return [f["code"] for f in report["panels"][0]["findings"]]


def retrace(root, **options):
    return corrections.propose(root, 1, "retrace", {}, **options)


def test_the_drawing_becomes_that_of_a_new_import_and_undo_gives_the_former_one_back(former, tmp_path):
    fresh = create(tmp_path / "neuf", tmp_path / "feuille.png")
    before = drawn(former)
    assert "STEPPED_CONTOUR" in codes(former) and "STEPPED_CONTOUR" not in codes(fresh)
    written = (former / "project.json").read_bytes()
    proposal = retrace(former)
    assert (former / "project.json").read_bytes() == written, "a proposal changes nothing"
    assert proposal["operation"] == "retrace" and proposal["parameters"]["corrections"] == 0
    applied = corrections.apply(former, proposal["id"])
    assert drawn(former).symmetric_difference(drawn(fresh)).area < 1e-3
    # The proposal announced the findings of the applied drawing, judged at the resolution of the image.
    assert [f["code"] for f in proposal["after"]["findings"]] == [
        code for code in codes(former) if code not in ("MASK_OCCLUSION", "BORDER_INTERRUPTED")
    ]
    assert codes(former) == codes(fresh)
    rules = applied["panels"][0]["rules"]
    assert rules["source_mm_per_pixel"] == pytest.approx(0.25)
    corrections.history(former, -1)
    assert drawn(former).equals(before)
    corrections.history(former, 1)
    assert drawn(former).symmetric_difference(drawn(fresh)).area < 1e-3
    with pytest.raises(InputError, match="déjà celui"):
        retrace(former)


def test_later_corrections_are_announced_before_they_leave_the_drawing(former):
    assert projects.snapshot(former)["image_retrace"]["corrections"] == 0
    parameters = {"center": [100, 60], "radius_mm": 20, "amount_mm": 1}
    # Metal added on the edge of the opening.
    parameters["center"] = list(max(drawn(former).interiors, key=lambda r: r.length).coords[0])
    corrections.apply(former, corrections.propose(former, 1, "thicken", parameters)["id"])
    assert projects.snapshot(former)["image_retrace"]["corrections"] == 1
    proposal = retrace(former)
    assert proposal["parameters"]["corrections"] == 1
    assert corrections.apply(former, proposal["id"])["image_retrace"]["corrections"] == 0


def test_a_protected_zone_refuses_the_new_contour(former):
    with pytest.raises(InputError, match="Retracer l’image changerait le dessin dans une zone protégée"):
        retrace(former, preserved_zones=[[40, 40, 120, 220]])
    # Applying checks the zones of the moment, not those of the preparation.
    proposal = retrace(former)
    with pytest.raises(InputError, match="zone de dessin protégée"):
        corrections.apply(former, proposal["id"], preserved_zones=[[40, 40, 120, 220]])


def test_the_attachments_asked_for_at_import_are_made_again(tmp_path):
    root = create(tmp_path / "projet", picture(tmp_path / "feuille.png"), local_attachments=True)
    with pytest.raises(InputError, match="déjà celui"):
        retrace(root)


def test_only_a_project_that_keeps_its_image_offers_it(former, tmp_path):
    root, project = projects.load(former)
    brief = workflow.load_project_brief(root)
    assert mask_trace.available(project, brief) is not None
    assert mask_trace.available(project, None) is None
    assert mask_trace.available(project, {k: v for k, v in brief.items() if k != "image_mask"}) is None
    assert mask_trace.available({**project, "settings": {**project["settings"], "panels": 2}}, brief) is None
    picture(tmp_path / "simple.png")
    projects.new_project(tmp_path / "simple", tmp_path / "simple.png", project["settings"])
    assert "image_retrace" not in projects.snapshot(tmp_path / "simple")
    assert "image_retrace" not in json.dumps(projects.load(former)[1])


def test_a_changed_image_is_refused(former, monkeypatch):
    root, project = projects.load(former)
    image = root / project["source_versions"][0]["path"]
    kept = projects.load(former)[1]
    image.write_bytes(image.read_bytes() + b"x")
    with pytest.raises(InputError, match="image de départ a été modifiée"):
        mask_trace.drawing(root, kept, workflow.validate_spec(SPEC))


def test_the_worker_carries_the_command(former):
    request = {"operation": "propose_correction", "path": str(former), "panel": 1, "correction": "retrace"}
    assert desktop_worker.dispatch({**request, "parameters": {}})["operation"] == "retrace"
