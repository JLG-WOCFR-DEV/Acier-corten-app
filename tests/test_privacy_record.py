"""The privacy measurement is recorded with its revision and read by the decision sheet until the drawing changes."""

import json

import pytest

from oxypanel import corrections, projects
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError

MEASURE = dict(observer_distance_mm=3000, observer_eye_mm=1650, target_distance_mm=2000, target_bottom_mm=450,
               target_top_mm=1200, grid_x=20, grid_z=12)


def _project(tmp_path):
    svg = tmp_path / "ecran.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="400mm" height="1200mm" viewBox="0 0 400 1200">'
        '<path fill-rule="evenodd" d="M0 0H400V1200H0Z M50 50H350V500H50Z M50 700H350V1150H50Z"/></svg>',
        encoding="utf8",
    )
    root = tmp_path / "projet"
    projects.new_project(root, svg, {"panel_width_mm": 400.0, "panel_height_mm": 1200.0})
    projects.analyze_project(root)
    return root


def _usage(snapshot):
    return next(q for q in snapshot["decision_sheet"]["questions"] if q["id"] == "usage_fit")


def test_a_measurement_is_recorded_and_read_by_the_decision_sheet(tmp_path):
    root = _project(tmp_path)
    assert "privacy_measurement" not in projects.snapshot(root)
    measured = dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})
    snapshot = measured["project_snapshot"]
    assert measured["recorded_revision"] == snapshot["project"]["active_revision"]
    recorded = snapshot["privacy_measurement"]
    assert recorded["current"] is True and recorded["stale_reason"] is None
    assert recorded["visible_fraction"] == measured["visible_fraction"]
    usage = _usage(snapshot)
    assert usage["status"] == "ready"
    assert any("Simulation géométrique vis-à-vis" in line for line in usage["evidence"])
    assert any("Observateur à 3.0 m" in line for line in usage["evidence"])
    # Reopening the project reads the same record.
    assert projects.snapshot(root)["privacy_measurement"] == recorded


def test_a_new_revision_makes_the_measurement_stale(tmp_path):
    root = _project(tmp_path)
    dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})
    proposal = corrections.propose(root, 1, "bridge", {"start": [200, 50], "end": [200, 500], "width_mm": 20})
    corrections.apply(root, proposal["id"])
    snapshot = projects.snapshot(root)
    recorded = snapshot["privacy_measurement"]
    assert recorded["current"] is False and "nouvelle révision" in recorded["stale_reason"]
    usage = _usage(snapshot)
    assert usage["status"] == "review" and "nouvelle révision" in usage["missing_proof"]
    assert not any("Simulation géométrique vis-à-vis" in line for line in usage["evidence"])
    # Measuring again binds it to the new revision.
    dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})
    assert projects.snapshot(root)["privacy_measurement"]["current"] is True


def test_an_unanalysed_configuration_is_not_measured(tmp_path):
    root = _project(tmp_path)
    _, project = projects.load(root)
    settings = {**project["settings"], "thickness_mm": project["settings"]["thickness_mm"] + 1}
    projects.configure(root, settings, project["mechanical"], project["raster"])
    with pytest.raises(InputError, match="Analysez la version actuelle"):
        dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})


def test_a_tampered_record_is_refused(tmp_path):
    root = _project(tmp_path)
    dispatch({"operation": "measure_privacy", "path": str(root), **MEASURE})
    path = root / "project.json"
    data = json.loads(path.read_text())
    data["privacy"]["extra"] = 1
    path.write_text(json.dumps(data))
    with pytest.raises(InputError):
        projects.snapshot(root)
