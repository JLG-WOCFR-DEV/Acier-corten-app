import pytest
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

from oxypanel import releases
from oxypanel.model import InputError
from test_releases import release


def test_failed_current_switch_preserves_original_rollback(tmp_path, monkeypatch):
    previous, _ = release(tmp_path, 1)
    current, _ = release(tmp_path, 2)
    target, _ = release(tmp_path, 3)
    releases.activate(tmp_path, previous)
    releases.activate(tmp_path, current)
    pointer = releases._pointer

    def fail_current(prefix, name, identifier):
        if name == "current":
            raise OSError("simulated current rename failure")
        return pointer(prefix, name, identifier)

    monkeypatch.setattr(releases, "_pointer", fail_current)
    with pytest.raises(OSError):
        releases.activate(tmp_path, target)
    assert releases.selected(tmp_path) == current
    assert releases.selected(tmp_path, "previous") == previous


def terminate_activation(prefix, target, moment):
    # Kill a separate process at the commit boundary. No cleanup/finally code
    # runs in that process, and its advisory lock must be released by the OS.
    program = """
import os, signal, sys
from oxypanel import releases
pointer = releases._pointer
def interrupted(prefix, name, identifier):
    if name == 'current' and sys.argv[3] == 'before':
        os.kill(os.getpid(), signal.SIGKILL)
    pointer(prefix, name, identifier)
    if name == 'current' and sys.argv[3] == 'after':
        os.kill(os.getpid(), signal.SIGKILL)
releases._pointer = interrupted
releases.activate(sys.argv[1], sys.argv[2])
"""
    result = subprocess.run(
        [sys.executable, "-c", program, str(prefix), target, moment], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == -signal.SIGKILL, result.stderr


@pytest.mark.parametrize("moment", ["before", "after"])
@pytest.mark.parametrize("first_install", [False, True])
def test_process_killed_at_commit_boundary_can_recover(tmp_path, moment, first_install):
    previous = current = None
    if not first_install:
        previous, _ = release(tmp_path, 1)
        current, _ = release(tmp_path, 2)
        releases.activate(tmp_path, previous)
        releases.activate(tmp_path, current)
    target, _ = release(tmp_path, 3)
    project = tmp_path / "projects/panneau.json"
    project.parent.mkdir()
    project.write_bytes(b"untouched user project")
    before = {str(p.relative_to(tmp_path)): p.read_bytes() for p in (tmp_path / "releases").rglob("*") if p.is_file()}
    terminate_activation(tmp_path, target, moment)
    assert (tmp_path / releases.PENDING).is_file()
    listed = releases.listing(tmp_path)
    assert listed["pending_activation"]["target"] == target
    assert (tmp_path / releases.PENDING).exists()  # Listing is read-only.
    result = releases.recover(tmp_path)
    assert result["current"] == (current if moment == "before" else target)
    assert result["previous"] == (previous if moment == "before" else current)
    assert result["recovery"]["outcome"] == ("rolled_back" if moment == "before" else "committed")
    assert releases.recover(tmp_path)["recovery"] is None
    assert not (tmp_path / releases.PENDING).exists()
    after = {str(p.relative_to(tmp_path)): p.read_bytes() for p in (tmp_path / "releases").rglob("*") if p.is_file()}
    assert before == after
    assert project.read_bytes() == b"untouched user project"
    if previous and moment == "before":
        assert releases.activate(tmp_path)["current"] == previous


def test_next_activation_recovers_the_interrupted_switch(tmp_path):
    previous, _ = release(tmp_path, 1)
    current, _ = release(tmp_path, 2)
    target, _ = release(tmp_path, 3)
    releases.activate(tmp_path, previous)
    releases.activate(tmp_path, current)
    terminate_activation(tmp_path, target, "before")
    result = releases.activate(tmp_path, target)
    assert result["current"] == target and result["previous"] == current
    assert result["recovery"]["outcome"] == "rolled_back"


def test_cleanup_failure_does_not_claim_committed_activation_failed(tmp_path, monkeypatch):
    current, _ = release(tmp_path, 1)
    target, _ = release(tmp_path, 2)
    releases.activate(tmp_path, current)
    unlink = Path.unlink

    def fail_journal_cleanup(path, *args, **kwargs):
        if path.name == releases.PENDING:
            raise OSError("cleanup denied")
        return unlink(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", fail_journal_cleanup)
        result = releases.activate(tmp_path, target)
    assert result["current"] == target
    assert result["warning"]
    assert releases.recover(tmp_path)["recovery"]["outcome"] == "committed"


@pytest.mark.parametrize("fault", ["truncated", "outside", "current_changed", "previous_changed"])
def test_unknown_recovery_state_is_preserved(tmp_path, fault):
    old, _ = release(tmp_path, 1)
    current, _ = release(tmp_path, 2)
    target, _ = release(tmp_path, 3)
    other, _ = release(tmp_path, 4)
    releases.activate(tmp_path, old)
    releases.activate(tmp_path, current)
    terminate_activation(tmp_path, target, "before")
    journal = tmp_path / releases.PENDING
    if fault == "truncated":
        journal.write_text("{")
    elif fault == "outside":
        data = json.loads(journal.read_text())
        data["previous"] = "../../outside"
        journal.write_text(json.dumps(data))
    elif fault == "current_changed":
        releases._pointer(tmp_path, "current", other)
    else:
        releases._pointer(tmp_path, "previous", other)
    before = (os.readlink(tmp_path / "current"), os.readlink(tmp_path / "previous"), journal.read_bytes())
    with pytest.raises((InputError, ValueError)):
        releases.recover(tmp_path)
    assert before == (os.readlink(tmp_path / "current"), os.readlink(tmp_path / "previous"), journal.read_bytes())


def test_dangling_launcher_link_is_refused_before_install(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    prefix = tmp_path / "prefix"
    (prefix / "bin").mkdir(parents=True)
    outside = tmp_path / "outside"
    (prefix / "bin/acier-corten").symlink_to(outside)

    def must_not_install(*args, **kwargs):
        pytest.fail("installer reached for an unknown launcher")

    monkeypatch.setattr(releases, "install_pilot", must_not_install)
    with pytest.raises(InputError, match="Lanceur existant inconnu"):
        releases.install(source, prefix)
    assert (prefix / "bin/acier-corten").is_symlink()
    assert not outside.exists()


def test_foreign_previous_file_is_never_overwritten(tmp_path):
    current, _ = release(tmp_path, 1)
    target, _ = release(tmp_path, 2)
    releases.activate(tmp_path, current)
    (tmp_path / "previous").write_text("keep this file")
    with pytest.raises(InputError, match="sélecteur"):
        releases.activate(tmp_path, target)
    assert releases.selected(tmp_path) == current
    assert (tmp_path / "previous").read_text() == "keep this file"
    assert not (tmp_path / releases.PENDING).exists()


def test_public_cli_recovers_and_reports_corrupted_journal(tmp_path):
    current, _ = release(tmp_path, 1)
    target, _ = release(tmp_path, 2)
    releases.activate(tmp_path, current)
    terminate_activation(tmp_path, target, "after")
    command = [sys.executable, "-m", "oxypanel.cli", "installation-recover", "--prefix", str(tmp_path)]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=10)
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout)["recovery"]["outcome"] == "committed"
    (tmp_path / releases.PENDING).write_text("{")
    refused = subprocess.run(command, capture_output=True, text=True, timeout=10)
    assert refused.returncode == 2
    assert json.loads(refused.stderr)["status"] == "rejected"
    assert releases.selected(tmp_path) == target


def test_recovery_in_another_process_respects_installation_lock(tmp_path):
    command = [sys.executable, "-m", "oxypanel.releases", "recover", "--prefix", str(tmp_path)]
    with releases.locked(tmp_path):
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
    assert result.returncode == 2
    assert "déjà en cours" in result.stderr
    assert releases.selected(tmp_path) is None
