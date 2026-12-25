import hashlib
import json
from pathlib import Path
import zipfile

import pytest

from oxypanel import projects, project_backup as backup
from oxypanel.cli import main
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError
from test_variant_study import prepared, runner
from oxypanel import variant_study, variant_identity


def rewrite(source, target, change):
    with zipfile.ZipFile(source) as archive:
        files = {item.filename: archive.read(item) for item in archive.infolist()}
    change(files)
    with zipfile.ZipFile(target, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)


def test_roundtrip_keeps_all_files_and_reopens_without_original(tmp_path):
    root = prepared(tmp_path / "original")
    created = variant_study.create_from_project(root, 1, "aster", "run", [1, 3])
    key = created["variant_study_id"]
    variant_study.launch_from_project(root, key, runner=runner(lambda case, seen: None))
    variant_identity.edit(root, key, 0, {"name": "Avant mise à jour", "variants": {"1": "Fine", "2": "Épaisse"}})
    (root / "editing-drafts").mkdir(exist_ok=True)
    (root / "editing-drafts" / "unknown-format.json").write_text('{"schema_version":99}')
    (root / "user-note.txt").write_text("Information conservée")
    expected = {
        str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file() and p.name not in backup.LOCKS
    }
    archive = tmp_path / "project.acier.zip"
    result = dispatch({"operation": "backup_project", "path": str(root), "destination": str(archive)})
    assert result["verified"] and result["files"] == len(expected)
    root.rename(root.with_name("source-unavailable"))
    destination = tmp_path / "another-installation" / "restored"
    result = dispatch({"operation": "restore_project", "archive": str(archive), "destination": str(destination)})
    assert result["verified"]
    actual = {str(p.relative_to(destination)): p.read_bytes() for p in destination.rglob("*") if p.is_file()}
    for name, data in expected.items():
        if name not in ("project.json", "project.previous.json"):
            assert actual[name] == data
    preserved = Path(result["preserved_directory"])
    for name in ("project.json", "project.previous.json"):
        if name in expected:
            assert (preserved / name).read_bytes() == expected[name]
    original_project = json.loads(expected["project.json"])
    current_project = projects.load(destination)[1]
    assert {k: v for k, v in current_project.items() if k not in ("review_journal", "updated_utc", "restoration")} == {
        k: v for k, v in original_project.items() if k not in ("review_journal", "updated_utc", "restoration")
    }
    assert result["review_status"] == "revalidation_required"
    assert result["review_epochs"] == {k: v + 1 for k, v in original_project["review_journal"]["epochs"].items()}
    shown = projects.snapshot(destination)
    assert shown["variant_studies"][0]["name"] == "Avant mise à jour"
    assert shown["variant_studies"][0]["variants_verified"] == 2
    assert shown["panels"][0]["metrics"]["mass_kg"] > 0
    assert main(["project-backup-inspect", "--archive", str(archive)]) == 0


def test_existing_destinations_and_source_project_are_not_overwritten(tmp_path):
    root = prepared(tmp_path / "source")
    archive = tmp_path / "saved.zip"
    backup.backup_project(root, archive)
    before = archive.read_bytes()
    with pytest.raises(InputError, match="existe"):
        backup.backup_project(root, archive)
    assert archive.read_bytes() == before
    with pytest.raises(InputError, match="déjà"):
        backup.restore_project(archive, root)
    with pytest.raises(InputError, match="hors"):
        backup.backup_project(root, root / "inside.zip")


@pytest.mark.parametrize("mutation", ["missing", "changed", "extra", "traversal", "future", "size"])
def test_incomplete_or_modified_archives_rejected_before_restore(tmp_path, mutation):
    root = prepared(tmp_path / "source")
    archive = tmp_path / "saved.zip"
    backup.backup_project(root, archive)

    def change(files):
        if mutation == "missing":
            files.pop("project/project.json")
        if mutation == "changed":
            files["project/project.json"] = b"!" + files["project/project.json"][1:]
        if mutation == "extra":
            files["project/unlisted.txt"] = b"extra"
        if mutation == "traversal":
            files["project/../../outside.txt"] = b"bad"
        if mutation in ("future", "size"):
            meta = json.loads(files["backup.json"])
            if mutation == "future":
                meta["schema_version"] = 99
            else:
                meta["files"]["project/project.json"]["bytes"] += 1
            files["backup.json"] = json.dumps(meta).encode()

    malformed = tmp_path / "bad.zip"
    rewrite(archive, malformed, change)
    with pytest.raises(InputError):
        backup.restore_project(malformed, tmp_path / "restored")
    assert not (tmp_path / "restored").exists()
    assert not list(tmp_path.glob(".restoring-*"))
    assert not (tmp_path / "outside.txt").exists()


def test_symlinks_and_duplicate_zip_entries_rejected(tmp_path):
    root = prepared(tmp_path / "source")
    (root / "link").symlink_to(tmp_path / "source" / "motif.svg")
    with pytest.raises(InputError, match="symbolique"):
        backup.backup_project(root, tmp_path / "bad.zip")
    (root / "link").unlink()
    archive = tmp_path / "saved.zip"
    backup.backup_project(root, archive)
    with zipfile.ZipFile(archive, "a") as z:
        with pytest.warns(UserWarning):
            z.writestr("project/project.json", b"duplicate")
    with pytest.raises(InputError, match="dupliqué"):
        backup.inspect_backup(archive)


def test_limits_and_failed_publication_preserve_previous_files(tmp_path, monkeypatch):
    root = prepared(tmp_path / "source")
    with monkeypatch.context() as limited:
        limited.setattr(backup, "MAX_FILES", 1)
        with pytest.raises(InputError, match="volumineux"):
            backup.backup_project(root, tmp_path / "limited.zip")
    destination = tmp_path / "saved.zip"

    def race(source, target):
        Path(target).write_bytes(b"other writer")
        raise FileExistsError("concurrent destination")

    monkeypatch.setattr(backup.os, "link", race)
    with pytest.raises(InputError, match="interrompue"):
        backup.backup_project(root, destination)
    assert destination.read_bytes() == b"other writer"
    assert list(tmp_path.glob(".*.partial"))


def test_future_project_kept_in_staging_never_opened_automatically(tmp_path):
    root = prepared(tmp_path / "source")
    archive = tmp_path / "saved.zip"
    backup.backup_project(root, archive)

    def change(files):
        project = json.loads(files["project/project.json"])
        project["schema_version"] = 99
        value = json.dumps(project).encode()
        files["project/project.json"] = value
        meta = json.loads(files["backup.json"])
        meta["files"]["project/project.json"] = {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}
        files["backup.json"] = json.dumps(meta).encode()

    future = tmp_path / "future.zip"
    rewrite(archive, future, change)
    with pytest.raises(InputError, match="conservée"):
        backup.restore_project(future, tmp_path / "restored")
    assert not (tmp_path / "restored").exists()
    staged = list(tmp_path.glob(".restoring-*"))
    assert len(staged) == 1 and json.loads((staged[0] / "project.json").read_text())["schema_version"] == 99


def test_external_source_change_prevents_publication(tmp_path, monkeypatch):
    root = prepared(tmp_path / "source")
    note = root / "note.txt"
    note.write_text("before")

    def changed_version(name):
        note.write_text("after")
        return "0.1.0"

    monkeypatch.setattr(backup, "version", changed_version)
    with pytest.raises(InputError, match="changé pendant"):
        backup.backup_project(root, tmp_path / "saved.zip")
    assert not (tmp_path / "saved.zip").exists()
    assert note.read_text() == "after"
