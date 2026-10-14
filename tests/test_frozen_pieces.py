"""Frozen bytes in real disposable projects; approval fixtures are local API calls."""

from pathlib import Path
from copy import deepcopy
import hashlib
import json
import shutil
import pytest
from oxypanel import frozen_pieces as frozen, projects, dossier_inputs, dossier_review, review_journal as journal
from oxypanel import review_people, review_actions, cutting_package
from oxypanel.model import InputError, FutureSchema
from oxypanel.desktop_worker import dispatch
from oxypanel.worker_commands import run
from test_review_context import root as prepared_root
from test_dossier_review import accepted, prepare, examine_all, expected


@pytest.fixture
def root(tmp_path):
    return prepared_root.__wrapped__(tmp_path)


def ready(root):
    accepted(root)
    return frozen.preparation(root)


def freeze(root):
    p = ready(root)
    return frozen.freeze(root, p["revision"], p["approval_sha256"])


def folder(root, snapshot):
    return root / snapshot["project"]["frozen_pieces"][-1]["directory"]


def repack(folder, edit):
    manifest = json.loads((folder / "manifest.json").read_text())
    edit(manifest)
    (folder / "manifest.json").write_bytes(cutting_package.encoded(manifest))


def update_file(folder, name, edit):
    p = folder / name
    p.write_bytes(edit(p.read_bytes()))

    def changed(m):
        m["files"][name] = {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}

    repack(folder, changed)


def test_freeze_requires_both_current_reviews_and_stale_request_never_stages(root):
    before = (root / "project.json").read_bytes()
    p = frozen.preparation(root)
    assert p["state"] == "blocked" and p["approval_sha256"] is None
    with pytest.raises(InputError):
        frozen.freeze(root, projects.load(root)[1]["active_revision"], "0" * 64)
    assert (root / "project.json").read_bytes() == before and not (root / "frozen-pieces").exists()
    p = ready(root)
    with pytest.raises(InputError) as caught:
        frozen.freeze(root, p["revision"], "0" * 64)
    assert caught.value.code == "review_context_conflict"
    assert not (root / "frozen-pieces").exists()


def test_exact_bytes_and_re_reads_are_portable_and_freeze_does_not_revoke_reviews(root, tmp_path):
    snapshot = freeze(root)
    destination = folder(root, snapshot)
    root, project = projects.load(root)
    _, revision, _ = projects.active(root, project)
    assert snapshot["cutting_review"]["status"] == "accepted" and snapshot["dossier_review"]["status"] == "accepted"
    for panel in range(1, 4):
        for ext in ["svg", "dxf", "wkt"]:
            assert (destination / f"geometry/panel-{panel:02d}.{ext}").read_bytes() == (
                revision / f"panel-{panel:02d}.{ext}"
            ).read_bytes()
    copied = tmp_path / "portable"
    shutil.copytree(destination, copied)
    shown = dispatch({"operation": "inspect_frozen_pieces", "directory": str(copied)})
    assert shown["panels"] == 3 and shown["purpose"] == frozen.PURPOSE and not shown["authorizes_export"]
    manifest = json.loads((copied / "manifest.json").read_text())
    assert "manifest.json" not in manifest["files"]
    assert all(p["svg"]["passed"] and p["dxf"]["passed"] for p in manifest["rereads"])
    q = dossier_inputs.describe(root)
    v = deepcopy(q["inputs"])
    v["quantities"]["values"][0] = 7
    dossier_inputs.save(root, q["etag"], v)
    assert frozen.preparation(root)["state"] == "blocked"
    assert frozen.inspect(copied) == shown


@pytest.mark.parametrize("name", ["geometry/panel-01.svg", "geometry/panel-02.dxf", "inputs.json", "reviews.json"])
def test_changed_bytes_are_refused_even_after_inventory_is_rehashed(root, name):
    s = freeze(root)
    directory = folder(root, s)
    if name.endswith(".json"):
        update_file(directory, name, lambda b: cutting_package.encoded({**json.loads(b), "unexpected": "replacement"}))
    else:
        update_file(directory, name, lambda b: b + b"\nANNOTATION")
    # JSON extensions also cannot silently change the frozen input/evidence contract.
    with pytest.raises(InputError):
        frozen.inspect(directory)


