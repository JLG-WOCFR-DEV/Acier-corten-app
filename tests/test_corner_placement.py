"""What the wind stress owes to the corners of a straightened photograph."""

import shutil

import numpy as np
import pytest
from shapely.geometry import box
from test_straighten import CORNERS, PLATE, apply, created, face_on

from oxypanel import corner_placement, import_candidates, projects
from oxypanel.flatness import flatness
from oxypanel.geometry import analysis_rules, analyze
from oxypanel.model import Settings

BARE = box(0, 0, 900, 1800)


def measured(low, high, *, evaluated=16, unsupported=0):
    return {
        "step_percent": 0.1,
        "evaluated": evaluated,
        "unsupported": unsupported,
        "stress_MPa": None if low is None else [low, high],
    }


def test_every_coordinate_moves_by_one_step_both_ways():
    moves = np.array(corner_placement.shifts()).reshape(16, 8) / corner_placement.STEP
    assert np.allclose(np.abs(moves), 1)
    assert {tuple(row) for row in moves} == {tuple(-row) for row in moves}
    for i in range(8):
        for j in range(i):
            assert len({tuple(row) for row in moves[:, [i, j]]}) == 4
    # A corner on the edge of the photograph stays on it.
    assert np.array(corner_placement.moved([[0, 0], [1, 0], [1, 1], [0, 1]])).min() == 0
    assert np.array(corner_placement.moved([[0, 0], [1, 0], [1, 1], [0, 1]])).max() == 1


@pytest.mark.parametrize(
    ("around", "stress", "limit", "extent", "decides"),
    [
        (measured(250, 300), 280, 355, [250, 300], False),
        (measured(250, 300), 320, 355, [250, 320], False),
        (measured(300, 360), 320, 355, [300, 360], True),
        (measured(340, 400), 380, 355, [340, 400], True),
        (measured(360, 400), 380, 355, [360, 400], False),
        (measured(300, 320, unsupported=2), 310, 355, [300, None], True),
        (measured(300, 320), None, 355, [300, None], True),
        (measured(400, 420, unsupported=2), 410, 355, [400, None], False),
        (measured(None, None, unsupported=16), None, 355, None, False),
        (measured(300, 360), 320, None, [300, 360], False),
        (measured(300, 320, unsupported=1), 310, None, [300, None], True),
        (measured(300, 360, evaluated=7), 320, 355, None, False),
    ],
)
def test_the_corners_decide_only_when_the_spread_crosses_the_limit(around, stress, limit, extent, decides):
    result = corner_placement.spread(around, stress, limit)
    assert result["stress_MPa"] == extent and result["decides"] is decides


def stiffness(analysis):
    return next(line for line in analysis["verdict"]["criteria"] if line["criterion"] == "stiffness")


def test_an_undecided_panel_asks_for_validation_and_states_the_range():
    settings = Settings()
    rules = analysis_rules(settings)
    stress = flatness(BARE, settings)[0]["supports"]["vertical_edges"]["max_stress_MPa"]
    plain = stiffness(analyze(BARE, settings, rules))
    assert plain["status"] == "ok" and "coins" not in plain["detail"]
    steady = stiffness(analyze(BARE, settings, {**rules, "corner_placement": measured(stress, stress * 1.1)}))
    assert steady["status"] == "ok" and " si les coins de la photo bougent de 0,1 %. Flèche " in steady["detail"]
    analysis = analyze(BARE, settings, {**rules, "corner_placement": measured(stress, 360)})
    line = stiffness(analysis)
    assert line["status"] == "review" and line["codes"] == ["CORNER_PLACEMENT"]
    assert "à 101 %" in line["detail"]
    assert "à 101 % de la limite élastique" in analysis["findings"][line["finding_indices"][0]]["message"]
    missing = stiffness(analyze(BARE, settings, {**rules, "corner_placement": measured(None, None, evaluated=0)}))
    assert missing["status"] == "ok" and "non mesuré" in missing["detail"]


def test_a_panel_over_the_limit_stays_blocked():
    settings = Settings()
    site = {
        "schema_version": 1, "wind_pressure_kN_m2": 5.0, "cp_net": 4.0, "load_factor": 3.0, "supports": "two_posts",
        "brackets_per_edge": None, "deflection_ratio": 100.0, "source": "Essai",
    }
    rules = {**analysis_rules(settings, site=site), "corner_placement": measured(200, 400)}
    line = stiffness(analyze(BARE, settings, rules))
    assert line["status"] == "blocked" and line["codes"] == ["WIND_YIELD", "CORNER_PLACEMENT"]


def test_a_straightened_photograph_is_measured_and_its_candidate_too(tmp_path):
    snapshot = created(tmp_path)
    root = tmp_path / "project"
    straightened = apply(snapshot, dimensions={**PLATE, "panels": 2, "panel_width_mm": 290, "gap_mm": 20})
    analysed = projects.analyze_project(root)
    assert len(analysed["panels"]) == 2
    for panel in analysed["panels"]:
        flat = panel["metrics"]["flatness"]
        placed, stress = flat["corner_placement"], flat["supports"]["vertical_edges"]["max_stress_MPa"]
        assert placed["evaluated"] == 16 and placed["unsupported"] == 0 and not placed["decides"]
        low, high = placed["stress_MPa"]
        # Large, clean photograph: the stress is known within a few percent, and not exactly.
        assert low <= stress <= high and 0 < high - low < 0.15 * stress
    project = projects.load(root)[1]
    candidate = import_candidates.prepare(
        root, project["updated_utc"], project["source"]["sha256"], project["active_revision"],
        project["settings"], project["mechanical"], {**project["raster"], "dust_area_mm2": 50},
    )
    assert candidate["after_panels"][1]["metrics"]["flatness"]["corner_placement"]["evaluated"] == 16
    applied = import_candidates.apply(
        root, candidate["id"], candidate["sha256"], project["updated_utc"], project["source"]["sha256"],
        project["active_revision"],
    )
    assert "corner_placement" in applied["panels"][0]["metrics"]["flatness"]
    assert straightened["project"]["source"]["straightening"]["corners"] == CORNERS


def test_a_failed_measure_never_blocks_the_analysis(tmp_path, monkeypatch):
    apply(created(tmp_path))
    real = corner_placement._run

    def broken(requests):
        # The tracer needs its interpreter: only the measure loses its child processes.
        with monkeypatch.context() as patch:
            patch.setattr(corner_placement.sys, "executable", shutil.which("false"))
            return real(requests)

    monkeypatch.setattr(corner_placement, "_run", broken)
    panel = projects.analyze_project(tmp_path / "project")["panels"][0]
    assert panel["metrics"]["flatness"]["corner_placement"]["evaluated"] == 0
    assert "non mesuré" in stiffness(panel)["detail"]


def test_an_ordinary_image_and_a_preview_are_not_measured(tmp_path, monkeypatch):
    from oxypanel import import_preview

    snapshot = created(tmp_path, face_on())

    def refuse(*args, **kwargs):
        raise AssertionError("measured")

    monkeypatch.setattr(corner_placement, "measure", refuse)
    panel = projects.analyze_project(tmp_path / "project")["panels"][0]
    assert "corner_placement" not in panel["metrics"]["flatness"]
    project = apply(projects.snapshot(snapshot["path"]))["project"]
    result = import_preview.preview(
        tmp_path / "project", project["updated_utc"], project["source"]["sha256"], project["active_revision"],
        project["settings"], project["raster"], 1,
    )
    assert result["persisted"] is False
