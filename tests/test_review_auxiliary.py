"""Auxiliary recovery preserves physical review bindings and saved project bytes."""

from copy import deepcopy
import json
import signal
import subprocess
import sys
import uuid

import pytest

from oxypanel import projects, review_auxiliary as auxiliary, review_journal as journal, settings_drafts as drafts
from oxypanel.mechanical_case import read_json
from oxypanel.model import InputError
from test_review_journal import root as root
from test_worker_commands import call, frame


def proposal(root, identifier=None, sequence=1):
    project = projects.load(root)[1]
    identifier = identifier or str(uuid.uuid4())
    value = {
        "schema_version": 1,
        "kind": "SettingsDraft",
        "id": identifier,
        "sequence": sequence,
        "base_sha256": drafts.base_key(project),
        "values": deepcopy(drafts.values(project)),
        "state": "editing",
        "saved_utc": projects.stamp(),
    }
    value["values"]["settings"]["thickness_mm"] = 4
    return "editing-drafts/" + identifier + ".json", value


def stop_at(monkeypatch, phase):
    def stop(current):
        if current == phase:
            raise RuntimeError("interrupted")

    monkeypatch.setattr(journal, "_checkpoint", stop)


def test_auxiliary_replay_keeps_physical_context_and_project_bytes(root):
    before = journal.inspect(root)
    saved = (root / "project.json").read_bytes()
    name, value = proposal(root)
    auxiliary.write(root, {name: value}, request_id="once", expected_context=before["state_sha256"])
    current = journal.inspect(root)
    assert current["state_sha256"] == before["state_sha256"] and current["epochs"] == before["epochs"]
    assert current["auxiliary_state_sha256"] != before["auxiliary_state_sha256"]
    assert (root / "project.json").read_bytes() == saved
    auxiliary.write(root, {name: value}, request_id="once", expected_context=before["state_sha256"])
    assert journal.inspect(root) == current
    with pytest.raises(InputError) as error:
        auxiliary.write(
            root, {name: {**value, "sequence": 2}}, request_id="once", expected_context=before["state_sha256"]
        )
    assert error.value.code == "review_request_conflict"