@pytest.mark.parametrize("change", ["purpose", "kind", "future", "extra", "reread", "missing", "extra_file", "link"])
def test_future_unknown_and_incomplete_freezes_preserve_original_files(root, change, tmp_path):
    s = freeze(root)
    directory = folder(root, s)
    if change in ["purpose", "kind", "future", "extra", "reread"]:

        def edit(m):
            if change == "purpose":
                m["purpose"] = "future_purpose"
            if change == "kind":
                m["kind"] = "FuturePackage"
            if change == "future":
                m["schema_version"] = 2
            if change == "extra":
                m["approved_for_fabrication"] = True
            if change == "reread":
                m["rereads"][0]["svg"]["passed"] = False

        repack(directory, edit)
    elif change == "missing":
        (directory / "geometry/panel-01.svg").unlink()
    elif change == "extra_file":
        (directory / "annotations.svg").write_text("<svg/>")
    else:
        p = directory / "geometry/panel-01.svg"
        outside = tmp_path / "outside.svg"
        outside.write_bytes(p.read_bytes())
        p.unlink()
        p.symlink_to(outside)
    before = (root / "project.json").read_bytes()
    with pytest.raises((InputError, FutureSchema)):
        frozen.inspect(directory)
    with pytest.raises(InputError):
        projects.save(root, projects.load(root)[1])
    assert (root / "project.json").read_bytes() == before


def test_selected_secondary_policy_is_required_and_snapshot_bound(root):
    prepare(root)
    people = review_people.describe(projects.load(root)[1])
    review_people.update(root, people["etag"], {"action": "policy", "required": True})
    p = examine_all(root)
    dossier_review.accept(root, *expected(p))
    assert frozen.preparation(root)["state"] == "blocked"
    people = review_people.describe(projects.load(root)[1])
    s = review_people.update(root, people["etag"], {"action": "create", "name": "Second relecteur"})
    review = s["dossier_review"]
    review_actions.act(
        root, "dossier", "second_review", *expected(review), review["record_sha256"], s["review_people"]["etag"]
    )
    p = frozen.preparation(root)
    s = frozen.freeze(root, p["revision"], p["approval_sha256"])
    proof = json.loads((folder(root, s) / "reviews.json").read_text())
    assert proof["approval"]["dossier"]["second_review"]["declared_name"] == "Second relecteur"


def test_native_freeze_receipt_replays_without_a_second_directory(root):
    p = ready(root)
    snapshot = projects.snapshot(root)
    payload = {
        "operation": "freeze_workshop_pieces",
        "path": str(root),
        "expected_revision": p["revision"],
        "expected_approval_sha256": p["approval_sha256"],
    }
    first = run(payload, "owned-freeze", snapshot["journal_context_sha256"], dispatch)
    before = journal.inspect(root)
    assert run(payload, "owned-freeze", snapshot["journal_context_sha256"], dispatch) == first
    assert journal.inspect(root) == before and len(list((root / "frozen-pieces").iterdir())) == 1


@pytest.mark.parametrize("study", [False, True])
def test_selected_report_bytes_are_frozen_with_their_original_inventory(tmp_path, monkeypatch, study):
    from test_dossier_review import selected_report
    from test_project_comparison import calculate

    root = calculate(tmp_path, monkeypatch, study=study)
    prepare(root)
    selected_report(root)
    current = examine_all(root)
    dossier_review.accept(root, *expected(current))
    p = frozen.preparation(root)
    s = frozen.freeze(root, p["revision"], p["approval_sha256"])
    directory = folder(root, s)
    report = projects.load(root)[1]["history"][-1]
    name = "study.json" if study else "run.json"
    stored = directory / "reports" / report["id"] / "result" / name
    assert stored.read_bytes() == (root / report["directory"] / "result" / name).read_bytes()
    copied = tmp_path / "moved-frozen"
    shutil.copytree(directory, copied)
    assert frozen.inspect(copied)["panels"] == projects.load(root)[1]["settings"]["panels"]
    target = copied / "reports" / report["id"] / "result" / name
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(InputError):
        frozen.inspect(copied)


def test_live_file_replaced_after_capture_is_detected_without_a_reference(root, monkeypatch):
    p = ready(root)
    before = (root / "project.json").read_bytes()
    original = frozen.reread

    def swap(files, settings, panels):
        result = original(files, settings, panels)
        project = projects.load(root)[1]
        _, directory, _ = projects.active(root, project)
        (directory / "panel-01.svg").write_bytes(b"replaced after capture")
        return result

    monkeypatch.setattr(frozen, "reread", swap)
    with pytest.raises(InputError):
        frozen.freeze(root, p["revision"], p["approval_sha256"])
    assert (root / "project.json").read_bytes() == before and not (root / "frozen-pieces").exists()


