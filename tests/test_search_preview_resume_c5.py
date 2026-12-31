"""Roadmap C5: progressive preview, abandonment and resumption of the reinforcement search."""

import os
import subprocess
import sys
import threading
import time
from dataclasses import replace

import numpy as np
import pytest

from oxypanel import corrections, projects, reinforcement_search as rs
from oxypanel import search_capacity as sc
from oxypanel import search_resume as sr
from oxypanel.mechanical_case import file_digest, write_json
from oxypanel.model import InputError
from test_reinforcement_search import _fake_factory, _project
from test_search_capacity_c4 import _open_area, _run_project, _search, _state


def _files(root):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


# ------------------------------------------------------------------ preview


def test_each_better_candidate_is_shown_before_any_verification(tmp_path):
    root, events = _project(tmp_path), []
    proposal = _run_project(root, _fake_factory(), emit=events.append)
    shown = [i for i, e in enumerate(events) if e.get("search_preview")]
    verifying = next(i for i, e in enumerate(events) if e["message"].startswith("Vérification sur maille"))
    assert shown and shown[0] < verifying
    preview = events[shown[0]]["search_preview"]
    assert preview["purpose"] == "screening_not_verified" and preview["panel"] == 1
    assert preview["max_displacement_mm"] < preview["start_mm"]
    assert preview["preview_svg"].startswith("<") and preview["added_svg"]
    assert "findings" in preview["after"]
    assert proposal["reinforcement_search"]["reused_runs"] == 0


def test_a_screened_preview_has_nothing_to_apply(tmp_path):
    root, seen = _project(tmp_path), []

    def emit(event):
        if event.get("search_preview"):
            # At this moment no proposal exists on disk, and the preview names none.
            seen.append((list(root.glob("proposals/*")), "id" in event["search_preview"], _state(root)[0]))

    before = _state(root)[0]
    _run_project(root, _fake_factory(), emit=emit)
    assert seen and all(entry == ([], False, before) for entry in seen)
    with pytest.raises(InputError):
        corrections.apply(root, "screening_not_verified")


def test_repairs_undone_at_the_end_bring_the_preview_back():
    """Trimmed repairs would otherwise stay on screen although the drawing goes back."""
    shown = []

    def analyze(geometry):
        # The excess shrinks with added metal and is never lifted: every repair is undone.
        found = _open_area(geometry)
        if not found["findings"]:
            evidence = {"open_area_percent": 60 - geometry.area / 1e5, "threshold_percent": 40.0}
            finding = {"code": "OPEN_AREA", "severity": "warning", "position_mm": [100, 150], "evidence": evidence}
            return {"findings": [finding]}
        return found

    solve = _fake_factory()(None, None, None)
    report = _search(solve, 2, analyze=analyze, show=shown.append, max_repair_rounds=2)["report"]
    assert report["repair"]["trimmed_rounds"], "the fixture must undo at least one repair"
    assert shown[-1]["max_displacement_mm"] == report["final_screen_mm"]


# ------------------------------------------------------------------ abandonment


def _interrupting(at):
    def factory(case, work, solver):
        plain = _fake_factory()(case, work, solver)

        def solve(geometry, mesh_mm, label):
            if label.startswith(at):
                raise KeyboardInterrupt
            return plain(geometry, mesh_mm, label)

        return solve

    return factory


@pytest.mark.parametrize("moment", ["reference", "tour-1", "verification"])
def test_an_abandoned_search_leaves_the_project_as_it_was(tmp_path, moment):
    root = _project(tmp_path)
    before = _files(root), _state(root)
    with pytest.raises(KeyboardInterrupt):
        _run_project(root, _interrupting(moment))
    assert (_files(root), _state(root)) == before
    snapshot = projects.snapshot(root)
    assert snapshot["project"]["active_revision"]
    assert _run_project(root, _fake_factory())["operation"] == "reinforcement_set"


def test_a_proposal_interrupted_while_it_is_written_leaves_no_phantom(tmp_path, monkeypatch):
    root = _project(tmp_path)
    before = _files(root), _state(root)
    real = corrections.write_json

    def stop(path, data):
        if path.name == "proposal.json":
            raise KeyboardInterrupt
        return real(path, data)

    monkeypatch.setattr(corrections, "write_json", stop)
    with pytest.raises(KeyboardInterrupt):
        _run_project(root, _fake_factory())
    assert not list(root.glob("proposals/*"))
    assert (_files(root), _state(root)) == before


