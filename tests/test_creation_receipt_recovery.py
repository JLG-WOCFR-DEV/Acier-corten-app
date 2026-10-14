from pathlib import Path
import json
import signal
import subprocess
import sys

import pytest

from oxypanel import (
    creation_receipt_recovery as recovery,
    project_creation as creation,
    review_journal as journal,
)
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError
from oxypanel.worker_commands import run


@pytest.fixture
def damaged(tmp_path, monkeypatch):
    source = tmp_path / "source.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    destination = tmp_path / "new"

    def stop(phase):
        if phase == "creation_prepared":
            raise RuntimeError("interrupted")

    with monkeypatch.context() as stopped:
        stopped.setattr(journal, "_checkpoint", stop)
        with pytest.raises(RuntimeError):
            creation.run(
                {"operation": "new_project", "path": str(destination), "source": str(source)},
                "original-one",
                None,
                dispatch,
            )
    receipt = creation._folder(destination)
    sorted((receipt / "events").glob("*.json"))[-1].write_text("{")
    return destination, receipt


def files(root):
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and not path.name.endswith(".lock")
    }


def test_recover_independent_copy_preserves_receipt_and_revokes_review(damaged):
    destination, receipt = damaged
    original = files(receipt)
    offer = recovery.describe(receipt)
    assert offer["choices"] == ["prepared"] and offer["can_recover"]
    source_before = journal.inspect(receipt / "project")
    payload = {
        "operation": "resolve_project_creation_repair",
        "path": str(receipt),
        "expected_repair_context": offer["context_sha256"],
        "mode": "recover",
        "project_copy": "prepared",
    }
    result = run(payload, "repair-one", None, dispatch)
    root = Path(result["path"])
    record = recovery.quarantine_record(receipt)
    preserved = receipt.parent.parent / record["directory"]
    assert files(preserved) == original
    assert root.exists() and root != destination and not destination.exists()
    assert journal.inspect(root)["epochs"] == {key: value + 1 for key, value in source_before["epochs"].items()}
    assert journal.inspect(root)["authorizes_export"] is False
    assert run(payload, "repair-one", None, dispatch) == result
    assert recovery.describe(receipt) is None


def test_quarantine_allows_other_creations_but_old_request_stays_blocked(damaged, tmp_path):
    destination, receipt = damaged
    original = files(receipt)
    offer = recovery.describe(receipt)
    result = recovery.resolve(receipt, offer["context_sha256"], "quarantine")
    assert result["state"] == "quarantined"
    record = recovery.quarantine_record(receipt)
    assert files(tmp_path / record["directory"]) == original
    with pytest.raises(InputError):
        creation.run(
            {"operation": "new_project", "path": str(destination), "source": str(tmp_path / "source.svg")},
            "original-one",
            None,
            dispatch,
        )
    created = creation.run(
        {"operation": "new_project", "path": str(tmp_path / "other"), "source": str(tmp_path / "source.svg")},
        "another-id",
        None,
        dispatch,
    )
    assert Path(created["path"]).exists()


def test_missing_intent_still_recovers_prepared_project(damaged):
    _, receipt = damaged
    (receipt / "intent.json").unlink()
    offer = recovery.describe(receipt)
    assert offer["can_recover"]
    result = recovery.resolve(receipt, offer["context_sha256"], "recover", "prepared")
    assert Path(result["path"]).is_dir()


def test_changed_context_and_future_receipt_refused_without_mutation(damaged):
    _, receipt = damaged
    offer = recovery.describe(receipt)
    (receipt / "extra.txt").write_text("changed")
    before = files(receipt)
    with pytest.raises(InputError):
        recovery.resolve(receipt, offer["context_sha256"], "quarantine")
    assert files(receipt) == before

    (receipt / "prepared.json").write_text('{"schema_version":99}')
    before = files(receipt)
    with pytest.raises(InputError):
        recovery.describe(receipt)
    assert files(receipt) == before


def test_detached_published_receipt_is_located_by_destination_hash(tmp_path):
    source = tmp_path / "source.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    destination = tmp_path / "published"
    creation.run(
        {"operation": "new_project", "path": str(destination), "source": str(source)},
        "published-original",
        None,
        dispatch,
    )
    receipt = creation._folder(destination)
    (receipt / "intent.json").unlink()
    original = files(destination)
    offer = recovery.describe(receipt)
    assert offer["choices"] == ["published"]
    result = recovery.resolve(receipt, offer["context_sha256"], "recover", "published")
    assert Path(result["path"]) != destination
    assert files(destination) == original
    assert recovery.quarantine_record(receipt)["known_request_id"] == "published-original"