@pytest.mark.parametrize("phase", ["aux_staged", "aux_intent", "aux_published", "aux_committed"])
def test_sigkill_auxiliary_boundaries_and_explicit_recovery(root, phase):
    name, value = proposal(root)
    before = journal.inspect(root)
    saved = (root / "project.json").read_bytes()
    program = """
import json,os,signal,sys
from oxypanel import review_auxiliary,review_journal
root,phase,name,value=sys.argv[1:]
def stop(current):
    if current==phase:os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
review_auxiliary.write(root,{name:json.loads(value)},request_id='crash-once')
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", program, str(root), phase, name, json.dumps(value)],
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == -signal.SIGKILL, result.stderr
    current = journal.inspect(root)
    if phase in ("aux_intent", "aux_published"):
        assert current["state"] == "pending"
        with pytest.raises(InputError):
            auxiliary.write(root, {name: value}, request_id="crash-once")
        projects.resume_pending(root)
    else:
        auxiliary.write(root, {name: value}, request_id="crash-once")
    assert read_json(root / name) == value
    assert journal.inspect(root)["state"] == "current"
    assert journal.inspect(root)["epochs"] == before["epochs"]
    assert journal.inspect(root)["state_sha256"] == before["state_sha256"]
    assert (root / "project.json").read_bytes() == saved


@pytest.mark.parametrize("damage", ["target", "stage", "project", "unrelated", "linked_stage", "future_stage"])
def test_recovery_refuses_changed_copies_and_unrelated_changes(root, monkeypatch, damage):
    other, previous = proposal(root)
    auxiliary.write(root, {other: previous})
    name, value = proposal(root)
    with monkeypatch.context() as stopped:
        stop_at(stopped, "aux_intent")
        with pytest.raises(RuntimeError):
            auxiliary.write(root, {name: value})
    event = journal._history(root)["pending"]
    manifest, folder = auxiliary._manifest(root, event)
    staged = folder / manifest["files"][name]["after_file"]
    if damage == "target":
        (root / name).write_text("{}")
    elif damage == "stage":
        staged.write_text("{}")
    elif damage == "project":
        (root / "project.json").write_bytes((root / "project.json").read_bytes() + b" ")
    elif damage == "unrelated":
        (root / other).write_bytes((root / other).read_bytes() + b" ")
    elif damage == "linked_stage":
        staged.unlink()
        staged.symlink_to(root / other)
    else:
        staged.write_text('{"schema_version":99}')
    preserved = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*.json")}
    with pytest.raises(InputError):
        journal.resume(root)
    assert {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*.json")} == preserved


@pytest.mark.parametrize("published", [False, True])
def test_auxiliary_abort_only_before_publication(root, monkeypatch, published):
    name, value = proposal(root)
    before = journal.inspect(root)
    with monkeypatch.context() as stopped:
        stop_at(stopped, "aux_published" if published else "aux_intent")
        with pytest.raises(RuntimeError):
            auxiliary.write(root, {name: value}, request_id="aborted")
    if published:
        with pytest.raises(InputError):
            journal.resume(root, abort=True)
        journal.resume(root)
    else:
        journal.resume(root, abort=True)
        assert not (root / name).exists()
    assert journal.inspect(root)["epochs"] == before["epochs"]
    with pytest.raises(InputError):
        auxiliary.write(root, {name: value}, request_id="aborted", expected_context="f" * 64)


def test_stale_context_and_invalid_paths_do_not_publish(root):
    name, value = proposal(root)
    before = journal.inspect(root)
    with pytest.raises(InputError):
        auxiliary.write(root, {name: value}, expected_context="f" * 64)
    for bad in ("project.json", "../outside.json", "editing-drafts/" + ("a-" * 18) + ".json"):
        with pytest.raises(InputError):
            auxiliary.write(root, {bad: value})
    assert not (root / name).exists()
    assert journal.inspect(root) == before


def test_event_capacity_refuses_before_publishing_a_pointer(root, monkeypatch):
    name, value = proposal(root)
    before = journal.inspect(root)
    monkeypatch.setattr(journal, "MAX_EVENTS", before["sequence"] + 1)
    with pytest.raises(InputError, match="trop volumineux"):
        auxiliary.write(root, {name: value})
    assert journal.inspect(root) == before
    assert not (root / name).exists()


def test_native_autosaves_share_physical_context_and_replay_saved_receipt(root):
    name, value = proposal(root)
    saved = (root / "project.json").read_bytes()
    before = journal.inspect(root)
    request = frame(
        root,
        "save_settings_draft",
        id=value["id"],
        sequence=1,
        base_sha256=value["base_sha256"],
        values=value["values"],
    )
    result, original = call(request)
    assert result.returncode == 0, result.stderr
    current = journal.inspect(root)
    result, repeated = call(request)
    assert result.returncode == 0 and repeated == original
    assert journal.inspect(root) == current
    request["request_id"] = "second-save"
    request["payload"]["sequence"] = 2
    result, response = call(request)
    assert result.returncode == 0 and response["sequence"] == 2, result.stderr
    assert read_json(root / name)["sequence"] == 2
    assert journal.inspect(root)["state_sha256"] == before["state_sha256"]
    assert journal.inspect(root)["epochs"] == before["epochs"]
    assert (root / "project.json").read_bytes() == saved


@pytest.mark.parametrize("phase", ["aux_intent", "aux_published", "command_result_staged"])
def test_native_interruption_never_reexecutes_autosave(root, phase):
    _, value = proposal(root)
    request = frame(
        root,
        "save_settings_draft",
        id=value["id"],
        sequence=1,
        base_sha256=value["base_sha256"],
        values=value["values"],
    )
    program = """
import os,signal,sys
from oxypanel import desktop_worker,review_journal
phase=sys.argv[1]
def stop(current):
    if current==phase:os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
raise SystemExit(desktop_worker.main())
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", program, phase],
        input=json.dumps(request),
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == -signal.SIGKILL, result.stderr
    before = journal.inspect(root)
    result, error = call(request)
    assert result.returncode == 2 and error["code"] == "review_journal_pending"
    assert journal.inspect(root) == before
    if phase != "command_result_staged":
        journal.resume(root)
        assert projects.snapshot(root)["pending_command"]["can_finish"] is False
        from oxypanel import worker_commands

        epochs = journal.inspect(root)["epochs"]
        recovered = worker_commands.resolve(root, "command-one", "abandon")
        assert recovered["pending_command"] is None
        assert journal.inspect(root)["epochs"] == {key: count + 1 for key, count in epochs.items()}
        result, error = call(request)
        assert result.returncode == 2 and error["code"] == "review_request_conflict"
    else:
        from oxypanel import worker_commands

        recovered = worker_commands.resolve(root, "command-one", "finish")
        assert recovered["pending_command"] is None
        assert recovered["settings_drafts"][0]["sequence"] == 1
        result, response = call(request)
        assert result.returncode == 0 and response["saved"] is True
