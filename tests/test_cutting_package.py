import json
from pathlib import Path
import shutil
import zipfile

import pytest
from oxypanel import corrections, cutting_workflow, projects, workshop_profile
from oxypanel.cutting_package import export_package, inspect_package
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg
from test_svg_bridge_export import SPEC, source


def draft(tmp_path, repair=False):
    svg = source() if repair else source().replace('<rect x="70" y="80" width="30" height="40" fill="black"/>', "")
    return cutting_workflow.create_svg_draft(
        svg, SPEC, "Brief de découpe", root=tmp_path / "library", repair_disconnected=repair, description="Mon arbre"
    )


def test_package_is_portable_verified_and_contains_quantities_and_provenance(tmp_path):
    data = draft(tmp_path)
    root = Path(data["path"])
    state = workshop_profile.load(root)
    profile = state["profile"]
    profile["name"] = "Oxymax"
    rule = profile["rules"]["bridges"]
    rule.update(value="8 mm à confirmer", source="Proposition client", date="2026-10-02")
    workshop_profile.save(root, state["etag"], profile)
    result = dispatch(
        dict(
            operation="export_cutting_package",
            path=str(root),
            destination=str(tmp_path / "atelier.zip"),
            expected_revision=data["project"]["active_revision"],
            quantity=4,
        )
    )
    assert result["archive_verified"] and result["quantity_per_panel"] == 4
    shutil.copyfile(result["file"], tmp_path / "moved.zip")
    manifest = inspect_package(tmp_path / "moved.zip")
    assert manifest["panels"][0]["quantity"] == 4 and manifest["panels"][0]["width_mm"] == 200
    assert manifest["rereads"][0]["svg"]["passed"] and manifest["rereads"][0]["dxf"]["passed"]
    assert manifest["purpose"] == "review_and_quote_not_manufacturing_authorization"
    with zipfile.ZipFile(result["file"]) as archive:
        assert {
            "geometry/panel-01.svg",
            "geometry/panel-01.dxf",
            "geometry/report.html",
            "geometry/report.json",
            "cutting-brief.json",
            "workshop-profile.json",
        } <= set(archive.namelist())
        assert json.loads(archive.read("cutting-brief.json"))["description"] == "Mon arbre"
        assert (
            json.loads(archive.read("workshop-profile.json"))["profile"]["rules"]["bridges"]["source"]
            == "Proposition client"
        )
        assert (
            "quantité" in archive.read("index.html").decode().lower()
            or "Quantité" in archive.read("index.html").decode()
        )
        assert 'fill="black"' in archive.read("geometry/panel-01.svg").decode()


@pytest.mark.parametrize("quantity", [0, -1, 1000, True, 1.5, "2", None])
def test_invalid_quantity_never_creates_archive(tmp_path, quantity):
    data = draft(tmp_path)
    with pytest.raises(InputError, match="Quantité"):
        export_package(data["path"], str(tmp_path / "bad.zip"), data["project"]["active_revision"], quantity)
    assert not (tmp_path / "bad.zip").exists()


def test_refused_panel_preview_only_and_stale_revision_block_export(tmp_path):
    data = draft(tmp_path, True)
    revision = data["project"]["active_revision"]
    proposal = corrections.suggest_bridge(data["path"], 1)
    with pytest.raises(InputError, match="Tous les panneaux"):
        export_package(data["path"], str(tmp_path / "bad.zip"), revision)
    applied = corrections.apply(data["path"], proposal["id"])
    with pytest.raises(InputError, match="révision a changé"):
        export_package(data["path"], str(tmp_path / "stale.zip"), revision)
    assert export_package(data["path"], str(tmp_path / "good.zip"), applied["project"]["active_revision"])[
        "archive_verified"
    ]


def test_existing_destination_and_publication_race_are_preserved(tmp_path, monkeypatch):
    data = draft(tmp_path)
    target = tmp_path / "exists.zip"
    target.write_bytes(b"original")
    with pytest.raises(InputError, match="déjà présente"):
        export_package(data["path"], str(target), data["project"]["active_revision"])
    assert target.read_bytes() == b"original"
    target.unlink()
    import oxypanel.cutting_package as package

    def race(source, destination):
        Path(destination).write_bytes(b"created while preparing")
        raise FileExistsError("race")

    # panel_export also publishes with os.link: trigger the race only on final ZIP publication.
    original_link = __import__("posix").link
    monkeypatch.setattr(
        package.os, "link", lambda a, b: race(a, b) if Path(b).suffix == ".zip" else original_link(a, b)
    )
    with pytest.raises(InputError, match="interrompu"):
        export_package(data["path"], str(target), data["project"]["active_revision"])
    assert target.read_bytes() == b"created while preparing"
    assert not list(tmp_path.glob(".acier-atelier-*"))


