"""Decisions exist only in owned disposable projects; no human approval claimed."""

from copy import deepcopy
import signal
import subprocess
import sys

import pytest

from oxypanel import (
    cutting_review as review,
    projects,
    review_journal as journal,
    journal_recovery,
    project_backup,
    corrections,
)
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError, FutureSchema
from oxypanel.worker_commands import run
from test_review_context import root as prepared_root, rewrite_report


@pytest.fixture
def root(tmp_path):
    from oxypanel import review_people

    root = prepared_root.__wrapped__(tmp_path)
    state = review_people.describe(projects.load(root)[1])
    review_people.update(root, state["etag"], {"action": "create", "name": "Auteur de recette"})
    return root


def expected(value):
    return (value["context"]["context_sha256"], value["epoch"], value["journal_id"])


def examine_all(root):
    value = review.describe(root)
    for item in value["items"]:
        review.examine(root, *expected(value), item["id"], True)
    return review.describe(root)


def test_every_panel_and_finding_requires_explicit_examination(root):
    rewrite_report(
        root,
        lambda data: data["panels"][0]["findings"].append(
            {"code": "TEST_WARNING", "severity": "warning", "message": "Observation fictive"}
        ),
    )
    value = review.describe(root)
    assert value["status"] == "missing" and not value["can_accept"]
    assert len([item for item in value["items"] if item["kind"] == "panel"]) == 3
    with pytest.raises(InputError, match="Examinez"):
        review.accept(root, *expected(value))
    for item in value["items"]:
        if item["kind"] == "panel":
            review.examine(root, *expected(value), item["id"], True)
    assert not review.describe(root)["can_accept"]
    with pytest.raises(InputError, match="Examinez"):
        review.accept(root, *expected(value))
    ready = examine_all(root)
    assert ready["can_accept"] and ready["remaining"] == 0
    snapshot = review.accept(root, *expected(ready))
    accepted = snapshot["cutting_review"]
    assert accepted["status"] == "accepted" and not accepted["can_accept"]
    assert accepted["decision"]["actor_id"] == journal._identity(root)["actor_id"]
    assert not accepted["authorizes_export"] and not accepted["decision"]["authorizes_export"]


def test_examination_and_decision_do_not_change_geometry_or_revocation_epochs(root):
    before = journal.inspect(root)
    geometry = projects.load(root)[1]["active_revision"]
    ready = examine_all(root)
    review.accept(root, *expected(ready))
    after = journal.inspect(root)
    assert after["epochs"] == before["epochs"] and after["sequence"] > before["sequence"]
    assert projects.load(root)[1]["active_revision"] == geometry
    assert review.describe(root)["status"] == "accepted"


@pytest.mark.parametrize("change", ["reanalysis", "restore_epoch", "dirty"])
def test_changed_or_restored_version_never_reactivates_previous_decision(root, change):
    ready = examine_all(root)
    review.accept(root, *expected(ready))
    if change == "reanalysis":
        projects.analyze_project(root)
    else:
        project = projects.load(root)[1]
        if change == "dirty":
            project["dirty"] = True
        projects.save(root, project, force_revoke=change == "restore_epoch")
    shown = review.describe(root)
    assert shown["status"] != "accepted" and shown["decision"] is None and not shown["can_accept"]
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        review.accept(root, *expected(ready))
    assert (root / "project.json").read_bytes() == before


def test_later_examination_preserves_previous_decision_and_starts_a_new_session(root):
    ready = examine_all(root)
    review.accept(root, *expected(ready))
    previous = deepcopy(projects.load(root)[1][review.FIELD][-1])
    item = ready["items"][0]
    snapshot = review.examine(root, *expected(ready), item["id"], False)
    records = snapshot["project"][review.FIELD]
    assert len(records) == 2 and records[0] == previous
    assert snapshot["cutting_review"]["status"] == "reviewing"
    assert snapshot["cutting_review"]["decision"] is None


@pytest.mark.parametrize(
    "field,value", [("epoch", True), ("journal_id", "journal-" + "0" * 32), ("context_sha256", "0" * 64)]
)
def test_wrong_dialog_binding_cannot_write(root, field, value):
    shown = review.describe(root)
    if field == "context_sha256":
        shown["context"]["context_sha256"] = value
    else:
        shown[field] = value
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        review.examine(root, *expected(shown), shown["items"][0]["id"], True)
    assert (root / "project.json").read_bytes() == before


