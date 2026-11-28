from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from oxypanel import projects, review_journal, worker_commands
from oxypanel.model import InputError


def test_solve_outside_writer_and_refuse_obsolete_publication(tmp_path, monkeypatch):
    root = tmp_path / "project"
    projects.new_project(root, Path(__file__).parents[1] / "examples/01-solid.svg")
    projects.analyze_project(root)
    expected = review_journal.inspect(root)["state_sha256"]

    def change_project():
        with projects.project_writer(root):
            _, project = projects.load(root)
            project["settings"]["thickness_mm"] = 5
            projects.save(root, project)

    def solver(path, solver, out):
        with ThreadPoolExecutor(1) as pool:
            pool.submit(change_project).result()
        return {"execution_status": "failed", "numerical_status": "not_evaluated"}

    monkeypatch.setattr(projects, "run_case", solver)
    payload = dict(operation="calculate", interactive=True, panel=1, path=str(root), solver="calculix", study=False)
    with pytest.raises(InputError, match="changé"):
        worker_commands.run(payload, "concurrent-pilot", expected, lambda _: pytest.fail("double exécution"))
    _, current = projects.load(root)
    assert current["settings"]["thickness_mm"] == 5 and not current["history"]


def test_cancelled_calculation_receipt_is_replayable(tmp_path, monkeypatch):
    root = tmp_path / "project"
    projects.new_project(root, Path(__file__).parents[1] / "examples/01-solid.svg")
    projects.analyze_project(root)
    expected = review_journal.inspect(root)["state_sha256"]

    def cancel(*args):
        raise KeyboardInterrupt()

    monkeypatch.setattr(projects, "run_case", cancel)
    payload = dict(operation="calculate", interactive=True, panel=1, path=str(root), solver="calculix", study=False)
    for _ in range(2):
        result = worker_commands.run(payload, "cancel-pilot", expected, lambda _: pytest.fail("double exécution"))
        assert result["runs"][-1]["execution_status"] == "cancelled"
    assert len(projects.load(root)[1]["history"]) == 1


def test_interleaved_error_large_fields_and_missing_manifest(tmp_path, monkeypatch):
    root = tmp_path / "project"
    projects.new_project(root, Path(__file__).parents[1] / "examples/01-solid.svg")
    projects.analyze_project(root)
    start = review_journal.inspect(root)["state_sha256"]

    def solver(case, solver, out):
        def refuse(_):
            out.mkdir()
            (out / "fields.json").write_text('"' + "a" * (9 * 1024 * 1024) + '"')
            raise InputError("Réglage refusé")

        with pytest.raises(InputError, match="Réglage refusé"):
            worker_commands.run(dict(operation="configure", path=str(root)), "other-command", start, refuse)
        return dict(execution_status="completed", numerical_status="satisfactory")

    monkeypatch.setattr(projects, "run_case", solver)
    payload = dict(operation="calculate", interactive=True, panel=1, path=str(root), solver="calculix", study=False)
    result = worker_commands.run(payload, "large-field", start, None)
    assert result["runs"][0]["execution_status"] == "failed"
    assert not review_journal.inspect(root)["pending_command"]
    assert worker_commands.run(payload, "large-field", start, None)["runs"] == result["runs"]


def test_publish_waits_for_short_writer(tmp_path, monkeypatch):
    from threading import Event, Thread
    from time import sleep

    root = tmp_path / "project"
    projects.new_project(root, Path(__file__).parents[1] / "examples/01-solid.svg")
    projects.analyze_project(root)
    held = Event()

    def hold():
        with projects.project_writer(root):
            held.set()
            sleep(0.15)

    def solve(*args):
        Thread(target=hold).start()
        assert held.wait(2)
        return {"execution_status": "cancelled", "numerical_status": "not_evaluated"}

    monkeypatch.setattr(projects, "run_case", solve)
    payload = dict(operation="calculate", interactive=True, panel=1, path=str(root), solver="calculix", study=False)
    result = worker_commands.run(payload, "wait-lock", review_journal.inspect(root)["state_sha256"], None)
    assert result["runs"][0]["execution_status"] == "cancelled"


def test_failed_project_save_reverts_artifacts(tmp_path, monkeypatch):
    root = tmp_path / "project"
    projects.new_project(root, Path(__file__).parents[1] / "examples/01-solid.svg")
    projects.analyze_project(root)
    context = review_journal.inspect(root)["state_sha256"]

    def fail(*args):
        raise OSError("Disque plein")

    monkeypatch.setattr(
        projects, "run_case", lambda *args: {"execution_status": "failed", "numerical_status": "not_evaluated"}
    )
    monkeypatch.setattr(projects, "save", fail)
    with pytest.raises(OSError, match="Disque plein"):
        worker_commands.run(
            dict(operation="calculate", interactive=True, panel=1, path=str(root), solver="calculix", study=False),
            "full-disk",
            context,
            None,
        )
    assert not review_journal.inspect(root)["pending_command"]
    assert not list((root / "calculations").iterdir())


def test_finished_result_survives_writer_timeout_then_resumes(tmp_path):
    from oxypanel import calculation_workspace as jobs

    root = tmp_path / "project"
    root.mkdir()
    status = {"execution_status": "completed", "numerical_status": "satisfactory"}
    with pytest.raises(InputError, match="reprendre"):
        with jobs.workspace(root) as original:
            (original / "result").mkdir()
            (original / "result/manifest.json").write_text("{}")
            jobs.mark_ready(original, "binding", status)
            with jobs.workspace(root) as concurrent:
                assert jobs.resume(root, concurrent, "binding") is None
            raise InputError("Occupé", code="project_busy")
    with jobs.workspace(root) as fresh:
        assert jobs.resume(root, fresh, "binding") == status
        assert (fresh / "result/manifest.json").read_text() == "{}"
    assert list(tmp_path.iterdir()) == [root]
