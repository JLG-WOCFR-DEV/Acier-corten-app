"""Real export preparations and process interruption, on owned disposable projects."""

from copy import deepcopy
import json
from pathlib import Path
import signal
import subprocess
import sys
import time
import pytest
from oxypanel import workshop_exports as exports, projects, review_journal as journal
from oxypanel import worker_commands, dossier_inputs
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import digest, file_digest
from oxypanel.model import InputError
from test_frozen_pieces import root as root, freeze


def preparation(root):
    snapshot = freeze(root)
    ref = snapshot["project"]["frozen_pieces"][-1]
    return {
        "operation": "prepare_workshop_export",
        "path": str(root),
        "frozen_id": ref["id"],
        "expected_manifest_sha256": ref["manifest_sha256"],
    }


def frame(root, payload, identifier):
    return {
        "protocol_version": 1,
        "request_id": identifier,
        "expected_context": journal.inspect(root)["state_sha256"],
        "payload": payload,
    }


def native(request, phase=None):
    if phase is None:
        command = [sys.executable, "-I", "-m", "oxypanel.desktop_worker"]
    else:
        command = [
            sys.executable,
            "-I",
            "-c",
            """
import os,signal,sys
from oxypanel import desktop_worker,review_journal
phase=sys.argv[1]
def stop(current):
 if current==phase:os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
raise SystemExit(desktop_worker.main())
""",
            phase,
        ]
    result = subprocess.run(command, input=json.dumps(request), text=True, capture_output=True, timeout=60)
    lines = [json.loads(line) for line in result.stdout.splitlines()]
    return result, lines[-1]["data"] if lines else None


def first(snapshot):
    return snapshot["workshop_exports"]["entries"][0]


def test_prepare_publish_and_duplicate_native_receipts_keep_reviews_and_exact_zip(root, tmp_path):
    request = frame(root, preparation(root), "prepare-owned")
    process, snapshot = native(request)
    assert process.returncode == 0, process.stderr
    row = first(snapshot)
    assert row["state"] == "prepared" and row["current"]
    assert snapshot["cutting_review"]["status"] == snapshot["dossier_review"]["status"] == "accepted"
    before = journal.inspect(root)
    repeated, again = native(request)
    assert repeated.returncode == 0 and again == snapshot and journal.inspect(root) == before
    destination = tmp_path / "published.zip"
    publish = frame(
        root,
        {
            "operation": "publish_workshop_export",
            "path": str(root),
            "export_id": row["id"],
            "expected_record_sha256": row["record_sha256"],
            "destination": str(destination),
        },
        "publish-owned",
    )
    process, published = native(publish)
    assert process.returncode == 0, process.stderr
    assert first(published)["state"] == "published" and first(published)["current"]
    assert file_digest(destination) == row["archive_sha256"]
    history = journal.inspect(root)
    repeated, again = native(publish)
    assert repeated.returncode == 0 and again == published and journal.inspect(root) == history
    assert not list(tmp_path.glob(".acier-export-*"))


@pytest.mark.parametrize(
    "phase,can_finish",
    [
        ("workshop_preparation_registered", False),
        ("workshop_archive_staged", True),
        ("workshop_preparation_committed", True),
    ],
)
def test_sigkill_preparation_is_explicitly_finished_from_existing_bytes_without_rebuilding(
    root, phase, can_finish, monkeypatch
):
    request = frame(root, preparation(root), "crash-prepare")
    process, _ = native(request, phase)
    assert process.returncode == -signal.SIGKILL, process.stderr
    state = journal.inspect(root)
    assert state["pending_command"]["can_finish"] == can_finish
    process, error = native(request)
    assert process.returncode == 2 and error["code"] == "review_journal_pending"
    monkeypatch.setattr(
        exports.package_module(), "export", lambda *a: pytest.fail("An interrupted ZIP must not be regenerated")
    )
    if can_finish:
        result = worker_commands.resolve(root, "crash-prepare", "finish")
        assert first(result)["state"] == "prepared" and first(result)["current"]
        assert result["pending_command"] is None
    else:
        with pytest.raises(InputError):
            worker_commands.resolve(root, "crash-prepare", "finish")
        worker_commands.resolve(root, "crash-prepare", "abandon")
        project = projects.load(root)[1]
        row = project["workshop_exports"][0]
        result = exports.cancel(root, row["id"], digest(row))
        assert first(result)["state"] == "cancelled" and not first(result)["current"]