def test_tampered_archive_and_revision_artifact_are_refused(tmp_path):
    data = draft(tmp_path)
    target = tmp_path / "good.zip"
    export_package(data["path"], str(target), data["project"]["active_revision"])
    with zipfile.ZipFile(target) as original, zipfile.ZipFile(tmp_path / "bad.zip", "w") as changed:
        for name in original.namelist():
            changed.writestr(name, b"changed" if name == "geometry/panel-01.svg" else original.read(name))
    with pytest.raises(InputError, match="modifiée"):
        inspect_package(tmp_path / "bad.zip")
    root, project = projects.load(data["path"])
    _, folder, _ = projects.active(root, project)
    (folder / "panel-01.svg").write_text("changed")
    with pytest.raises(InputError, match="modifié"):
        export_package(root, str(tmp_path / "tampered.zip"), project["active_revision"])
    assert not (tmp_path / "tampered.zip").exists()


def test_resume_uses_current_applied_svg_and_never_restores_a_verdict(tmp_path):
    data = draft(tmp_path, True)
    proposal = corrections.suggest_bridge(data["path"], 1)
    applied = corrections.apply(data["path"], proposal["id"])
    resumed = dispatch(dict(operation="resume_cutting_workflow", path=data["path"]))
    assert resumed["description"] == "Mon arbre" and resumed["source_changed"]
    assert resumed["revision"] == applied["project"]["active_revision"]
    assert "geometry_status" not in resumed
    checked = cutting_workflow.check_svg(resumed["svg"], resumed["spec"])
    assert checked["metrics"]["metal_components"] == 1


def test_preview_layers_and_brief_border_match_applied_analysis(tmp_path):
    svg = source().replace('<rect x="70" y="80" width="30" height="40" fill="black"/>', "")
    data = cutting_workflow.create_svg_draft(svg, {**SPEC, "border_mm": 25}, "Large bordure", root=tmp_path / "library")
    root = Path(data["path"])
    parameters = dict(center=[100, 150])
    preview = corrections.preview(root, 1, "remove_hole", parameters)
    assert any(f["code"] == "BORDER_INTERRUPTED" for f in preview["before"]["findings"])
    assert not any(f["code"] == "BORDER_INTERRUPTED" for f in preview["after"]["findings"])
    assert preview["removed_metal_mm2"] == 0 and preview["added_metal_mm2"] > 0
    path = tmp_path / "added.svg"
    path.write_text(preview["added_svg"])
    geometry = read_svg(path, 200, 300, 0.15)
    assert geometry.area == pytest.approx(preview["added_metal_mm2"])
    proposal = corrections.propose(root, 1, "remove_hole", parameters)
    applied = corrections.apply(root, proposal["id"])
    assert {f["code"] for f in preview["after"]["findings"]} == {f["code"] for f in applied["panels"][0]["findings"]}


def test_delta_layers_separate_added_and_removed_metal(tmp_path):
    from shapely.geometry import box

    before = box(0, 0, 100, 100)
    after = box(50, 0, 150, 100)
    layers = corrections.difference_layers(before, after, Settings(panel_width_mm=200, panel_height_mm=300))
    for key, expected in [("added_svg", after.difference(before)), ("removed_svg", before.difference(after))]:
        path = tmp_path / (key + ".svg")
        path.write_text(layers[key])
        geom = read_svg(path, 200, 300, 0.15)
        assert geom.symmetric_difference(expected).area < 1e-8


def test_stale_brief_blocks_resume_and_package(tmp_path):
    data = draft(tmp_path)
    path = Path(data["path"]) / "cutting-brief.json"
    brief = json.loads(path.read_text())
    brief["description"] = "Modified"
    path.write_text(json.dumps(brief))
    with pytest.raises(InputError, match="brief a changé"):
        cutting_workflow.resume_workflow(data["path"])
    with pytest.raises(InputError, match="brief a changé"):
        export_package(data["path"], str(tmp_path / "bad.zip"), data["project"]["active_revision"])


