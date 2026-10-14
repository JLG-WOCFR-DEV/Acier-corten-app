"""Real native receipts and process interruption; numerical results are fixtures."""

from copy import deepcopy
import json
from pathlib import Path
import signal
import subprocess
import sys

import pytest

from oxypanel import review_journal as journal, variant_study as studies, variant_identity, worker_commands
from oxypanel.mechanical_case import read_json
from oxypanel.model import InputError
from test_variant_study import prepared, runner
from test_worker_commands import call, frame


def create(root):
    result = studies.create_from_project(root, 1, "aster", "run", [1, 3])
    return result["variant_study_id"]


def test_initial_study_and_identity_are_one_publication_and_native_replays(tmp_path):
    root = prepared(tmp_path)
    saved = (root / "project.json").read_bytes()
    before = journal.inspect(root)
    request = frame(root, "create_variant_study", panel=1, solver="aster", mode="run", thicknesses=[1, 3])
    result, original = call(request)
    assert result.returncode == 0, result.stderr
    history = journal._history(root)
    publication = next(record for record in history["requests"].values() if record["intent"]["action"] == "aux_intent")
    from oxypanel.review_auxiliary import _manifest

    plan, _ = _manifest(root, publication["intent"])
    assert len(plan["files"]) == 2
    assert plan["origin"]["operation"] == "create_variant_study"
    assert (root / "project.json").read_bytes() == saved
    assert journal.inspect(root)["state_sha256"] == before["state_sha256"]
    result, repeated = call(request)
    assert result.returncode == 0 and repeated == original
    assert len(list((root / "variant-studies").glob("variant-study-*"))) == 1
    key = original["variant_study_id"]
    source = {
        str(p.relative_to(root)): p.read_bytes()
        for p in (root / "variant-studies" / key).rglob("*")
        if p.is_file() and not p.name.endswith(".lock")
    }
    request = frame(root, "duplicate_variant_study", identifier="copy-study", study=key)
    result, copied = call(request)
    assert result.returncode == 0, result.stderr
    assert copied["variant_study_id"] != key
    result, repeated = call(request)
    assert result.returncode == 0 and repeated == copied
    assert len(list((root / "variant-studies").glob("variant-study-*"))) == 2
    assert all((root / name).read_bytes() == content for name, content in source.items())


@pytest.mark.parametrize("operation", ["create_variant_study", "duplicate_variant_study"])
@pytest.mark.parametrize("phase", ["aux_intent", "first_pointer", "aux_published", "aux_committed"])
def test_sigkill_creation_and_duplication_resume_without_domain_rerun(tmp_path, operation, phase):
    root = prepared(tmp_path)
    fields = (
        {"panel": 1, "solver": "aster", "mode": "run", "thicknesses": [1, 3]}
        if operation == "create_variant_study"
        else {"study": create(root)}
    )
    saved = (root / "project.json").read_bytes()
    before = journal.inspect(root)
    request = frame(root, operation, **fields)
    program = """
import os,signal,sys
from oxypanel import desktop_worker,review_journal
phase=sys.argv[1]
def stop(current):
    if current==phase or phase=='first_pointer' and current.startswith('aux_published:variant-studies/') and current.endswith('/study.json'):
        os.kill(os.getpid(),signal.SIGKILL)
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
    assert (root / "project.json").read_bytes() == saved
    assert journal.inspect(root)["epochs"] == before["epochs"]
    interrupted = journal.inspect(root)
    result, error = call(request)
    assert result.returncode == 2 and error["code"] == "review_journal_pending"
    assert journal.inspect(root) == interrupted
    if phase != "aux_committed":
        journal.resume(root)
    latest = next(event for event in reversed(journal._history(root)["events"]) if event["action"] == "aux_intent")
    from oxypanel.review_auxiliary import _manifest

    plan, _ = _manifest(root, latest)
    key = Path(next(iter(plan["files"]))).parent.name
    folder = root / "variant-studies" / key
    assert (folder / "study.json").is_file() and (folder / "identity.json").is_file()
    assert read_json(folder / "study.json")["execution_status"] == "created"
    preserved = (folder / "study.json").read_bytes()
    worker_commands.resolve(root, "command-one", "abandon")
    assert (folder / "study.json").read_bytes() == preserved
    result, error = call(request)
    assert result.returncode == 2 and error["code"] == "review_request_conflict"
    assert journal.inspect(root)["state"] == "current"


def test_result_publications_preserve_project_and_recovery_never_runs_completed_variant(tmp_path):
    root = prepared(tmp_path)
    key = create(root)
    saved = (root / "project.json").read_bytes()
    before = journal.inspect(root)
    program = """
import os,signal,sys
sys.path.insert(0,sys.argv[1])
from test_variant_study import runner
from oxypanel import variant_study,review_journal
root,key=sys.argv[2:]
count=0
def stop(phase):
    global count
    if phase=='aux_intent':
        count+=1
        if count==4:os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