def test_unknown_item_and_nonboolean_acknowledgement_are_refused(root):
    shown = review.describe(root)
    for identifier, examined in [("foreign", True), (shown["items"][0]["id"], 1)]:
        with pytest.raises(InputError):
            review.examine(root, *expected(shown), identifier, examined)


def test_unpublished_decision_cannot_be_adopted_by_an_unrelated_project_save(root):
    ready = examine_all(root)
    project = projects.load(root)[1]
    project[review.FIELD][-1]["decision"] = {
        "status": "accepted",
        "actor_id": journal._identity(root)["actor_id"],
        "created_utc": projects.stamp(),
        "authorizes_export": False,
    }
    projects.save(root, project)
    assert review.describe(root)["status"] == "invalid"
    with pytest.raises(InputError):
        review.accept(root, *expected(ready))


def test_future_review_is_preserved_without_rewriting_project(root):
    examine_all(root)
    project = projects.load(root)[1]
    project[review.FIELD][-1]["schema_version"] = 2
    before = (root / "project.json").read_bytes()
    with pytest.raises(FutureSchema):
        projects.save(root, project)
    assert (root / "project.json").read_bytes() == before


def test_archive_restore_preserves_decision_but_requires_a_new_review(root, tmp_path):
    ready = examine_all(root)
    review.accept(root, *expected(ready))
    before = deepcopy(projects.load(root)[1][review.FIELD])
    archive = tmp_path / "owned-review.zip"
    project_backup.backup_project(root, archive)
    restored = tmp_path / "restored"
    project_backup.restore_project(archive, restored)
    assert projects.load(restored)[1][review.FIELD] == before
    assert review.describe(restored)["status"] == "stale"
    new = examine_all(restored)
    assert new["can_accept"] and new["decision"] is None
    assert len(projects.load(restored)[1][review.FIELD]) == 2


def test_correction_requires_and_records_a_second_review_without_reviving_the_first(root):
    from shapely import wkt
    from shapely.geometry import Polygon

    ready = examine_all(root)
    review.accept(root, *expected(ready))
    previous = deepcopy(projects.load(root)[1][review.FIELD][0])
    project = projects.load(root)[1]
    _, folder, _ = projects.active(root, project)
    geometry = wkt.loads((folder / "panel-01.wkt").read_text())
    center = Polygon(geometry.interiors[0]).centroid
    proposal = corrections.propose(root, 1, "remove_hole", {"center": [center.x, center.y]})
    changed = corrections.apply(root, proposal["id"])
    assert changed["cutting_review"]["status"] == "stale"
    assert changed["cutting_review"]["decision"] is None
    assert changed["cutting_review"]["epoch"] > ready["epoch"]
    new = examine_all(root)
    assert new["can_accept"]
    result = review.accept(root, *expected(new))
    assert result["cutting_review"]["status"] == "accepted"
    assert len(result["project"][review.FIELD]) == 2
    assert result["project"][review.FIELD][0] == previous


def test_fresh_journal_cannot_adopt_old_decision_but_allows_new_examination(root):
    ready = examine_all(root)
    review.accept(root, *expected(ready))
    old_id = ready["journal_id"]
    sorted((root / journal.FOLDER / "events").glob("*.json"))[0].write_text("{")
    description = journal_recovery.describe(root)
    journal_recovery.repair(root, description["context_sha256"])
    value = review.describe(root)
    assert value["journal_id"] != old_id and value["status"] == "stale"
    assert value["decision"] is None and value["remaining"] > 0
    updated = review.examine(root, *expected(value), value["items"][0]["id"], True)
    assert updated["cutting_review"]["status"] == "reviewing"


def test_error_observation_blocks_acceptance_even_after_examination(root):
    rewrite_report(
        root,
        lambda data: data["panels"][1]["findings"].append(
            {"code": "TEST_ERROR", "severity": "error", "message": "Erreur fictive"}
        ),
    )
    ready = examine_all(root)
    assert ready["status"] == "blocked" and ready["remaining"] == 0 and not ready["can_accept"]
    with pytest.raises(InputError, match="bloquantes"):
        review.accept(root, *expected(ready))