@pytest.mark.parametrize(
    "phase",
    [
        "receipt_repair_staged",
        "receipt_repair_intent",
        "receipt_repair_preserved",
        "receipt_repair_quarantined",
        "creation_prepared",
        "creation_published",
        "receipt_repair_copy_published",
        "receipt_repair_completed",
        "receipt_repair_closed",
    ],
)
def test_sigkill_repair_is_preserved_resumable_and_never_reruns_creation(damaged, phase):
    _, receipt = damaged
    original = files(receipt)
    offer = recovery.describe(receipt)
    payload = {
        "operation": "resolve_project_creation_repair",
        "path": str(receipt),
        "expected_repair_context": offer["context_sha256"],
        "mode": "recover",
        "project_copy": "prepared",
    }
    request = {"protocol_version": 1, "request_id": "sigkill-repair", "payload": payload}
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

    def invoke(body):
        outcome = subprocess.run(
            [sys.executable, "-I", "-m", "oxypanel.desktop_worker"],
            input=json.dumps(body),
            text=True,
            capture_output=True,
            timeout=30,
        )
        return outcome, json.loads(outcome.stdout.splitlines()[-1])["data"]

    before = files(receipt.parent.parent)
    outcome, response = invoke(request)
    if phase in ("receipt_repair_staged", "receipt_repair_closed"):
        assert outcome.returncode == 0, outcome.stderr + " " + str(response)
        root = Path(response["path"])
    else:
        assert outcome.returncode == 2
        assert files(receipt.parent.parent) == before
        pending = recovery.describe(receipt)
        assert pending["state"] == "interrupted" and pending["can_resume"]
        listing = creation.library_preparations(receipt.parent.parent)
        assert any(row.get("repair", {}).get("state") == "interrupted" for row in listing["unreadable_creations"])
        root = Path(recovery.resolve(receipt, pending["context_sha256"], "resume")["path"])
    record = recovery.quarantine_record(receipt)
    assert files(receipt.parent.parent / record["directory"]) == original
    frozen = files(receipt.parent.parent)
    outcome, repeated = invoke(request)
    assert outcome.returncode == 0, outcome.stderr + " " + str(repeated)
    assert repeated["path"] == str(root)
    assert files(receipt.parent.parent) == frozen


def test_incomplete_copy_can_only_be_stopped_without_rerunning_domain(damaged, monkeypatch):
    _, receipt = damaged
    original = files(receipt)
    offer = recovery.describe(receipt)

    def stop(phase):
        if phase == "creation_started":
            raise RuntimeError("interrupted")

    with monkeypatch.context() as stopped:
        stopped.setattr(journal, "_checkpoint", stop)
        with pytest.raises(RuntimeError):
            recovery.resolve(receipt, offer["context_sha256"], "recover", "prepared")
    pending = recovery.describe(receipt)
    assert pending["can_resume"] is False and pending["can_stop"] is True
    assert recovery.resolve(receipt, pending["context_sha256"], "stop")["state"] == "quarantined"
    record = recovery.quarantine_record(receipt)
    assert files(receipt.parent.parent / record["directory"]) == original
    assert not (receipt.parent.parent / recovery.PENDING).exists()


def test_staged_id_cannot_be_reused_for_a_different_repair_body(damaged, monkeypatch):
    _, receipt = damaged
    offer = recovery.describe(receipt)
    payload = {
        "operation": "resolve_project_creation_repair",
        "path": str(receipt),
        "expected_repair_context": offer["context_sha256"],
        "mode": "quarantine",
    }

    def stop(phase):
        if phase == "receipt_repair_staged":
            raise RuntimeError("interrupted")

    with monkeypatch.context() as stopped:
        stopped.setattr(journal, "_checkpoint", stop)
        with pytest.raises(RuntimeError):
            run(payload, "same-staged-id", None, dispatch)
    changed = {**payload, "mode": "recover", "project_copy": "prepared"}
    with pytest.raises(InputError) as error:
        run(changed, "same-staged-id", None, dispatch)
    assert error.value.code == "review_request_conflict"
    assert run(payload, "same-staged-id", None, dispatch)["state"] == "quarantined"


@pytest.mark.parametrize("damage", ["archive", "intent", "future_intent", "linked_archive"])
def test_damaged_recovery_plan_cannot_publish_or_change_original(damaged, monkeypatch, damage):
    _, receipt = damaged
    offer = recovery.describe(receipt)

    def stop(phase):
        if phase == "receipt_repair_intent":
            raise RuntimeError("interrupted")

    with monkeypatch.context() as stopped:
        stopped.setattr(journal, "_checkpoint", stop)
        with pytest.raises(RuntimeError):
            recovery.resolve(receipt, offer["context_sha256"], "recover", "prepared")
    parent = receipt.parent.parent
    plan, folder = recovery._pointer(parent)
    archive = folder / "source.zip"
    if damage == "archive":
        archive.write_bytes(archive.read_bytes() + b" ")
    elif damage == "linked_archive":
        copy = folder / "copy.zip"
        copy.write_bytes(archive.read_bytes())
        archive.unlink()
        archive.symlink_to(copy)
    elif damage == "intent":
        (folder / "intent.json").write_text("{}")
    else:
        (folder / "intent.json").write_text('{"schema_version":99}')
    before = files(receipt)
    with pytest.raises(InputError):
        token = recovery.describe(receipt)["context_sha256"]
        recovery.resolve(receipt, token, "resume")
    assert files(receipt) == before
    assert not Path(plan["destination"]).exists()


def test_unreadable_project_is_only_preserved_and_links_are_refused(damaged):
    _, receipt = damaged
    (receipt / "project/project.json").write_text("{")
    offer = recovery.describe(receipt)
    assert not offer["can_recover"] and offer["can_quarantine"]
    before = files(receipt)
    with pytest.raises(InputError):
        recovery.resolve(receipt, offer["context_sha256"], "recover", "prepared")
    assert files(receipt) == before
    (receipt / "linked").symlink_to(receipt / "project")
    with pytest.raises(InputError):
        recovery.describe(receipt)
