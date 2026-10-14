"""Declared people and revocation in real disposable projects; no UI approvals."""

from copy import deepcopy
import json
import signal
import subprocess
import sys
import pytest
from oxypanel import projects, review_people as people, review_actions as actions, cutting_review as cutting
from oxypanel import dossier_review as dossier, review_journal as journal
from oxypanel.model import InputError, FutureSchema
from oxypanel.desktop_worker import dispatch
from oxypanel.worker_commands import run
from oxypanel.project_backup import backup_project, restore_project
from test_review_context import root as prepared_root
from test_dossier_review import prepare, examine_all, expected


@pytest.fixture
def root(tmp_path):
    return prepared_root.__wrapped__(tmp_path)


def change(root, value):
    return people.update(root, people.describe(projects.load(root)[1])["etag"], value)


def accepted(root, policy=False):
    prepare(root)
    if policy:
        change(root, {"action": "policy", "required": True})
    return dossier.accept(root, *expected(examine_all(root)))


def request(snapshot, operation="second_review", scope="dossier"):
    value = snapshot[scope + "_review"]
    return {
        "operation": operation,
        "scope": scope,
        "path": snapshot["path"],
        "review_context_sha256": value["context"]["context_sha256"],
        "review_epoch": value["epoch"],
        "journal_id": value["journal_id"],
        "record_sha256": value["record_sha256"],
        "expected_identity_sha256": snapshot["review_people"]["etag"],
    }


def test_unconfigured_name_is_not_invented_and_cannot_confirm(root):
    current = cutting.describe(root)
    for item in current["items"]:
        cutting.examine(root, *expected(current), item["id"], True)
    assert not cutting.describe(root)["can_accept"]
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError, match="nom"):
        cutting.accept(root, *expected(cutting.describe(root)))
    assert (root / "project.json").read_bytes() == before
    state = people.describe(projects.load(root)[1])
    assert state["value"]["people"] == [] and state["value"]["active_id"] is None


def test_rename_keeps_identity_and_cannot_become_a_distinct_reviewer(root):
    snapshot = accepted(root, policy=True)
    current = snapshot["dossier_review"]
    assert current["status"] == "awaiting_reviewer" and current["decision"] is None
    assert not current["can_accept"] and not current["can_second_review"]
    author = deepcopy(current["author"])
    before = journal.inspect(root)["epochs"]
    renamed = change(root, {"action": "rename", "id": author["identity_id"], "name": "Autre nom déclaré"})
    assert renamed["review_people"]["value"]["active_id"] == author["identity_id"]
    assert renamed["dossier_review"]["author"] == author
    assert journal.inspect(root)["epochs"] == before
    with pytest.raises(InputError):
        dispatch(request(renamed))
    historical = actions.inspect_history(root, "dossier")["records"][0]
    assert historical["author"]["declared_name"] == author["declared_name"]


@pytest.mark.parametrize("required", [False, True])
def test_other_stable_identity_can_re_read_same_current_record(root, required):
    snapshot = accepted(root, policy=required)
    author = snapshot["dossier_review"]["author"]
    selected = change(root, {"action": "create", "name": "Relectrice locale"})
    before = journal.inspect(root)["epochs"]
    assert selected["dossier_review"]["can_second_review"]
    reread = dispatch(request(selected))
    review = reread["dossier_review"]
    assert review["status"] == "accepted" and review["decision"] is not None
    assert review["second_review"]["identity_id"] != author["identity_id"]
    assert journal.inspect(root)["epochs"] == before
    assert not review["authorizes_export"] and not review["second_review"]["authorizes_export"]
    assert not review["can_second_review"]
    with pytest.raises(InputError):
        dispatch(request(reread))


@pytest.mark.parametrize("scope", ["cutting", "dossier"])
def test_revocation_keeps_original_decision_and_revokes_appropriate_epochs(root, scope):
    snapshot = accepted(root)
    field = scope + "_review_history"
    original = deepcopy(snapshot["project"][field][-1])
    before = journal.inspect(root)["epochs"]
    revoked = dispatch(request(snapshot, "revoke_review", scope))
    assert revoked[scope + "_review"]["status"] == "revoked"
    assert revoked[scope + "_review"]["decision"] is None
    assert revoked["project"][field][-1] == original
    epochs = journal.inspect(root)["epochs"]
    assert epochs["dossier"] == before["dossier"] + 1
    assert epochs["cutting"] == before["cutting"] + (scope == "cutting")
    rows = actions.inspect_history(root, scope)["records"]
    assert rows[-1]["state"] == "revoked" and rows[-1]["decision"] == original["decision"]
    assert rows[-1]["publication_verified"]
    with pytest.raises(InputError):
        dispatch(request(snapshot, "revoke_review", scope))


def test_policy_switch_and_revert_cannot_revive_a_previous_decision(root):
    previous = accepted(root)["dossier_review"]
    change(root, {"action": "policy", "required": True})
    change(root, {"action": "policy", "required": False})
    now = dossier.describe(root)
    assert now["context"] == previous["context"] and now["epoch"] > previous["epoch"]
    assert now["status"] == "stale" and now["decision"] is None
    assert cutting.describe(root)["status"] == "accepted"