def test_a_proposal_complete_but_never_returned_is_removed(tmp_path, monkeypatch):
    root = _project(tmp_path)
    real = rs.write_json

    def stop(path, data):
        if path.name == "timings.json":
            raise KeyboardInterrupt
        return real(path, data)

    monkeypatch.setattr(rs, "write_json", stop)
    with pytest.raises(KeyboardInterrupt):
        _run_project(root, _fake_factory())
    assert not list(root.glob("proposals/*")) and not list(root.glob("calculations/*"))


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals")
def test_abandoning_stops_the_running_processes_and_only_theirs(monkeypatch):
    """The wait used to last until the running calculations ended."""
    command = [sys.executable, "-c", "import time; time.sleep(30)"]
    other = subprocess.Popen(command)
    running, ended = threading.Barrier(3), []

    def solve(geometry, mesh_mm, label):
        process = subprocess.Popen([*command, "-m", "oxypanel.mesh_worker", "source.wkt"])
        try:
            running.wait(10)
        finally:  # the interruption can come before this thread has left the barrier
            ended.append(process.wait())
        raise InputError("arrêté")

    def interrupt():
        running.wait(10)
        os.kill(os.getpid(), 2)

    threading.Thread(target=interrupt).start()
    started = time.monotonic()
    try:
        with pytest.raises(KeyboardInterrupt):
            sc.Runner(solve, 2).batch([(None, "a"), (None, "b"), (None, "jamais")], 6.0, "screening")
        assert time.monotonic() - started < 10
        assert ended == [-9, -9], "the queued run never started"
        assert other.poll() is None
    finally:
        other.kill()
        other.wait()


def test_abandoning_also_stops_a_run_being_prepared(monkeypatch):
    """Found in the real application: ten seconds to stop while the fine mesh decks were written."""
    monkeypatch.setattr(sc, "_child_commands", dict)
    running, stopped = threading.Barrier(3), []

    def solve(geometry, mesh_mm, label):
        try:
            running.wait(10)  # inside: the interruption can come before this thread has left the barrier
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                sum(range(100))
        except KeyboardInterrupt:
            stopped.append(label)
            raise InputError("arrêté") from None

    def interrupt():
        running.wait(10)
        os.kill(os.getpid(), 2)

    threading.Thread(target=interrupt).start()
    started = time.monotonic()
    with pytest.raises(KeyboardInterrupt):
        sc.Runner(solve, 2).batch([(None, "a"), (None, "b"), (None, "jamais")], 3.0, "verification")
    assert time.monotonic() - started < 5
    assert sorted(stopped) == ["a", "b"]


def test_a_run_holding_a_process_is_never_interrupted_in_its_place():
    """Its client would be killed while it creates the container, which would then stay behind."""
    entered, ended = threading.Event(), []

    def solve(_job):
        process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.5)"])
        entered.set()
        ended.append(process.wait())
        return "fini"

    running, results = sc._Preparations(solve), []
    thread = threading.Thread(target=lambda: results.append(running(None)))
    thread.start()
    entered.wait(10)
    time.sleep(0.2)
    running.interrupt()
    thread.join(10)
    assert (ended, results) == ([0], ["fini"])
    running.interrupt()


def test_a_solver_is_stopped_through_its_container_and_its_client_only_as_a_last_resort(monkeypatch):
    """Killing the client while it created the container left the container behind."""
    name = "acier-corten-" + "a1" * 16
    children = {
        11: f"docker run --rm --pull=never --name {name} -i --network none image -lc ccx ",
        12: "/usr/bin/python -m oxypanel.mesh_worker source.wkt out ",
        13: "docker run --rm --pull=never --name autre-projet -i image ",
        14: "docker rm -f " + name + " ",
        15: "git status ",
    }
    killed, asked = [], []
    monkeypatch.setattr(sc, "_child_commands", lambda: children)
    monkeypatch.setattr(sc.os, "kill", lambda pid, _signal: killed.append(pid))
    monkeypatch.setattr(sc.subprocess, "run", lambda args, **_options: asked.append(args))
    sc._stop_runs()
    assert killed == [12] and asked == [["docker", "rm", "-f", name]]
    sc._stop_runs(force=True)
    assert killed == [12, 11, 12]


# ------------------------------------------------------------------ resumption


@pytest.fixture
def stored(tmp_path, monkeypatch):
    """A store with one complete run and the case it belongs to."""
    identity = {"solver": "calculix", "image": "sha256:a", "engine": "e", "versions": {"gmsh": "1"}}
    monkeypatch.setattr(sr, "_identity", lambda solver: identity)
    root = _project(tmp_path)
    case = projects.build_case(root, 1)["case"]
    run = tmp_path / "run.json"
    write_json(run, {"execution_status": "completed"})
    result = {
        "max_displacement_mm": 0.1234567890123,
        "nodes": np.array([[1 / 3, 2 / 7], [0.1, 0.2]]),
        "uz": np.array([-0.1, 1e-17]),
        "summary": {"label": "tour-1-candidat-1"},
    }
    store = sr.ResumeStore(tmp_path / "reprise", "calculix")
    store.save(store.key(case), result, run)
    return store, case, result, identity


def test_a_complete_run_comes_back_bit_for_bit_whatever_its_label(stored):
    store, case, result, _identity = stored
    found, run = store.load(store.key(replace(case, name="autre candidat")))
    assert found["max_displacement_mm"] == result["max_displacement_mm"]
    assert np.array_equal(found["nodes"], result["nodes"]) and np.array_equal(found["uz"], result["uz"])
    assert run.is_file() and store.reused == 1


