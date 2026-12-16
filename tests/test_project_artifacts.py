"""Referenced artifacts survive publication boundaries; fixtures never run a solver."""

from copy import deepcopy
from functools import partial
import os
from pathlib import Path
import signal
import subprocess
import sys

import pytest

from oxypanel import (
    corrections,
    import_candidates,
    project_artifacts,
    projects,
    recipe,
    review_journal as journal,
    workshop_profile,
)
from oxypanel.mechanical import manifest
from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.model import InputError
from test_project_comparison import calculate
from test_corrections import project as correction_project
from test_review_journal import root as prepared_root


def descriptor_path(fd):
    """Path of an open descriptor: /proc on Linux, fcntl(F_GETPATH) on macOS."""
    if sys.platform == "darwin":
        import fcntl

        return Path(os.fsdecode(fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).rstrip(b"\0")))
    return Path(os.readlink(f"/proc/self/fd/{fd}"))


@pytest.fixture
def root(tmp_path):
    return prepared_root.__wrapped__(tmp_path)


def test_every_referenced_file_and_parent_is_synced_before_intent(root, monkeypatch):
    project = projects.load(root)[1]
    expected = project_artifacts.validate(root, project)
    files, folders = set(), set()
    fsync, sync = os.fsync, journal._sync

    def track_file(fd):
        files.add(descriptor_path(fd))
        fsync(fd)

    def track_folder(path):
        folders.add(Path(path))
        sync(path)

    def checkpoint(phase):
        if phase == "intent":
            assert all(root / name in files for name in expected)
            assert root in folders
            assert all((root / name).parent in folders for name in expected)

    monkeypatch.setattr(os, "fsync", track_file)
    monkeypatch.setattr(journal, "_sync", track_folder)
    monkeypatch.setattr(journal, "_checkpoint", checkpoint)
    project["name"] = "Durable references"
    projects.save(root, project)


@pytest.mark.parametrize("missing", [False, True])
def test_bad_historical_revision_cannot_be_published_again(root, missing):
    projects.analyze_project(root)
    project = projects.load(root)[1]
    path = root / project["revisions"][0]["directory"] / "report.json"
    before = (root / "project.json").read_bytes()
    if missing:
        path.unlink()
    else:
        path.write_text("{}")
    project["name"] = "Refused"
    with pytest.raises(InputError, match="Artefact référencé"):
        projects.save(root, project)
    assert (root / "project.json").read_bytes() == before
    assert journal.inspect(root)["state"] == "current"


@pytest.mark.parametrize("kind", ["revisions", "calculations"])
def test_linked_artifact_parent_is_refused_before_production(root, tmp_path, kind):
    outside = tmp_path / "outside"
    outside.mkdir()
    parent = root / kind
    if parent.exists():
        parent.rename(root / (kind + "-kept"))
    parent.symlink_to(outside, target_is_directory=True)
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        if kind == "revisions":
            projects.analyze_project(root)
        else:
            projects.calculate_project(root, 1, "aster", study=False)
    assert not list(outside.iterdir())
    assert (root / "project.json").read_bytes() == before


@pytest.mark.parametrize("study", [False, True])
def test_new_calculation_binds_input_and_recursive_result_inventory(tmp_path, monkeypatch, study):
    root = calculate(tmp_path, monkeypatch, study=study)
    project = projects.load(root)[1]
    record = project["history"][-1]
    folder = root / record["directory"]
    assert record["input_sha256"] == file_digest(folder / "input-case.json")
    assert record["result_manifest_sha256"] == file_digest(folder / "result/manifest.json")
    assert record["execution_status"] == "completed"
    referenced = project_artifacts.validate(root, project)
    assert str((folder / "result" / ("level-1/run.json" if study else "run.json")).relative_to(root)) in referenced


@pytest.mark.parametrize("change", ["input", "rehashed_result"])
def test_changed_calculation_is_unreadable_and_cannot_be_republished(tmp_path, monkeypatch, change):
    root = calculate(tmp_path, monkeypatch)
    project = projects.load(root)[1]
    folder = root / project["history"][-1]["directory"]
    before = (root / "project.json").read_bytes()
    if change == "input":
        value = read_json(folder / "input-case.json")
        value["name"] += " changed"
        write_json(folder / "input-case.json", value)
    else:
        value = read_json(folder / "result/run.json")
        value["results"]["max_displacement_mm"] *= 2
        write_json(folder / "result/run.json", value)
        manifest(folder / "result")
    shown = projects.snapshot(root)["runs"][-1]
    assert shown["execution_status"] == "unreadable" and shown["results"] is None
    with pytest.raises(InputError):
        projects.save(root, project)
    assert (root / "project.json").read_bytes() == before


