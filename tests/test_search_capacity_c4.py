"""Roadmap C4: memory budget and simultaneous runs of the reinforcement search."""

import threading
import time

import pytest

from oxypanel import reinforcement_search as rs
from oxypanel import search_capacity as sc
from oxypanel.mechanical_case import file_digest, read_json
from oxypanel.model import InputError
from test_reinforcement_search import SETTINGS, _analyze, _fake_factory, _project, _tongue


def _choices(report):
    """The report without what legitimately depends on the machine."""
    return {k: v for k, v in report.items() if k not in ("elapsed_seconds", "timings", "capacity")}


def _search(solve, parallel, **options):
    return rs.search(
        _tongue(),
        SETTINGS,
        solve,
        max_rounds=3,
        verify_meshes_mm=(8.0,),
        parallel=parallel,
        **{"analyze": _analyze, **options},
    )


def _delayed(solve):
    """The later a candidate stands in the queue, the sooner it returns."""

    def run(geometry, mesh_mm, label):
        number = int(label.rsplit("-", 1)[-1]) if label[-1].isdigit() else 0
        time.sleep(max(0.0, 0.06 - 0.01 * number))
        return solve(geometry, mesh_mm, label)

    return run


def test_one_two_or_three_runs_at_once_keep_the_same_steps_and_ranking():
    found = [_search(_delayed(_fake_factory()(None, None, None)), n) for n in (1, 2, 3)]
    assert found[0]["report"]["rounds"][0]["accepted"]
    for other in found[1:]:
        assert other["steps"] == found[0]["steps"]
        assert other["geometry"].equals_exact(found[0]["geometry"], 0)
        assert _choices(other["report"]) == _choices(found[0]["report"])


def test_equal_deflections_keep_the_first_candidate_whatever_returns_first():
    peaks = {"reference": 0.4}

    def solve(geometry, mesh_mm, label):
        result = _fake_factory()(None, None, None)(geometry, mesh_mm, label)
        return {**result, "max_displacement_mm": peaks.get(label, 0.3)}

    accepted = {_search(_delayed(solve), n)["report"]["rounds"][0]["accepted"] for n in (1, 2, 3)}
    assert len(accepted) == 1


def _open_area(geometry):
    """An open area which 300 mm² of extra metal brings under its threshold."""
    percent, threshold = (100 * (1 - area / 60000) for area in (geometry.area, _tongue().area + 300))
    evidence = {"open_area_percent": percent, "threshold_percent": threshold}
    finding = {"code": "OPEN_AREA", "severity": "warning", "position_mm": [100, 150], "evidence": evidence}
    return {"findings": [finding] if percent > threshold else []}


def test_repairs_check_as_many_candidates_with_a_single_run_at_a_time():
    """The number checked followed ``parallel``: one machine kept another repair than the next."""
    solve = _fake_factory()(None, None, None)
    reports = [_search(solve, n, analyze=_open_area, target_mm=1.0)["report"] for n in (1, 3)]
    assert _choices(reports[0]) == _choices(reports[1])
    first = reports[0]["repair"]["rounds"][0]["candidates"]
    assert sum(item["status"] == "screened" for item in first) == rs.REPAIR_CHECKS


@pytest.mark.parametrize("resource", ["memory", "time"])
def test_a_run_stopped_by_the_machine_is_repeated_alone_before_judging_it(resource):
    """Killed among others, the best candidate used to be marked failed and another one kept."""
    plain = _fake_factory()(None, None, None)
    active, lock = [0], threading.Lock()

    def crowded(geometry, mesh_mm, label):
        with lock:
            active[0] += 1
        try:
            time.sleep(0.03)
            with lock:
                shared = active[0] > 1
            if shared:
                raise sc.RunResourceError(f"Calcul {label} : arrêté", resource)
            return plain(geometry, mesh_mm, label)
        finally:
            with lock:
                active[0] -= 1

    alone, together = _search(plain, 1)["report"], _search(crowded, 3)["report"]
    assert _choices(together) == _choices(alone)
    assert together["capacity"]["repeated_alone"][0]["resource"] == resource
    assert not alone["capacity"]["repeated_alone"]


def test_a_candidate_which_lacks_memory_even_alone_is_reported_failed():
    plain = _fake_factory()(None, None, None)

    def solve(geometry, mesh_mm, label):
        if label == "tour-1-candidat-1":
            raise sc.RunResourceError("Calcul tour-1-candidat-1 : tué", "memory")
        return plain(geometry, mesh_mm, label)

    first = _search(solve, 3)["report"]["rounds"][0]["candidates"][0]
    assert first["status"] == "failed" and "tué" in first["reason"]


def test_timings_separate_waiting_from_the_sum_of_simultaneous_runs():
    plain = _fake_factory()(None, None, None)

    def solve(geometry, mesh_mm, label):
        time.sleep(0.02)
        return {**plain(geometry, mesh_mm, label), "timings": {"meshing": 1.0, "solving": 2.0}}

    timings = _search(solve, 3)["report"]["timings"]
    assert {"generation", "reference", "screening", "verification"} <= set(timings["wall_seconds"])
    assert timings["run_seconds"] == {"meshing": float(timings["runs"]), "solving": 2.0 * timings["runs"]}


# ------------------------------------------------------------------ capacity


def _capacity(free, *, need=3000, cpus=12):
    return sc.Capacity(lambda _mesh: need, 2.0, available=lambda: free, cpus=cpus)