@pytest.mark.parametrize("phase", ["frozen_pieces_staged", "published:project.json", "command_result_staged"])
def test_sigkill_never_repeats_freeze_and_preserves_staged_bytes(root, phase):
    import signal
    import subprocess
    import sys
    from oxypanel.worker_commands import resolve

    p = ready(root)
    snapshot = projects.snapshot(root)
    payload = {
        "operation": "freeze_workshop_pieces",
        "path": str(root),
        "expected_revision": p["revision"],
        "expected_approval_sha256": p["approval_sha256"],
    }
    code = """import json,os,signal,sys
from oxypanel import review_journal as journal
from oxypanel.desktop_worker import dispatch
from oxypanel.worker_commands import run
phase=sys.argv[1]
def hook(value):
    if value==phase:os.kill(os.getpid(),signal.SIGKILL)
journal._checkpoint=hook
run(json.loads(sys.argv[2]),"owned-killed-freeze",sys.argv[3],dispatch)
"""
    child = subprocess.run(
        [sys.executable, "-I", "-c", code, phase, json.dumps(payload), snapshot["journal_context_sha256"]],
        capture_output=True,
        timeout=30,
    )
    assert child.returncode == -signal.SIGKILL
    copies = list((root / "frozen-pieces").iterdir())
    assert len(copies) == 1
    preserved = {str(path.relative_to(copies[0])): path.read_bytes() for path in copies[0].rglob("*") if path.is_file()}
    with pytest.raises(InputError):
        run(payload, "owned-killed-freeze", snapshot["journal_context_sha256"], dispatch)
    if phase == "published:project.json":
        projects.resume_pending(root)
    if phase == "command_result_staged":
        resolve(root, "owned-killed-freeze", "finish")
    else:
        resolve(root, "owned-killed-freeze", "abandon")
    assert len(list((root / "frozen-pieces").iterdir())) == 1
    assert {
        str(path.relative_to(copies[0])): path.read_bytes() for path in copies[0].rglob("*") if path.is_file()
    } == preserved
    refs = projects.load(root)[1].get("frozen_pieces", [])
    assert len(refs) == (0 if phase == "frozen_pieces_staged" else 1)
    assert frozen.inspect(copies[0])["authorizes_export"] is False


@pytest.mark.parametrize("purpose", [None, "preindustrial_validated_by_user", "future_export_purpose"])
def test_review_quote_package_refuses_other_purposes(tmp_path, purpose):
    import zipfile
    from test_cutting_package import draft

    data = draft(tmp_path)
    target = tmp_path / "legacy.zip"
    cutting_package.export_package(data["path"], str(target), data["project"]["active_revision"])
    changed = tmp_path / "other.zip"
    with zipfile.ZipFile(target) as source, zipfile.ZipFile(changed, "w") as output:
        for name in source.namelist():
            value = source.read(name)
            if name == "manifest.json":
                value = cutting_package.encoded({**json.loads(value), "purpose": purpose})
            output.writestr(name, value)
    assert cutting_package.inspect_package(target)["schema_version"] == 1
    with pytest.raises(InputError):
        cutting_package.inspect_package(changed)


def test_backup_restores_frozen_bytes_but_not_current_approvals(root, tmp_path):
    from oxypanel.project_backup import backup_project, restore_project

    s = freeze(root)
    ref = s["project"]["frozen_pieces"][0]
    before = frozen.inspect(root / ref["directory"])
    archive = tmp_path / "frozen-backup.zip"
    backup_project(root, str(archive))
    restored = restore_project(str(archive), str(tmp_path / "restored-frozen"))
    copied = Path(restored["directory"])
    assert frozen.inspect(copied / ref["directory"]) == before
    assert frozen.preparation(copied)["state"] == "blocked"


def test_pinned_manifest_detects_a_replacement_even_with_self_consistent_file_hashes(root):
    s = freeze(root)
    ref = s["project"]["frozen_pieces"][0]
    directory = root / ref["directory"]
    repack(directory, lambda manifest: manifest.update(created_utc="2026-10-12T00:00:00+00:00"))
    assert frozen.inspect(directory)["manifest_sha256"] != ref["manifest_sha256"]
    with pytest.raises(InputError) as caught:
        dispatch(
            {
                "operation": "inspect_frozen_pieces",
                "directory": str(directory),
                "expected_manifest_sha256": ref["manifest_sha256"],
            }
        )
    assert caught.value.code == "review_context_conflict"
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        projects.save(root, projects.load(root)[1])
    assert (root / "project.json").read_bytes() == before