def test_old_identity_base_and_foreign_person_do_not_replace_saved_people(root):
    initial = people.describe(projects.load(root)[1])
    change(root, {"action": "create", "name": "Alice"})
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        people.update(root, initial["etag"], {"action": "create", "name": "Bob"})
    with pytest.raises(InputError):
        change(root, {"action": "select", "id": "person-" + "0" * 32})
    assert (root / "project.json").read_bytes() == before


@pytest.mark.parametrize("invalid", ["", " ", " Alice", "A\nB", "x" * 121, 7, True])
def test_invalid_names_are_refused_without_writing(root, invalid):
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        change(root, {"action": "create", "name": invalid})
    assert (root / "project.json").read_bytes() == before


def test_changed_identity_and_stale_record_are_refused(root):
    first = accepted(root)
    selected = change(root, {"action": "create", "name": "Bob"})
    old = request(selected)
    change(root, {"action": "rename", "id": selected["review_people"]["value"]["active_id"], "name": "Robert"})
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        dispatch(old)
    assert (root / "project.json").read_bytes() == before
    changed = projects.analyze_project(root)
    with pytest.raises(InputError):
        dispatch(request(first, "revoke_review"))
    assert changed["dossier_review"]["decision"] is None


def test_names_actions_dates_travel_but_restored_approval_stays_historical(root, tmp_path):
    snapshot = accepted(root)
    archive = tmp_path / "people.zip"
    backup_project(root, archive)
    restored = tmp_path / "restored"
    restore_project(archive, restored)
    project = projects.load(restored)[1]
    assert project[people.FIELD] == snapshot["project"][people.FIELD]
    assert project[actions.FIELD] == snapshot["project"][actions.FIELD]
    assert dossier.describe(restored)["status"] == "blocked"
    assert dossier.describe(restored)["decision"] is None
    assert cutting.describe(restored)["status"] == "stale"
    assert actions.inspect_history(restored, "dossier")["records"][-1]["state"] == "historical"


@pytest.mark.parametrize("operation", ["second_review", "revoke_review"])
def test_native_action_replay_publishes_one_action(root, operation):
    snapshot = accepted(root)
    if operation == "second_review":
        snapshot = change(root, {"action": "create", "name": "Bob"})
    payload = request(snapshot, operation)
    identifier = "owned-" + operation
    first = run(payload, identifier, snapshot["journal_context_sha256"], dispatch)
    before = journal.inspect(root)
    assert run(payload, identifier, snapshot["journal_context_sha256"], dispatch) == first
    assert journal.inspect(root) == before
    assert (
        sum(
            a["action"] == ("revoke" if operation == "revoke_review" else operation)
            for a in projects.load(root)[1][actions.FIELD]
        )
        == 1
    )


@pytest.mark.parametrize("phase", ["intent", "published:project.json"])
def test_interrupted_revocation_finishes_without_deleting_original(root, phase):
    snapshot = accepted(root)
    payload = request(snapshot, "revoke_review")
    before = deepcopy(snapshot["project"]["dossier_review_history"])
    script = """import json,os,signal,sys
from oxypanel import review_journal
from oxypanel.desktop_worker import dispatch
def stop(current):
    if current==sys.argv[2]:os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
dispatch(json.loads(sys.argv[1]))
"""
    child = subprocess.run([sys.executable, "-c", script, json.dumps(payload), phase], capture_output=True)
    assert child.returncode == -signal.SIGKILL
    projects.resume_pending(root)
    assert dossier.describe(root)["status"] == "revoked"
    assert projects.load(root)[1]["dossier_review_history"] == before


def test_future_people_actions_preserved_and_unpublished_authorship_not_current(root):
    snapshot = accepted(root)
    project = deepcopy(snapshot["project"])
    project[actions.FIELD][-1]["publication_sequence"] = 1
    projects.save(root, project)
    assert dossier.describe(root)["status"] == "invalid"
    for field in (people.FIELD, actions.FIELD):
        project = projects.load(root)[1]
        target = project[field] if field == people.FIELD else project[field][-1]
        target["schema_version"] = 2
        before = (root / "project.json").read_bytes()
        with pytest.raises(FutureSchema):
            projects.save(root, project)
        assert (root / "project.json").read_bytes() == before


def test_legacy_nameless_decision_remains_historical_and_requires_new_examination(root):
    snapshot = accepted(root)
    project = projects.load(root)[1]
    project.pop(actions.FIELD)
    projects.save(root, project)
    current = cutting.describe(root)
    assert current["status"] == "stale" and current["decision"] is None
    assert not current["can_second_review"] and not current["can_revoke"]
    rows = actions.inspect_history(root, "cutting")["records"]
    assert rows[-1]["state"] == "historical" and rows[-1]["author"] is None
    assert rows[-1]["decision"] == snapshot["project"]["cutting_review_history"][-1]["decision"]


def test_native_identity_creation_replay_keeps_one_stable_identifier(root):
    snapshot = projects.snapshot(root)
    payload = {
        "operation": "update_review_people",
        "path": str(root),
        "expected_identity_sha256": snapshot["review_people"]["etag"],
        "change": {"action": "create", "name": "Alice"},
    }
    first = run(payload, "owned-create-person", snapshot["journal_context_sha256"], dispatch)
    before = journal.inspect(root)
    assert run(payload, "owned-create-person", snapshot["journal_context_sha256"], dispatch) == first
    assert journal.inspect(root) == before
    assert len(projects.load(root)[1][people.FIELD]["people"]) == 1