def test_dirty_project_requires_analysis_and_resume_refreshes_settings(tmp_path):
    data = draft(tmp_path)
    p = data["project"]
    p["settings"]["thickness_mm"] = 4
    projects.configure(data["path"], p["settings"], p["mechanical"], p["raster"])
    with pytest.raises(InputError, match="Analyser"):
        export_package(data["path"], str(tmp_path / "dirty.zip"), p["active_revision"])
    projects.analyze_project(data["path"])
    resumed = cutting_workflow.resume_workflow(data["path"])
    assert resumed["settings_changed"] and resumed["spec"]["thickness_mm"] == 4


def test_all_panels_export_without_chatgpt_brief_and_one_refused_panel_blocks(tmp_path):
    source_file = tmp_path / "triptych.svg"
    source_file.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 660 300"><rect width="660" height="300" fill="black"/></svg>'
    )
    root = tmp_path / "triptych"
    projects.new_project(root, source_file, {"panel_width_mm": 200, "panel_height_mm": 300, "panels": 3, "gap_mm": 30})
    data = projects.analyze_project(root)
    target = tmp_path / "triptych.zip"
    export_package(root, str(target), data["project"]["active_revision"], 2)
    manifest = inspect_package(target)
    assert len(manifest["panels"]) == 3
    assert all(p["quantity"] == 2 for p in manifest["panels"])
    assert "geometry/panel-03.dxf" in manifest["files"] and "cutting-brief.json" not in manifest["files"]
    with pytest.raises(InputError, match="ne contient pas de brief"):
        cutting_workflow.resume_workflow(root)
    # Keep panel 1 good, detach two pieces in panel 3 through a new source project.
    source_file.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 660 300"><rect width="430" height="300" fill="black"/><rect x="480" y="80" width="30" height="40" fill="black"/><rect x="550" y="80" width="30" height="40" fill="black"/></svg>'
    )
    refused = tmp_path / "refused"
    projects.new_project(
        refused, source_file, {"panel_width_mm": 200, "panel_height_mm": 300, "panels": 3, "gap_mm": 30}
    )
    data = projects.analyze_project(refused)
    assert data["panels"][0]["geometry_status"] != "rejected" and data["panels"][2]["geometry_status"] == "rejected"
    with pytest.raises(InputError, match="Tous les panneaux"):
        export_package(refused, str(tmp_path / "refused.zip"), data["project"]["active_revision"])


def test_index_escapes_user_supplied_project_and_supplier_names(tmp_path):
    data = draft(tmp_path)
    root, p = projects.load(data["path"])
    p["name"] = "<script>alert(1)</script>"
    projects.save(root, p)
    target = tmp_path / "escaped.zip"
    export_package(root, str(target), p["active_revision"])
    with zipfile.ZipFile(target) as archive:
        value = archive.read("index.html").decode()
        assert "<script>" not in value and "&lt;script&gt;" in value
        report = json.loads(archive.read("geometry/report.json"))
        assert report["cutting_brief"]["sha256"] == inspect_package(target)["files"]["cutting-brief.json"]["sha256"]


@pytest.mark.parametrize("extra", ["../outside.svg", "/absolute.svg", "geometry\\outside.svg", "unexpected.txt"])
def test_package_refuses_unsafe_or_uninventoried_entries(tmp_path, extra):
    data = draft(tmp_path)
    target = tmp_path / "good.zip"
    export_package(data["path"], str(target), data["project"]["active_revision"])
    with zipfile.ZipFile(target, "a") as archive:
        archive.writestr(extra, "test")
    with pytest.raises(InputError, match="modifiée"):
        inspect_package(target)


@pytest.mark.parametrize(
    "manifest",
    [
        [],
        None,
        {},
        dict(schema_version=True, kind="CuttingReviewPackage", files={}),
        dict(schema_version=1, kind="CuttingReviewPackage", files=[]),
        dict(schema_version=1, kind="CuttingReviewPackage", files={"index.html": None}),
    ],
)
def test_invalid_manifest_reports_a_readable_refusal(tmp_path, manifest):
    target = tmp_path / "invalid.zip"
    with zipfile.ZipFile(target, "w") as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
    with pytest.raises(InputError, match="Archive atelier illisible"):
        inspect_package(target)