def test_cancelled_partial_output_is_preserved_without_a_success_binding(root, monkeypatch):
    def cancel(case, solver, out):
        out.mkdir()
        (out / "partial.txt").write_text("unfinished")
        raise KeyboardInterrupt()

    monkeypatch.setattr(projects, "run_case", cancel)
    snapshot = projects.calculate_project(root, 1, "aster", study=False)
    record = snapshot["project"]["history"][-1]
    assert record["execution_status"] == "cancelled"
    assert "input_sha256" in record and "result_manifest_sha256" not in record
    assert (root / record["directory"] / "result/partial.txt").read_text() == "unfinished"
    assert snapshot["runs"][-1]["results"] is None


def test_invalid_completed_result_is_recorded_as_failure_without_rebinding(root, monkeypatch):
    def invalid(case, solver, out):
        out.mkdir()
        write_json(out / "run.json", {"solver": "other", "execution_status": "completed"})
        manifest(out)
        return {"execution_status": "completed", "numerical_status": "satisfactory"}

    monkeypatch.setattr(projects, "run_case", invalid)
    snapshot = projects.calculate_project(root, 1, "aster", study=False)
    record = snapshot["project"]["history"][-1]
    assert record["execution_status"] == "failed"
    assert "result_manifest_sha256" not in record
    assert snapshot["runs"][-1]["results"] is None
    assert (root / record["directory"] / "result/run.json").is_file()


def test_applied_recipe_definition_is_bound_to_its_content_address(root):
    recipe.adopt(root)
    recipe.apply_output(root)
    project = projects.load(root)[1]
    definition = root / project["source"]["recipe_definition"]
    value = read_json(definition)
    value["geometry_sha256"] = "0" * 64
    write_json(definition, value)
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError, match="Définition de recette modifiée"):
        projects.save(root, project)
    assert (root / "project.json").read_bytes() == before


def test_historical_recipe_definition_remains_bound_after_branching(root):
    recipe.adopt(root)
    recipe.apply_output(root)
    project = projects.load(root)[1]
    applied = project["source"]
    # A new branch discards a forward source version but retains its analysis.
    project["source_versions"] = [project["source_versions"][0]]
    project["source"] = project["source_versions"][0]
    project["source_cursor"] = 0
    project["dirty"] = True
    projects.save(root, project)
    projects.analyze_project(root)
    definition = root / applied["recipe_definition"]
    value = read_json(definition)
    value["geometry_sha256"] = "0" * 64
    write_json(definition, value)
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError, match="Définition de recette modifiée"):
        projects.save(root, projects.load(root)[1])
    assert (root / "project.json").read_bytes() == before


def test_artifact_inventory_limits_refuse_publication(root, monkeypatch):
    monkeypatch.setattr(project_artifacts, "MAX_FILE_BYTES", 1)
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError, match="trop volumineux"):
        projects.save(root, projects.load(root)[1])
    assert (root / "project.json").read_bytes() == before


def test_previous_workshop_profile_is_synced_before_publication(root, monkeypatch):
    current = workshop_profile.load(root)
    files = set()
    fsync = os.fsync

    def track(fd):
        files.add(descriptor_path(fd))
        fsync(fd)

    def checkpoint(phase):
        if phase == "intent":
            history = list((root / "workshop-history").glob("*.json"))
            assert len(history) == 1 and history[0] in files
            assert read_json(history[0]) == current["profile"]

    monkeypatch.setattr(os, "fsync", track)
    monkeypatch.setattr(journal, "_checkpoint", checkpoint)
    profile = deepcopy(current["profile"])
    profile["name"] = "Atelier"
    workshop_profile.save(root, current["etag"], profile)