@pytest.mark.parametrize(
    "phase,can_finish",
    [
        ("workshop_publication_registered", False),
        ("workshop_external_staged", True),
        ("workshop_external_published", True),
        ("workshop_export_committed", True),
        ("workshop_recovery_result_staged", True),
    ],
)
def test_sigkill_publication_retains_owned_proof_and_never_claims_an_uncertain_file(root, tmp_path, phase, can_finish):
    payload = preparation(root)
    snapshot = dispatch(payload)
    row = first(snapshot)
    destination = tmp_path / "result.zip"
    request = frame(
        root,
        {
            "operation": "publish_workshop_export",
            "path": str(root),
            "export_id": row["id"],
            "expected_record_sha256": row["record_sha256"],
            "destination": str(destination),
        },
        "crash-publish",
    )
    if phase == "workshop_recovery_result_staged":
        result, _ = native(request, "workshop_external_published")
        assert result.returncode == -signal.SIGKILL
        program = """
import os,signal,sys
from oxypanel import worker_commands,review_journal
def stop(phase):
 if phase=='workshop_recovery_result_staged':os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
worker_commands.resolve(sys.argv[1],'crash-publish','finish')
"""
        result = subprocess.run(
            [sys.executable, "-I", "-c", program, str(root)], capture_output=True, text=True, timeout=60
        )
    else:
        result, _ = native(request, phase)
    assert result.returncode == -signal.SIGKILL, result.stderr
    state = journal.inspect(root)
    assert state["pending_command"]["can_finish"] == can_finish
    if phase != "workshop_export_committed" and phase != "workshop_recovery_result_staged":
        assert not first(projects.snapshot(root))["current"]
    if can_finish:
        response = worker_commands.resolve(root, "crash-publish", "finish")
        assert first(response)["state"] == "published" and first(response)["current"]
        assert file_digest(destination) == row["archive_sha256"]
    else:
        worker_commands.resolve(root, "crash-publish", "abandon")
        assert not first(projects.snapshot(root))["current"]


def test_changed_quantity_and_cancelled_preparation_never_become_current(root):
    snapshot = dispatch(preparation(root))
    row = first(snapshot)
    current = dossier_inputs.describe(root)
    value = deepcopy(current["inputs"])
    value["quantities"]["values"][0] = 7
    dossier_inputs.save(root, current["etag"], value)
    assert not first(projects.snapshot(root))["current"]
    with pytest.raises(InputError):
        exports.publish(root, row["id"], row["record_sha256"], str(root.parent / "stale.zip"))
    project = projects.load(root)[1]
    record = project["workshop_exports"][0]
    result = exports.cancel(root, record["id"], digest(record))
    assert first(result)["state"] == "cancelled" and not first(result)["current"]


def test_existing_destination_and_racing_identical_zip_are_preserved_without_adoption(root, tmp_path, monkeypatch):
    row = first(dispatch(preparation(root)))
    destination = tmp_path / "other.zip"
    destination.write_bytes(b"other file")
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        exports.publish(root, row["id"], row["record_sha256"], str(destination))
    assert destination.read_bytes() == b"other file" and (root / "project.json").read_bytes() == before
    target = tmp_path / "race.zip"
    link = exports.os.link

    def race(source, dest):
        if Path(dest) == target:
            target.write_bytes(Path(source).read_bytes())
            raise FileExistsError("other publisher")
        return link(source, dest)

    monkeypatch.setattr(exports.os, "link", race)
    with pytest.raises(InputError):
        exports.publish(root, row["id"], row["record_sha256"], str(target))
    saved = projects.load(root)[1]["workshop_exports"][0]
    assert not exports.publication_proof(saved) and not first(projects.snapshot(root))["current"]
    assert target.exists() and file_digest(target) == row["archive_sha256"]


def test_corrupt_staging_can_be_preserved_by_cancellation_but_not_published(root):
    snapshot = dispatch(preparation(root))
    record = snapshot["project"]["workshop_exports"][0]
    exports.archive_path(root, record).write_bytes(b"broken archive")
    assert not first(projects.snapshot(root))["current"]
    with pytest.raises(InputError):
        exports.publish(root, record["id"], digest(record), str(root.parent / "broken.zip"))
    response = exports.cancel(root, record["id"], digest(record))
    assert first(response)["state"] == "cancelled"
    assert exports.archive_path(root, record).read_bytes() == b"broken archive"


def test_external_source_replacement_is_never_reported_as_current(root):
    snapshot = dispatch(preparation(root))
    source = projects.local_file(root, snapshot["project"]["source"]["path"])
    source.write_bytes(source.read_bytes() + b" changed")
    with pytest.raises(InputError, match="Source du projet modifiée"):
        exports.describe(root)
    shown = exports.describe(root, snapshot["project"])
    assert not shown["entries"][0]["current"] and shown["entries"][0]["issue"]


