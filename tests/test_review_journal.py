"""Actual project files and abrupt owned-process exits; no approval or solver."""

from copy import deepcopy
import json
import shutil
import signal
import subprocess
import sys

import pytest

from oxypanel import projects, review_journal as journal, workshop_profile
from oxypanel.mechanical_case import read_json, file_digest
from oxypanel.model import FutureSchema, InputError


@pytest.fixture
def root(tmp_path):
    source = tmp_path / "source.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    root = tmp_path / "project"
    projects.new_project(root, source, {"panel_width_mm": 100, "panel_height_mm": 200})
    projects.analyze_project(root)
    return root


def changed(root):
    _, project = projects.load(root)
    project["settings"]["thickness_mm"] = 4
    project["dirty"] = True
    return project


def test_every_pointer_is_bound_to_an_immutable_chained_pair(root):
    status = journal.inspect(root)
    assert status["state"] == "current" and status["sequence"] == 4
    assert status["epochs"] == {"cutting": 2, "dossier": 2}
    _, project = projects.load(root)
    assert project["review_journal"]["epochs"] == status["epochs"]
    events = sorted((root / journal.FOLDER / "events").glob("*.json"))
    assert [read_json(p)["action"] for p in events] == ["intent", "commit", "intent", "commit"]
    before = {p: p.read_bytes() for p in events}
    projects.save(root, changed(root))
    assert all(p.read_bytes() == data for p, data in before.items())
    assert journal.inspect(root)["epochs"] == {"cutting": 3, "dossier": 3}
    assert journal.inspect(root)["authorizes_export"] is False


def test_duplicate_save_id_is_not_published_twice_and_different_payload_is_refused(root):
    proposal = changed(root)
    expected = journal.inspect(root)["state_sha256"]
    projects.save(root, proposal, request_id="request-once", expected_context=expected)
    before = journal.inspect(root)
    bytes_before = (root / "project.json").read_bytes()
    projects.save(root, proposal, request_id="request-once", expected_context=expected)
    assert journal.inspect(root) == before
    assert (root / "project.json").read_bytes() == bytes_before
    proposal["settings"]["thickness_mm"] = 5
    with pytest.raises(InputError) as exc:
        projects.save(root, proposal, request_id="request-once", expected_context=expected)
    assert exc.value.code == "review_request_conflict"
    assert (root / "project.json").read_bytes() == bytes_before


def test_stale_expected_context_cannot_overwrite_a_newer_edit(root):
    before = journal.inspect(root)
    old = changed(root)
    _, current = projects.load(root)
    current["name"] = "A newer edit"
    projects.save(root, current)
    committed = (root / "project.json").read_bytes()
    with pytest.raises(InputError) as exc:
        projects.save(root, old, expected_context=before["state_sha256"])
    assert exc.value.code == "review_journal_conflict"
    assert (root / "project.json").read_bytes() == committed


def test_save_preserves_history_object_references_for_running_jobs(root):
    _, project = projects.load(root)
    record = {"id": "kept", "directory": "calculations/kept", "execution_status": "running"}
    project["history"].append(record)
    projects.save(root, project)
    assert project["history"][0] is record
    record["execution_status"] = "cancelled"
    projects.save(root, project)
    assert projects.load(root)[1]["history"][0]["execution_status"] == "cancelled"


@pytest.mark.parametrize("phase", ["staged", "intent", "published:project.json", "committed"])
def test_sigkill_at_each_publication_boundary_and_explicit_resume(root, phase):
    before = (root / "project.json").read_bytes()
    expected = journal.inspect(root)["state_sha256"]
    proposal = changed(root)
    code = """
import os,signal,sys
from oxypanel import projects,review_journal as journal
root,phase=sys.argv[1:]
def stop(current):
    if current==phase:os.kill(os.getpid(),signal.SIGKILL)
journal._checkpoint=stop
_,project=projects.load(root)
project['settings']['thickness_mm']=4
project['dirty']=True
projects.save(root,project,request_id='crash-once',expected_context=journal.inspect(root)['state_sha256'])
"""
    child = subprocess.run([sys.executable, "-I", "-c", code, str(root), phase], capture_output=True, timeout=20)
    assert child.returncode == -signal.SIGKILL and not child.stdout
    status = journal.inspect(root)
    if phase == "staged":
        assert status["state"] == "current" and (root / "project.json").read_bytes() == before
        projects.save(root, proposal, request_id="crash-once", expected_context=expected)
    elif phase != "committed":
        assert status["state"] == "pending" and status["authorizes_export"] is False
        assert "attente" in projects.snapshot(root)["pending_save"]
        with pytest.raises(InputError) as exc:
            projects.save(root, proposal, request_id="crash-once", expected_context=expected)
        assert exc.value.code == "review_journal_pending"
        resumed = projects.resume_pending(root)
        assert resumed["project"]["settings"]["thickness_mm"] == 4
    else:
        assert status["state"] == "current"
        sequence = status["sequence"]
        projects.save(root, proposal, request_id="crash-once", expected_context=expected)
        assert journal.inspect(root)["sequence"] == sequence
    assert journal.inspect(root)["state"] == "current"
    assert journal.inspect(root)["epochs"] == {"cutting": 3, "dossier": 3}


