from pathlib import Path
import pytest
from shapely import wkt
from shapely.geometry import box
from shapely.ops import unary_union

from oxypanel import projects, corrections, cutting_workflow
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg, write_svg
from oxypanel.dxf import compare


SPEC = dict(
    width_mm=200,
    height_mm=300,
    thickness_mm=3,
    bridge_mm=8,
    hole_mm=3,
    border_mm=20,
    tolerance_mm=0.15,
    process="laser",
    material="Corten à confirmer",
    supplier="Oxymax (Bretagne)",
)


def create(tmp_path, narrow=False):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
        '<rect width="200" height="300" fill="black"/>'
        '<rect x="20" y="20" width="160" height="260" fill="white"/>'
        '<rect x="60" y="60" width="30" height="30" fill="black"/>'
        '<rect x="120" y="180" width="30" height="30" fill="black"/>'
        + ('<rect x="100" y="40" width="3" height="200" fill="black"/>' if narrow else "")
        + "</svg>"
    )
    if narrow:
        svg = svg.replace('width="30" height="30"', 'width="20" height="20"')
    return cutting_workflow.create_svg_draft(
        svg, SPEC, "Motif avec plusieurs îlots", root=tmp_path / "library", repair_disconnected=True
    )


def test_group_is_one_preview_one_revision_and_one_undo_then_verified_svg_export(tmp_path):
    before = create(tmp_path)
    root = Path(before["path"])
    revision = before["project"]["active_revision"]
    source = before["project"]["source"]["sha256"]
    proposal = dispatch(dict(operation="suggest_bridges", path=str(root), panel=1, expected_revision=revision))
    assert proposal["operation"] == "bridge_group"
    assert len(proposal["parameters"]["bridges"]) == 2
    assert proposal["before"]["metrics"]["metal_components"] == 3
    assert proposal["after"]["metrics"]["metal_components"] == 1
    assert proposal["removed_metal_mm2"] == 0
    assert projects.snapshot(root)["project"]["active_revision"] == revision
    assert projects.snapshot(root)["project"]["source"]["sha256"] == source
    applied = corrections.apply(root, proposal["id"])
    assert len(applied["project"]["revisions"]) == 2
    assert applied["panels"][0]["metrics"]["metal_components"] == 1
    destination = tmp_path / "corrected.svg"
    result = dispatch(
        dict(
            operation="export_panel_svg",
            path=str(root),
            panel=1,
            destination=str(destination),
            expected_revision=applied["project"]["active_revision"],
        )
    )
    assert result["format"] == "svg" and result["svg_roundtrip"]["passed"]
    assert result["manufacturing_status"] == "not_evaluated_supplier_profile_unconfirmed"
    assert 'width="200mm"' in destination.read_text()
    _, folder, _ = projects.active(root, applied["project"])
    assert compare(wkt.loads((folder / "panel-01.wkt").read_text()), read_svg(destination, 200, 300, 0.15), 0.15)[
        "passed"
    ]
    undone = corrections.history(root, -1)
    assert undone["project"]["source"]["sha256"] == source
    assert undone["panels"][0]["metrics"]["metal_components"] == 3
    redone = corrections.history(root, 1)
    assert redone["panels"][0]["metrics"]["metal_components"] == 1


def test_no_partial_group_is_saved_when_any_island_cannot_receive_the_width(tmp_path, monkeypatch):
    before = create(tmp_path, narrow=True)
    prepare = corrections._bridge_parameters
    completed = []

    def tracked(*args):
        result = prepare(*args)
        completed.append(result)
        return result

    monkeypatch.setattr(corrections, "_bridge_parameters", tracked)
    with pytest.raises(InputError, match="trop étroite"):
        corrections.suggest_bridge(before["path"], 1, all_islands=True)
    assert len(completed) == 2
    root = Path(before["path"])
    assert not (root / "proposals").exists()
    assert projects.snapshot(root)["project"]["active_revision"] == before["project"]["active_revision"]
    assert len(projects.snapshot(root)["project"]["revisions"]) == 1


@pytest.mark.parametrize(
    "parameters", [dict(width_mm=0), dict(width_mm=True), dict(center=[65, 65]), dict(expected_revision="obsolete")]
)
def test_invalid_group_request_creates_no_proposal(tmp_path, parameters):
    before = create(tmp_path)
    with pytest.raises(InputError):
        corrections.suggest_bridge(before["path"], 1, all_islands=True, **parameters)
    assert not (Path(before["path"]) / "proposals").exists()