def test_native_request_receipt_replays_without_second_review_publication(root):
    shown = review.describe(root)
    request = {
        "operation": "examine_cutting_item",
        "path": str(root),
        "review_context_sha256": expected(shown)[0],
        "review_epoch": shown["epoch"],
        "journal_id": shown["journal_id"],
        "item_id": shown["items"][0]["id"],
        "examined": True,
    }
    context = journal.inspect(root)["state_sha256"]
    reply = run(request, "owned-review-test", context, dispatch)
    before = journal.inspect(root)
    assert run(request, "owned-review-test", context, dispatch) == reply
    assert journal.inspect(root) == before
    with pytest.raises(InputError):
        run({**request, "examined": False}, "owned-review-test", context, dispatch)


@pytest.mark.parametrize("phase", ["intent", "published:project.json"])
def test_sigkill_examination_resume_preserves_one_review_record(root, phase):
    code = """
import os,signal,sys
from oxypanel import cutting_review as review,review_journal as journal
def stop(current):
    if current==sys.argv[2]:os.kill(os.getpid(),signal.SIGKILL)
journal._checkpoint=stop
value=review.describe(sys.argv[1])
review.examine(sys.argv[1],value['context']['context_sha256'],value['epoch'],value['journal_id'],value['items'][0]['id'],True)
"""
    child = subprocess.run([sys.executable, "-I", "-c", code, str(root), phase], capture_output=True, timeout=25)
    assert child.returncode == -signal.SIGKILL
    assert not review.describe(root)["can_accept"]
    projects.resume_pending(root)
    rows = projects.load(root)[1][review.FIELD]
    assert len(rows) == 1 and len(rows[0]["examined"]) == 1
    assert review.describe(root)["status"] == "reviewing"


def several(root, count=6):
    rewrite_report(
        root,
        lambda data: data["panels"][0]["findings"].extend(
            {"code": "CUTOUT_TIP", "severity": "warning", "message": f"Pointe fictive {number}"}
            for number in range(count)
        ),
    )
    value = review.describe(root)
    return value, [item["id"] for item in value["items"] if item["kind"] == "finding"]


def test_points_read_together_are_named_one_by_one_in_a_single_save(root):
    value, points = several(root)
    before = journal.inspect(root)["sequence"]
    shown = review.examine(root, *expected(value), points, True)["cutting_review"]
    assert projects.load(root)[1][review.FIELD][-1]["examined"] == points
    # As many events as a single tick: the cost no longer follows the number of points.
    assert journal.inspect(root)["sequence"] == before + 2
    assert not shown["can_accept"] and shown["remaining"] == 3
    with pytest.raises(InputError, match="Examinez"):
        review.accept(root, *expected(value))
    review.examine(root, *expected(value), points[1:3], False)
    assert projects.load(root)[1][review.FIELD][-1]["examined"] == [points[0], *points[3:]]


def test_a_group_with_a_foreign_repeated_or_missing_point_writes_nothing(root):
    value, points = several(root)
    before = (root / "project.json").read_bytes()
    for refused in ([*points, "finding:1:0:foreign"], [points[0], points[0]], [], [points[0], 3], None):
        with pytest.raises(InputError):
            review.examine(root, *expected(value), refused, True)
    assert (root / "project.json").read_bytes() == before


def test_the_command_takes_several_points_and_still_one(root):
    value, points = several(root)
    request = {
        "operation": "examine_cutting_item",
        "path": str(root),
        "review_context_sha256": expected(value)[0],
        "review_epoch": value["epoch"],
        "journal_id": value["journal_id"],
        "examined": True,
    }
    first = run({**request, "item_ids": points}, "owned-group", journal.inspect(root)["state_sha256"], dispatch)
    assert first["cutting_review"]["remaining"] == 3
    context = journal.inspect(root)["state_sha256"]
    second = run({**request, "item_id": "panel:1"}, "owned-single", context, dispatch)
    assert second["cutting_review"]["remaining"] == 2
