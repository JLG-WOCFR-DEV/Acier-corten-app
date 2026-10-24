"""Deck generation and image selection stay offline; no Docker process is started.

Numerical constants in these synthetic benchmark inputs are provisional.
"""

import json
import subprocess

import pytest

from oxypanel import solver_runner, solvers


@pytest.fixture
def mesh(tmp_path):
    path = tmp_path / "mesh.json"
    path.write_text(json.dumps({
        "nodes": {"1": [0, 0, 0], "2": [100, 0, 0], "3": [0, 200, 0], "4": [100, 200, 0]},
        "triangles": [[1, 2, 3], [2, 4, 3]], "fixed_bottom_nodes": [1, 2],
        "quality": {"passed_basic_checks": True, "mesh_area_mm2": 20000},
    }))
    return path


def test_decks_share_midside_nodes_and_keep_experimental_metadata(mesh, tmp_path):
    out = tmp_path / "decks"
    metadata = solvers.write_decks(mesh, out, thickness=3, pressure=1e-7)
    assert metadata["status"] == "benchmark_inputs_only" and metadata["units"] == "mm,N,MPa"
    assert metadata["expected_force_magnitude_N"] == pytest.approx(0.002)
    assert json.loads((out / "benchmark.json").read_text()) == metadata
    deck = (out / "panel.inp").read_text()
    nodes = deck.split("*NODE,NSET=ALLN\n")[1].split("*ELEMENT")[0].strip().splitlines()
    assert len(nodes) == 9  # four corners + five unique edges, including the shared diagonal
    assert "*ELEMENT,TYPE=S6,ELSET=PLATE" in deck and "*DLOAD\nPLATE,P,1e-07" in deck
    assert "GROUP_NO='FIXED'" in (out / "panel.comm").read_text()
    assert "F mmed panel.mail D 20" in (out / "panel.export").read_text()


@pytest.mark.parametrize("field,value", [("thickness", 0), ("thickness", -1), ("thickness", float("nan")),
                                         ("pressure", 0), ("pressure", -1), ("pressure", float("inf"))])
def test_nonpositive_or_nonfinite_parameters_refuse_before_output(mesh, tmp_path, field, value):
    out = tmp_path / "decks"
    with pytest.raises(ValueError, match="positives"):
        solvers.write_decks(mesh, out, **{field: value})
    assert not out.exists()


@pytest.mark.parametrize("defect", ["quality", "supports"])
def test_unaccepted_mesh_or_missing_supports_refuse_decks(mesh, tmp_path, defect):
    value = json.loads(mesh.read_text())
    if defect == "quality":
        value["quality"]["passed_basic_checks"] = False
    else:
        value["fixed_bottom_nodes"] = []
    mesh.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        solvers.write_decks(mesh, tmp_path / "decks")
    assert not (tmp_path / "decks").exists()


@pytest.mark.parametrize("solver", ["aster", "calculix"])
def test_solver_selects_only_its_declared_image_without_launching_docker(tmp_path, monkeypatch, solver):
    calls = []

    def offline(args, **kwargs):
        calls.append(args)
        assert args == ["docker", "image", "inspect", solver_runner.IMAGES[solver], "--format", "{{.Id}}"]
        raise FileNotFoundError("offline fixture: Docker is unavailable")

    monkeypatch.setattr(subprocess, "run", offline)
    result = solver_runner.execute(tmp_path, solver)
    assert len(calls) == 1
    assert result["image"] == solver_runner.IMAGES[solver]
    assert result["execution_status"] == "failed" and result["qualification_status"] == "not_evaluated"
    assert not result["completed_without_solver_error"]


def test_unknown_solver_is_refused_before_any_process_or_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_k: pytest.fail("Unexpected subprocess"))
    with pytest.raises(ValueError, match="inconnu"):
        solver_runner.execute(tmp_path, "unrecognized")
    assert list(tmp_path.iterdir()) == []