def test_abort_only_before_publication_preserves_input_and_cannot_reuse_id(root, monkeypatch):
    before = (root / "project.json").read_bytes()

    def stop(phase):
        if phase == "intent":
            raise RuntimeError("test interruption")

    with monkeypatch.context() as stopped:
        stopped.setattr(journal, "_checkpoint", stop)
        with pytest.raises(RuntimeError):
            projects.save(root, changed(root), request_id="abandoned")
    journal.resume(root, abort=True)
    assert (root / "project.json").read_bytes() == before
    assert journal.inspect(root)["epochs"] == {"cutting": 2, "dossier": 2}
    with pytest.raises(InputError):
        projects.save(root, changed(root), request_id="abandoned")


def test_already_published_pointer_cannot_be_abandoned(root, monkeypatch):
    def stop(phase):
        if phase == "published":
            raise RuntimeError("test interruption")

    with monkeypatch.context() as stopped:
        stopped.setattr(journal, "_checkpoint", stop)
        with pytest.raises(RuntimeError):
            projects.save(root, changed(root))
    with pytest.raises(InputError):
        journal.resume(root, abort=True)
    projects.resume_pending(root)
    assert journal.inspect(root)["state"] == "current"


@pytest.mark.parametrize("mode", ["truncated", "missing", "changed", "future", "linked"])
def test_broken_event_chain_never_rewrites_or_continues(root, tmp_path, mode):
    event = sorted((root / journal.FOLDER / "events").glob("*.json"))[1]
    if mode == "truncated":
        event.write_bytes(b'{"schema_version":')
    elif mode == "missing":
        event.unlink()
    elif mode == "changed":
        data = read_json(event)
        data["data"]["transaction_id"] = "tx-" + "a" * 32
        event.write_text(json.dumps(data))
    elif mode == "future":
        data = read_json(event)
        data["schema_version"] = 2
        event.write_text(json.dumps(data))
    else:
        external = tmp_path / "outside"
        event.rename(external)
        event.symlink_to(external)
    before = (root / "project.json").read_bytes()
    contents = event.read_bytes() if event.exists() else None
    with pytest.raises(InputError):
        journal.inspect(root)
    with pytest.raises(InputError):
        projects.save(root, changed(root))
    assert (root / "project.json").read_bytes() == before
    assert (event.read_bytes() if event.exists() else None) == contents


def test_deleted_journal_cannot_be_bootstrapped_over_an_existing_binding(root):
    shutil.rmtree(root / journal.FOLDER)
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        projects.save(root, changed(root))
    assert (root / "project.json").read_bytes() == before
    assert not (root / journal.FOLDER).exists()


def test_tampered_staging_and_changed_current_file_refuse_resume(root, monkeypatch):
    def stop(phase):
        if phase == "intent":
            raise RuntimeError("test interruption")

    with monkeypatch.context() as stopped:
        stopped.setattr(journal, "_checkpoint", stop)
        with pytest.raises(RuntimeError):
            projects.save(root, changed(root))
    transaction = root / journal.FOLDER / "transactions" / journal.inspect(root)["pending_transaction"]
    after = transaction / "after-0.json"
    original = after.read_bytes()
    after.write_bytes(b"tampered")
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        projects.resume_pending(root)
    assert (root / "project.json").read_bytes() == before
    after.write_bytes(original)
    (root / "project.json").write_bytes(before + b" ")
    with pytest.raises(InputError):
        projects.resume_pending(root)