variant_study.launch_from_project(root,key,runner=runner(lambda case,seen:None))
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", program, str(Path(__file__).parent), str(root), key],
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == -signal.SIGKILL, result.stderr
    folder = root / "variant-studies" / key
    proof = folder / "variants/01/attempt-1/result/run.json"
    content = proof.read_bytes()
    assert journal.inspect(root)["state"] == "pending"
    journal.resume(root)
    assert read_json(folder / "study.json")["variants"][0]["status"] == "completed"
    assert proof.read_bytes() == content
    restarted = runner(lambda case, seen: None)
    result = studies.resume_from_project(root, key, runner=restarted)
    assert restarted.seen == [3]
    assert result["variant_studies"][0]["batch_complete"] is True
    assert proof.read_bytes() == content
    assert (root / "project.json").read_bytes() == saved
    assert journal.inspect(root)["state_sha256"] == before["state_sha256"]
    assert journal.inspect(root)["epochs"] == before["epochs"]


@pytest.mark.parametrize("damage", ["input", "linked_input", "future_inventory", "result", "missing_result"])
def test_pending_metadata_refuses_changed_evidence_without_overwriting(tmp_path, monkeypatch, damage):
    root = prepared(tmp_path)
    key = create(root)
    folder = root / "variant-studies" / key
    if damage in ("result", "missing_result"):
        studies.launch_from_project(root, key, runner=runner(lambda case, seen: None))
    data = deepcopy(read_json(folder / "study.json"))
    data["reason"] = "publication préparée"

    def stop(phase):
        if phase == "aux_intent":
            raise RuntimeError("interrupted")

    with monkeypatch.context() as stopped:
        stopped.setattr(journal, "_checkpoint", stop)
        with pytest.raises(RuntimeError):
            studies._write_stored(folder, data)
    target = folder / "inputs/geometry.wkt"
    if damage == "input":
        target.write_bytes(target.read_bytes() + b" ")
    elif damage == "linked_input":
        external = tmp_path / "geometry-copy.wkt"
        external.write_bytes(target.read_bytes())
        target.unlink()
        target.symlink_to(external)
    elif damage == "future_inventory":
        (folder / "inputs/manifest.json").write_text('{"schema_version":99,"files":{}}')
    elif damage == "result":
        target = folder / "variants/01/attempt-1/result/run.json"
        target.write_bytes(target.read_bytes() + b" ")
    else:
        (folder / "variants/01/attempt-1/result/run.json").unlink()
    saved = (folder / "study.json").read_bytes()
    with pytest.raises(InputError):
        journal.resume(root)
    assert (folder / "study.json").read_bytes() == saved


def test_duplicate_exclusive_publication_does_not_replace_an_existing_directory(tmp_path, monkeypatch):
    root = prepared(tmp_path)
    key = create(root)
    destination = root / "variant-studies/variant-study-aaaaaaaaaaaa"
    destination.mkdir()
    (destination / "keep.txt").write_text("keep")
    monkeypatch.setattr(studies, "_identifier", lambda root: destination.name)
    with pytest.raises(OSError):
        variant_identity.duplicate(root, key)
    assert (destination / "keep.txt").read_text() == "keep"


def test_creation_refuses_linked_studies_folder_before_writing_outside_project(tmp_path):
    root = prepared(tmp_path)
    external = tmp_path / "external"
    external.mkdir()
    (root / "variant-studies").symlink_to(external, target_is_directory=True)
    with pytest.raises(InputError):
        create(root)
    assert not list(external.iterdir())


@pytest.mark.parametrize("phase", ["fourth_intent", "command_result_staged"])
def test_native_result_recovery_keeps_receipts_and_does_not_repeat_solver_fixture(tmp_path, phase):
    root = prepared(tmp_path)
    key = create(root)
    marker = tmp_path / "seen.json"
    request = frame(root, "launch_variant_study", study=key)
    program = """
import json,os,signal,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from test_variant_study import runner
from oxypanel import desktop_worker,variant_study,review_journal
marker,phase=sys.argv[2:]
def track(case,seen):Path(marker).write_text(json.dumps(seen))
variant_study._default_runner=runner(track)
count=0
def stop(current):
    global count
    if current=='aux_intent':count+=1
    if current==phase or phase=='fourth_intent' and current=='aux_intent' and count==4:
        os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
raise SystemExit(desktop_worker.main())
"""

    def invoke(body, stop):
        return subprocess.run(
            [sys.executable, "-I", "-c", program, str(Path(__file__).parent), str(marker), stop],
            input=json.dumps(body),
            text=True,
            capture_output=True,
            timeout=30,
        )

    interrupted = invoke(request, phase)
    assert interrupted.returncode == -signal.SIGKILL, interrupted.stderr
    stored_before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*.json")}
    result = invoke(request, "never")
    error = json.loads(result.stdout.splitlines()[-1])["data"]
    assert result.returncode == 2 and error["code"] == "review_journal_pending"
    assert {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*.json")} == stored_before
    if phase == "fourth_intent":
        assert json.loads(marker.read_text()) == [1]
        journal.resume(root)
        worker_commands.resolve(root, "command-one", "abandon")
        resumed = frame(root, "resume_variant_study", identifier="resume-explicit", study=key)
        result = invoke(resumed, "never")
        assert result.returncode == 0, result.stderr
        assert json.loads(marker.read_text()) == [3]
        request = resumed
    else:
        assert json.loads(marker.read_text()) == [1, 3]
        recovered = worker_commands.resolve(root, "command-one", "finish")
        assert recovered["variant_studies"][0]["batch_complete"] is True
    final_files = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*.json")}
    marker_before = marker.stat().st_mtime_ns
    result = invoke(request, "never")
    assert result.returncode == 0, result.stderr
    assert marker.stat().st_mtime_ns == marker_before
    assert {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*.json")} == final_files