@pytest.mark.parametrize(
    "change",
    [
        lambda c: replace(c, thickness_mm=c.thickness_mm + 1),
        lambda c: replace(c, support="clamped_bottom"),
        lambda c: replace(c, loads=replace(c.loads, pressure_MPa=c.loads.pressure_MPa + 1e-6)),
        lambda c: replace(c, material=replace(c.material, E_MPa=c.material.E_MPa + 1)),
        lambda c: replace(c, mesh=replace(c.mesh, size_mm=c.mesh.size_mm + 0.5)),
        lambda c: replace(c, source_sha256="0" * 64),
    ],
)
def test_another_case_contour_or_mesh_is_never_served(stored, change):
    store, case, _result, _identity = stored
    assert store.load(store.key(change(case))) is None


@pytest.mark.parametrize("field", ["solver", "image", "engine", "versions"])
def test_another_version_is_never_served(stored, monkeypatch, field):
    store, case, _result, identity = stored
    monkeypatch.setattr(sr, "_identity", lambda solver: {**identity, field: "autre"})
    fresh = sr.ResumeStore(store.folder, "calculix")
    assert fresh.load(fresh.key(case)) is None
    # Unknown image or engine files changed since the import: nothing is reused nor stored.
    monkeypatch.setattr(sr, "_identity", lambda solver: None)
    unknown = sr.ResumeStore(store.folder, "calculix")
    assert unknown.key(case) is None and unknown.load(None) is None


@pytest.mark.parametrize("suffix", [".npz", ".run.json", ".json"])
def test_a_damaged_or_partial_entry_is_recalculated(stored, suffix):
    store, case, _result, _identity = stored
    key = store.key(case)
    path = store.folder / (key + suffix)
    path.write_bytes(path.read_bytes()[:-3])
    assert store.load(key) is None
    path.unlink()
    assert store.load(key) is None


def test_the_store_is_bounded_and_removable(stored, monkeypatch):
    store, case, result, _identity = stored
    monkeypatch.setattr(sr, "MAX_RUNS", 3)
    run = next(store.folder.glob("*.run.json"))
    copy = store.folder.parent / "autre.json"
    copy.write_bytes(run.read_bytes())
    for n in range(6):
        store.save(store.key(replace(case, thickness_mm=3.0 + n / 10)), result, copy)
    assert len(list(store.folder.iterdir())) == 9
    store.clear()
    assert not store.folder.exists()


def test_only_screening_runs_are_resumed_and_a_finished_search_keeps_no_store(tmp_path, monkeypatch):
    """The real adapter with a stand-in for the solver itself."""
    root = _project(tmp_path)
    ran = []
    plain = _fake_factory()(None, None, None)
    from shapely import wkt

    from oxypanel import mechanical

    stop_at = ["verification"]

    def run_case(path, solver, out):
        label = path.parent.name
        if stop_at and label.startswith(stop_at[0]):
            raise KeyboardInterrupt
        ran.append(label)
        geometry = wkt.loads((path.parent / "source.wkt").read_text())
        found = plain(geometry, 8.0, label)
        out.mkdir()
        nodes = {str(i): [float(x), 300 - float(y), 0.0] for i, (x, y) in enumerate(found["nodes"])}
        moved = {str(i): [0.0, 0.0, float(u)] for i, u in enumerate(found["uz"])}
        write_json(out / "fields.json", {"nodes_mm": nodes, "displacements_mm": moved})
        record = {
            "execution_status": "completed",
            "numerical_status": "satisfactory",
            "engine_files_match_loaded": True,
            "results": {"balance": {"passed": True}, "max_displacement_mm": found["max_displacement_mm"]},
        }
        write_json(out / "run.json", record)
        return record

    monkeypatch.setattr(mechanical, "run_case", run_case)
    monkeypatch.setattr(sr, "_identity", lambda solver: {"solver": solver})
    monkeypatch.setattr(rs, "mesh_counter", lambda *args: lambda size: 1000)
    monkeypatch.setattr(sc, "available_memory_mb", lambda: 64_000.0)
    options = {"max_rounds": 1, "verify_mesh_mm": 8.0, "screen_mesh_mm": 8.0}
    before = file_digest(root / "project.json")
    with pytest.raises(KeyboardInterrupt):
        rs.search_project(root, 1, **options)
    store = root / "calculations" / sr.FOLDER
    assert store.is_dir() and [p.name for p in (root / "calculations").iterdir()] == [sr.FOLDER]
    assert file_digest(root / "project.json") == before and not list(root.glob("proposals/*"))
    screened = list(ran)
    assert "reference" in screened

    stop_at.clear()
    ran.clear()
    resumed = rs.search_project(root, 1, **options)
    search = resumed["reinforcement_search"]
    assert all(label.startswith("verification") for label in ran) and ran
    assert search["reused_runs"] == len(screened)
    assert not store.exists()

    fresh = rs.search_project(root, 1, **options)
    assert fresh["parameters"] == resumed["parameters"]
    assert fresh["reinforcement_search"]["rounds"] == search["rounds"]
    assert fresh["reinforcement_search"]["reused_runs"] == 0
