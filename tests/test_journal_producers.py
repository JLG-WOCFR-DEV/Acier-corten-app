"""Domain producers publish metadata with their project binding, never approvals."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import signal
import subprocess
import sys

import pytest

from oxypanel import projects, project_backup, review_journal, workshop_profile
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import file_digest, read_json
from oxypanel.model import InputError
from oxypanel.review_context import cutting_context


@pytest.fixture
def root(tmp_path):
    source = tmp_path / "source.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    root = tmp_path / "project"
    projects.new_project(root, source, {"panel_width_mm": 100, "panel_height_mm": 200})
    projects.analyze_project(root)
    return root


def test_archive_restore_keeps_same_content_but_revokes_both_contexts(root, tmp_path):
    context = cutting_context(root)
    before = review_journal.inspect(root)
    original = (root / "project.json").read_bytes()
    previous = (root / "project.previous.json").read_bytes()
    journal_files = {
        str(p.relative_to(root)): p.read_bytes() for p in (root / "review-journal").rglob("*") if p.is_file()
    }
    archive = tmp_path / "saved.zip"
    project_backup.backup_project(root, archive)
    restored = tmp_path / "restored"
    result = project_backup.restore_project(archive, restored)
    assert cutting_context(restored) == context
    after = review_journal.inspect(restored)
    assert after["state"] == "current" and after["authorizes_export"] is False
    assert after["epochs"] == {k: v + 1 for k, v in before["epochs"].items()}
    assert after["journal_id"] == before["journal_id"] and after["head_sha256"] != before["head_sha256"]
    preserved = Path(result["preserved_directory"])
    assert (preserved / "project.json").read_bytes() == original
    assert (preserved / "project.previous.json").read_bytes() == previous
    assert all((restored / name).read_bytes() == data for name, data in journal_files.items())
    assert (root / "project.json").read_bytes() == original
    assert result["review_status"] == "revalidation_required"


def test_legacy_archive_receives_first_binding_and_preserves_original_bytes(root, tmp_path):
    _, project = projects.load(root)
    project.pop("review_journal")
    shutil.rmtree(root / "review-journal")
    (root / "project.json").write_text(json.dumps(project))
    before = (root / "project.json").read_bytes()
    archive = tmp_path / "legacy.zip"
    project_backup.backup_project(root, archive)
    result = project_backup.restore_project(archive, tmp_path / "restored")
    assert review_journal.inspect(tmp_path / "restored")["epochs"] == {"cutting": 1, "dossier": 1}
    assert (Path(result["preserved_directory"]) / "project.json").read_bytes() == before


def test_repeated_archive_restore_keeps_previous_preservation_and_advances_epochs(root, tmp_path):
    first = tmp_path / "first.zip"
    project_backup.backup_project(root, first)
    one = tmp_path / "one"
    receipt = project_backup.restore_project(first, one)
    preserved = Path(receipt["preserved_directory"])
    original = (preserved / "project.json").read_bytes()
    second = tmp_path / "second.zip"
    project_backup.backup_project(one, second)
    two = tmp_path / "two"
    result = project_backup.restore_project(second, two)
    assert (two / preserved.relative_to(one) / "project.json").read_bytes() == original
    assert result["review_epochs"] == {k: v + 1 for k, v in receipt["review_epochs"].items()}


def test_archive_with_pending_intent_is_preserved_without_implicit_replay(root, tmp_path, monkeypatch):
    def stop(phase):
        if phase == "intent":
            raise RuntimeError("test interruption")

    with monkeypatch.context() as interrupted:
        interrupted.setattr(review_journal, "_checkpoint", stop)
        _, project = projects.load(root)
        project["name"] = "Unpublished name"
        with pytest.raises(RuntimeError):
            projects.save(root, project)
    archive = tmp_path / "pending.zip"
    project_backup.backup_project(root, archive)
    before = file_digest(archive)
    destination = tmp_path / "restored"
    with pytest.raises(InputError, match="écriture à reprendre"):
        project_backup.restore_project(archive, destination)
    assert not destination.exists() and file_digest(archive) == before
    copies = list(tmp_path.glob(".restoring-*"))
    assert len(copies) == 1 and review_journal.inspect(copies[0])["state"] == "pending"


@pytest.mark.parametrize("phase", ["published:workshop-profile.json", "published:project.json"])
def test_workshop_sigkill_requires_resume_and_publishes_one_dossier_change(root, phase):
    before = review_journal.inspect(root)
    geometry = cutting_context(root)
    code = """
import os,signal,sys
from oxypanel import workshop_profile,review_journal
root,phase=sys.argv[1:]
def stop(current):
    if current==phase:os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
current=workshop_profile.load(root)
current['profile']['rules']['finish']['value']='Brut'
workshop_profile.save(root,current['etag'],current['profile'])
"""
    child = subprocess.run([sys.executable, "-I", "-c", code, str(root), phase], capture_output=True, timeout=20)
    assert child.returncode == -signal.SIGKILL and not child.stdout
    assert review_journal.inspect(root)["state"] == "pending"
    assert workshop_profile.load(root)["profile"]["rules"]["finish"]["value"] == "Brut"
    projects.resume_pending(root)
    after = review_journal.inspect(root)
    assert after["state"] == "current"
    assert after["epochs"] == {"cutting": before["epochs"]["cutting"], "dossier": before["epochs"]["dossier"] + 1}
    assert cutting_context(root) == geometry


def test_workshop_worker_returns_current_snapshot_and_does_not_infer_confirmation(root):
    before = projects.snapshot(root)
    current = workshop_profile.load(root)
    profile = deepcopy(current["profile"])
    profile["rules"]["finish"]["value"] = "Brut"
    reply = dispatch(
        {"operation": "save_workshop_profile", "path": str(root), "expected": current["etag"], "profile": profile}
    )
    assert reply["status"] == "provisional" and reply["confirmed_count"] == 0
    snapshot = reply["project_snapshot"]
    assert snapshot == projects.snapshot(root)
    assert snapshot["project"]["updated_utc"] != before["project"]["updated_utc"]
    assert snapshot["project"]["settings"] == before["project"]["settings"]
    assert snapshot["project"]["mechanical"] == before["project"]["mechanical"]
    assert read_json(root / "workshop-profile.json") == reply["profile"]