def test_output_symlink_is_preserved_and_cancellation_keeps_the_prepared_zip(root, tmp_path):
    snapshot = dispatch(preparation(root))
    row = first(snapshot)
    link = tmp_path / "linked.zip"
    link.symlink_to(tmp_path / "absent.zip")
    with pytest.raises(InputError):
        exports.publish(root, row["id"], row["record_sha256"], str(link))
    assert link.is_symlink() and not link.exists()
    record = snapshot["project"]["workshop_exports"][0]
    archive = exports.archive_path(root, record)
    before = archive.read_bytes()
    result = exports.cancel(root, row["id"], row["record_sha256"])
    assert first(result)["state"] == "cancelled" and not first(result)["current"]
    assert archive.read_bytes() == before


def test_two_simultaneous_exports_keep_one_writer_and_do_not_share_a_publication(root, tmp_path):
    payload = preparation(root)
    a = dispatch(payload)
    b = dispatch(payload)
    first_row, last_row = b["workshop_exports"]["entries"]
    assert first(a)["id"] == first_row["id"] and first_row["id"] != last_row["id"]

    def publication(row, path, identifier):
        return frame(
            root,
            {
                "operation": "publish_workshop_export",
                "path": str(root),
                "export_id": row["id"],
                "expected_record_sha256": row["record_sha256"],
                "destination": str(path),
            },
            identifier,
        )

    request = publication(first_row, tmp_path / "first.zip", "first-publisher")
    competing = publication(last_row, tmp_path / "second.zip", "second-publisher")
    ready = tmp_path / "writer-ready"
    program = """
import os,signal,sys
from pathlib import Path
from oxypanel import desktop_worker,review_journal
def stop(phase):
 if phase=='workshop_external_staged':
  Path(sys.argv[1]).write_text('ready')
  os.kill(os.getpid(),signal.SIGSTOP)
review_journal._checkpoint=stop
raise SystemExit(desktop_worker.main())
"""
    proc = subprocess.Popen(
        [sys.executable, "-I", "-c", program, str(ready)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        proc.stdin.write(json.dumps(request))
        proc.stdin.close()
        proc.stdin = None
        deadline = time.monotonic() + 30
        while not ready.exists() and proc.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        assert ready.exists()
        result, error = native(competing)
        assert result.returncode == 2 and error["code"] == "project_busy"
        assert not (tmp_path / "second.zip").exists()
        proc.send_signal(signal.SIGCONT)
        stdout, stderr = proc.communicate(timeout=30)
        assert proc.returncode == 0, stderr
        shown = json.loads(stdout.splitlines()[-1])["data"]
        assert shown["workshop_exports"]["entries"][0]["state"] == "published"
        assert shown["workshop_exports"]["entries"][1]["state"] == "prepared"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.communicate()


def test_backup_restore_keeps_staged_zip_but_not_its_current_approval(root, tmp_path):
    from oxypanel.project_backup import backup_project, restore_project

    snapshot = dispatch(preparation(root))
    record = snapshot["project"]["workshop_exports"][0]
    original = exports.archive_path(root, record).read_bytes()
    backup = backup_project(root, str(tmp_path / "backup.zip"))
    restored = restore_project(backup["archive"], str(tmp_path / "restored"))
    moved = Path(restored["directory"])
    assert exports.archive_path(moved, record).read_bytes() == original
    assert not exports.describe(moved)["entries"][0]["current"]


@pytest.mark.parametrize("phase", ["intent", "published:project.json"])
def test_publication_journal_is_resumed_before_an_export_command_can_be_abandoned(root, tmp_path, phase):
    snapshot = dispatch(preparation(root))
    row = first(snapshot)
    payload = {
        "operation": "publish_workshop_export",
        "path": str(root),
        "export_id": row["id"],
        "expected_record_sha256": row["record_sha256"],
        "destination": str(tmp_path / "never-published.zip"),
    }
    result, _ = native(frame(root, payload, "journal-boundary"), phase)
    assert result.returncode == -signal.SIGKILL
    assert journal.inspect(root)["state"] == "pending"
    journal.resume(root)
    assert not journal.inspect(root)["pending_command"]["can_finish"]
    worker_commands.resolve(root, "journal-boundary", "abandon")
    assert not first(projects.snapshot(root))["current"]
    assert not (tmp_path / "never-published.zip").exists()