def test_group_refuses_too_many_islands_before_starting(tmp_path):
    settings = Settings(panel_width_mm=300, panel_height_mm=300, ligament_alert_mm=2)
    frame = box(0, 0, 300, 300).difference(box(10, 10, 290, 290))
    islands = [box(20 + (i % 9) * 25, 20 + (i // 9) * 25, 30 + (i % 9) * 25, 30 + (i // 9) * 25) for i in range(65)]
    from oxypanel.svg import write_svg

    svg = tmp_path / "many.svg"
    write_svg(svg, unary_union([frame, *islands]), 300, 300)
    projects.new_project(tmp_path / "project", svg, settings.__dict__)
    projects.analyze_project(tmp_path / "project")
    with pytest.raises(InputError, match="Plus de 64"):
        corrections.suggest_bridge(tmp_path / "project", 1, all_islands=True)
    assert not (tmp_path / "project" / "proposals").exists()


@pytest.mark.parametrize(
    "bridges",
    [
        None,
        [],
        [{}],
        [{"start": [60, 60], "end": [90, 60], "width_mm": 8, "extra": 1}],
        [{"start": [1, 1], "end": [5, 5], "width_mm": 2}] * 65,
    ],
)
def test_group_parameters_are_bounded_and_explicit(bridges):
    with pytest.raises(InputError):
        corrections.transform_panel(
            box(0, 0, 100, 200), Settings(panel_width_mm=100, panel_height_mm=200), "bridge_group", {"bridges": bridges}
        )


def test_group_requires_each_step_to_connect_distinct_pieces():
    with pytest.raises(InputError, match="pièces distinctes"):
        corrections.transform_panel(
            box(0, 0, 100, 200).difference(box(40, 50, 60, 150)),
            Settings(panel_width_mm=100, panel_height_mm=200),
            "bridge_group",
            {"bridges": [{"start": [35, 100], "end": [65, 100], "width_mm": 8}]},
        )


@pytest.mark.parametrize("destination", ["existing.svg", "wrong.dxf", "library/inside.svg"])
def test_svg_export_preserves_existing_files_and_project(tmp_path, destination):
    before = create(tmp_path)
    applied = corrections.apply(before["path"], corrections.suggest_bridge(before["path"], 1, all_islands=True)["id"])
    target = tmp_path / destination
    if destination == "existing.svg":
        target.write_text("Keep my SVG")
    if destination == "library/inside.svg":
        target = Path(before["path"]) / "inside.svg"
    with pytest.raises(InputError):
        dispatch(
            dict(
                operation="export_panel_svg",
                path=before["path"],
                panel=1,
                destination=str(target),
                expected_revision=applied["project"]["active_revision"],
            )
        )
    if destination == "existing.svg":
        assert target.read_text() == "Keep my SVG"
    else:
        assert not target.exists()


def test_rejected_or_obsolete_svg_is_not_exported(tmp_path):
    before = create(tmp_path)
    for expected in [before["project"]["active_revision"], "obsolete"]:
        with pytest.raises(InputError):
            dispatch(
                dict(
                    operation="export_panel_svg",
                    path=before["path"],
                    panel=1,
                    destination=str(tmp_path / "not.svg"),
                    expected_revision=expected,
                )
            )
    assert not (tmp_path / "not.svg").exists()


def test_specks_leave_with_the_group_that_no_bridge_could_anchor(tmp_path):
    """Projects imported before 24 December keep the trace debris: the group must still get them out."""
    before = create(tmp_path)
    root = Path(before["path"])
    source = tmp_path / "miettes.svg"
    write_svg(
        source,
        unary_union(
            [
                read_svg(root / before["project"]["source"]["path"], 200, 300, 0.15),
                *[box(x, 100, x + 1, 101) for x in (30, 34, 38)],
            ]
        ),
        200,
        300,
    )
    speckled = tmp_path / "ancien"
    projects.new_project(speckled, source, {"panel_width_mm": 200, "panel_height_mm": 300})
    projects.analyze_project(speckled)
    with pytest.raises(InputError, match="miette"):
        corrections.suggest_bridge(speckled, 1, center=[30.5, 100.5])
    proposal = corrections.suggest_bridge(speckled, 1, all_islands=True)
    assert proposal["parameters"]["specks"] == {"area_mm2": 1.5, "count": 3}
    assert proposal["removed_metal_mm2"] == pytest.approx(3)
    applied = corrections.apply(speckled, proposal["id"])
    assert applied["panels"][0]["metrics"]["metal_components"] == 1
    undone = corrections.history(speckled, -1)
    assert undone["panels"][0]["metrics"]["metal_components"] == 6


def test_a_group_of_specks_alone_needs_no_bridge(tmp_path):
    plate = box(0, 0, 100, 100).difference(box(20, 20, 80, 80)).union(box(50, 50, 51, 51))
    settings = Settings(panel_width_mm=100, panel_height_mm=100)
    change = {"bridges": [], "specks": {"area_mm2": 1.5, "count": 1}}
    assert corrections.transform_panel(plate, settings, "bridge_group", change).area == pytest.approx(6400)
    for wrong in ({"area_mm2": 1.5, "count": 2}, {"area_mm2": 90, "count": 1}, {"count": 1}):
        with pytest.raises(InputError):
            corrections.transform_panel(plate, settings, "bridge_group", {**change, "specks": wrong})