@pytest.mark.parametrize(
    "free, cpus, slots, reason",
    [
        (3 * 3000 + sc.RESERVE_MB, 12, 3, None),
        (3 * 3000 + sc.RESERVE_MB - 1, 12, 2, "memory"),
        (3000 + sc.RESERVE_MB, 12, 1, "memory"),
        (100_000, 4, 2, "processors"),
        (100_000, 1, 1, "processors"),
        (None, 12, 1, "unknown_memory"),
    ],
)
def test_free_memory_and_processors_bound_the_simultaneous_runs(free, cpus, slots, reason):
    capacity = _capacity(free, cpus=cpus)
    assert capacity(6.0, 3) == slots
    assert capacity.batches[-1]["reduced_by"] == reason


def test_no_run_starts_when_one_alone_does_not_fit():
    with pytest.raises(InputError, match="Mémoire libre insuffisante.*L’original est conservé") as refusal:
        _capacity(3000 + sc.RESERVE_MB - 1)(6.0, 1)
    assert refusal.value.code == "search_memory"


def test_a_run_is_planned_with_its_child_processes_and_never_above_its_container():
    assert sc.run_memory_mb(None, 3072, 60) == 3072 + sc.CHILD_MB
    assert sc.run_memory_mb(10_000, 3072, 60) == 10 * 60 * sc.TRIANGLE_MARGIN + sc.CHILD_MB
    assert sc.run_memory_mb(500_000, 3072, 60) == 3072 + sc.CHILD_MB


def test_free_memory_is_read_from_the_host_and_capped_by_the_engine(tmp_path, monkeypatch):
    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemTotal: 8388608 kB\nMemAvailable: 4194304 kB\n")
    assert sc._host_available_mb(meminfo) == 4096
    assert sc._host_available_mb(tmp_path / "absent") is None
    monkeypatch.setattr(sc, "_host_available_mb", lambda: 9000.0)
    monkeypatch.setattr(sc, "_engine_total_mb", lambda: 4000.0)
    assert sc.available_memory_mb() == 4000.0
    monkeypatch.setattr(sc, "_host_available_mb", lambda: None)
    monkeypatch.setattr(sc, "_engine_total_mb", lambda: None)
    assert sc.available_memory_mb() is None


def test_a_reduction_is_announced_once_per_mesh_and_recorded():
    messages = []
    report = _search(_fake_factory()(None, None, None), 3, capacity=_capacity(8000), progress=messages.append)["report"]
    limited = [m for m in messages if m.startswith("Calculs simultanés limités à 2 au lieu de 3")]
    # Screening, then the verification mesh: two meshes, each announced once however many batches it has.
    assert limited == ["Calculs simultanés limités à 2 au lieu de 3 (mémoire libre)"] * 2
    assert report["capacity"]["reduced"] and report["capacity"]["requested"] == 3


@pytest.mark.parametrize(
    "record, resource",
    [
        ({"execution_status": "failed", "solver_execution": {"container_return_code": 137}}, "memory"),
        ({"execution_status": "failed", "solver_execution": {"resource_failure": "x"}}, "memory"),
        ({"execution_status": "timed_out"}, "time"),
        ({"execution_status": "failed", "solver_execution": {"container_return_code": 201}}, None),
    ],
)
def test_only_the_machine_makes_a_failure_worth_repeating(record, resource):
    assert rs._missing_resource(record) == resource


# ------------------------------------------------------------------ project


def _state(root):
    return file_digest(root / "project.json"), sorted(p.name for p in root.glob("proposals/*"))


def _run_project(root, solve_factory, **options):
    return rs.search_project(
        root, 1, max_rounds=1, verify_mesh_mm=8.0, screen_mesh_mm=8.0, solver_factory=solve_factory, **options
    )


def test_an_interrupted_search_keeps_the_original_and_writes_no_proposal(tmp_path):
    root = _project(tmp_path)
    before = _state(root)

    def factory(case, work, solver):
        plain = _fake_factory()(case, work, solver)

        def solve(geometry, mesh_mm, label):
            if label.startswith("verification"):
                raise KeyboardInterrupt
            return plain(geometry, mesh_mm, label)

        return solve

    with pytest.raises(KeyboardInterrupt):
        _run_project(root, factory)
    assert _state(root) == before
    # No lock left: the same search then succeeds.
    assert _run_project(root, _fake_factory())["operation"] == "reinforcement_set"


def test_a_search_without_memory_leaves_no_folder_behind(tmp_path, monkeypatch):
    root = _project(tmp_path)
    before = _state(root)
    monkeypatch.setattr(rs, "mesh_counter", lambda *args: lambda size: 1000)
    monkeypatch.setattr(sc.Capacity, "__init__", _refusing_init)
    with pytest.raises(InputError, match="Mémoire libre insuffisante"):
        rs.search_project(root, 1, max_rounds=1)
    assert _state(root) == before
    assert not list(root.glob("calculations/reinforcement-search-*"))


def _refusing_init(self, run_mb, cpus_per_run):
    self._run_mb, self._available, self._cpu_slots, self.batches = run_mb, lambda: 1200.0, 4, []


def test_the_time_to_write_is_recorded_beside_the_proposal(tmp_path):
    root = _project(tmp_path)
    search = _run_project(root, _fake_factory())["reinforcement_search"]
    timings = read_json(root / search["work_directory"] / "timings.json")
    assert timings["writing_seconds"] > 0 and timings["total_seconds"] >= timings["writing_seconds"]
    assert timings["wall_seconds"] == search["timings"]["wall_seconds"]