@pytest.mark.parametrize("producer", ["adopt", "definitions", "proposal"])
def test_linked_production_folder_is_refused_without_external_writes(tmp_path, producer):
    root = correction_project(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    if producer == "adopt":
        (root / "recipes").symlink_to(outside, target_is_directory=True)
        action = partial(recipe.adopt, root)
    elif producer == "definitions":
        recipe.adopt(root)
        identifier = projects.load(root)[1]["recipe_id"]
        (root / "recipes" / identifier / "definitions").symlink_to(outside, target_is_directory=True)
        action = partial(recipe.apply_output, root)
    else:
        (root / "proposals").symlink_to(outside, target_is_directory=True)
        action = partial(corrections.propose, root, 1, "remove_hole", {"center": [50, 80]})
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        action()
    assert not list(outside.iterdir())
    assert (root / "project.json").read_bytes() == before


@pytest.mark.parametrize("producer", ["recipe", "correction"])
def test_generated_source_cannot_follow_an_in_project_storage_link(tmp_path, producer):
    root = correction_project(tmp_path)
    if producer == "recipe":
        recipe.adopt(root)
        action = partial(recipe.apply_output, root)
    else:
        proposal = corrections.propose(root, 1, "remove_hole", {"center": [50, 80]})
        action = partial(corrections.apply, root, proposal["id"])
    storage = root / "preserved-sources"
    (root / "sources").rename(storage)
    (root / "sources").symlink_to(storage, target_is_directory=True)
    before = (root / "project.json").read_bytes()
    old = {p.name: p.read_bytes() for p in storage.iterdir()}
    with pytest.raises(InputError):
        action()
    assert {p.name: p.read_bytes() for p in storage.iterdir()} == old
    assert (root / "project.json").read_bytes() == before


def test_candidate_publication_refuses_linked_revision_destination(root):
    project = projects.load(root)[1]
    prepared = import_candidates.prepare(
        root,
        project["updated_utc"],
        project["source"]["sha256"],
        project["active_revision"],
        project["settings"],
        project["mechanical"],
        project["raster"],
    )
    storage = root / "preserved-revisions"
    (root / "revisions").rename(storage)
    (root / "revisions").symlink_to(storage, target_is_directory=True)
    before = (root / "project.json").read_bytes()
    names = {p.name for p in storage.iterdir()}
    with pytest.raises(InputError):
        import_candidates.apply(
            root,
            prepared["id"],
            prepared["sha256"],
            project["updated_utc"],
            project["source"]["sha256"],
            project["active_revision"],
        )
    assert {p.name for p in storage.iterdir()} == names
    assert (root / "project.json").read_bytes() == before


@pytest.mark.parametrize("alter", [False, True])
def test_sigkill_analysis_resume_rechecks_referenced_files(root, alter):
    code = """
import os,signal,sys
from oxypanel import projects,review_journal as journal
def stop(phase):
    if phase=='intent':os.kill(os.getpid(),signal.SIGKILL)
journal._checkpoint=stop
projects.analyze_project(sys.argv[1])
"""
    child = subprocess.run([sys.executable, "-I", "-c", code, str(root)], capture_output=True, timeout=25)
    assert child.returncode == -signal.SIGKILL
    assert journal.inspect(root)["state"] == "pending"
    before = (root / "project.json").read_bytes()
    prepared = max(root.glob("revisions/*"), key=lambda path: path.stat().st_mtime_ns)
    if alter:
        (prepared / "report.json").write_text("{}")
        with pytest.raises(InputError):
            projects.resume_pending(root)
        assert (root / "project.json").read_bytes() == before
        assert journal.inspect(root)["state"] == "pending"
    else:
        projects.resume_pending(root)
        assert journal.inspect(root)["state"] == "current"
        assert projects.load(root)[1]["active_revision"] == prepared.name
        assert (root / "project.json").read_bytes() != before


def test_direct_inventory_returns_unique_local_files_without_mutating_project(root):
    project = projects.load(root)[1]
    before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    inventory = project_artifacts.validate(root, project)
    assert inventory and len(inventory) == len(set(inventory))
    assert project["source"]["path"] in inventory
    assert all(not Path(name).is_absolute() and (root / name).is_file() for name in inventory)
    assert before == {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("limit", ["MAX_FILES", "MAX_BYTES", "MAX_FILE_BYTES"])
def test_direct_inventory_enforces_each_resource_limit_without_writes(root, monkeypatch, limit):
    before = (root / "project.json").read_bytes()
    monkeypatch.setattr(project_artifacts, limit, 0)
    with pytest.raises(InputError, match="volumineux"):
        project_artifacts.validate(root, projects.load(root)[1])
    assert (root / "project.json").read_bytes() == before


@pytest.mark.parametrize("reference", ["../outside.svg", "/tmp/outside.svg"])
def test_direct_inventory_rejects_source_paths_outside_project(root, reference):
    project = deepcopy(projects.load(root)[1])
    project["source"]["path"] = reference
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        project_artifacts.validate(root, project)
    assert (root / "project.json").read_bytes() == before