def test_explicit_recovery_and_old_content_force_monotonic_revocation(root):
    _, project = projects.load(root)
    original = deepcopy(project)
    projects.save(root, changed(root))
    prior = journal.inspect(root)["epochs"]
    (root / "project.json").write_text("corrupted")
    restored = projects.recover_project(root)
    assert restored["project"]["settings"] == original["settings"]
    assert journal.inspect(root)["epochs"] == {key: value + 1 for key, value in prior.items()}
    assert restored["project"]["review_journal"] != original["review_journal"]


def test_display_edits_do_not_revoke_and_material_only_revokes_dossier(root):
    before = journal.inspect(root)["epochs"]
    _, project = projects.load(root)
    project.update(name="Display", display={"camera": [1, 2, 3], "hdpi": 200, "theme": "dark"})
    projects.save(root, project)
    assert journal.inspect(root)["epochs"] == before
    project["mechanical"]["material"]["E_MPa"] = 190000
    projects.save(root, project)
    assert journal.inspect(root)["epochs"] == {"cutting": before["cutting"], "dossier": before["dossier"] + 1}


def test_multi_file_publication_is_completed_after_one_sidecar_and_rejects_tampering(root, monkeypatch):
    profile = workshop_profile.default_profile()
    profile["rules"]["finish"]["value"] = "Brut"
    _, project = projects.load(root)
    before = journal.inspect(root)["epochs"]

    def stop(phase):
        if phase == "published:workshop-profile.json":
            raise RuntimeError("test interruption")

    with monkeypatch.context() as stopped:
        stopped.setattr(journal, "_checkpoint", stop)
        with pytest.raises(RuntimeError):
            projects.save(root, project, sidecars={"workshop-profile.json": profile})
    assert journal.inspect(root)["state"] == "pending"
    projects.resume_pending(root)
    assert read_json(root / "workshop-profile.json") == profile
    assert journal.inspect(root)["epochs"] == {"cutting": before["cutting"], "dossier": before["dossier"] + 1}
    (root / "workshop-profile.json").write_text("tampered")
    assert journal.inspect(root)["state"] == "inconsistent"
    with pytest.raises(InputError):
        projects.save(root, project)


def test_legacy_read_is_not_implicitly_migrated_and_first_save_creates_binding(root):
    _, project = projects.load(root)
    shutil.rmtree(root / journal.FOLDER)
    project.pop("review_journal")
    (root / "project.json").write_text(json.dumps(project))
    before = (root / "project.json").read_bytes()
    assert journal.inspect(root)["state"] == "legacy"
    projects.snapshot(root)
    assert (root / "project.json").read_bytes() == before and not (root / journal.FOLDER).exists()
    projects.save(root, project)
    assert journal.inspect(root)["state"] == "current"


def test_future_project_is_not_overwritten_and_events_survive_root_move(root, tmp_path):
    state = journal.inspect(root)
    moved = tmp_path / "moved"
    shutil.copytree(root, moved)
    assert journal.inspect(moved) == state
    _, project = projects.load(root)
    future = deepcopy(project)
    future["schema_version"] = 2
    (root / "project.json").write_text(json.dumps(future))
    before = (root / "project.json").read_bytes()
    with pytest.raises((InputError, FutureSchema)):
        projects.save(root, project)
    assert (root / "project.json").read_bytes() == before


def test_owned_writer_lock_cannot_be_bypassed(root):
    code = """
import sys
from oxypanel import projects
root=sys.argv[1]
_,project=projects.load(root)
projects.save(root,project)
"""
    before = file_digest(root / "project.json")
    with projects.project_writer(root):
        child = subprocess.run([sys.executable, "-I", "-c", code, str(root)], capture_output=True, timeout=20)
        assert child.returncode != 0 and "déjà en cours" in child.stderr.decode()
    assert file_digest(root / "project.json") == before


@pytest.mark.parametrize("options", [{"recovery": "false"}, {"force_revoke": 1}, {"expected_context": True}])
def test_untyped_recovery_flags_do_not_weaken_the_protocol(root, options):
    before = journal.inspect(root)
    with pytest.raises(InputError):
        projects.save(root, changed(root), **options)
    assert journal.inspect(root) == before
