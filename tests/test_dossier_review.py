"""Second review on owned real projects; decisions are local API fixtures only."""

from copy import deepcopy
import shutil
import signal
import subprocess
import sys
import pytest
from oxypanel import projects, review_journal as journal, dossier_choices as choices, dossier_inputs as inputs
from oxypanel import (
    dossier_checklist as checklist,
    dossier_review as review,
    cutting_review as cutting,
    workshop_profile,
)
from oxypanel.model import InputError, FutureSchema
from oxypanel.mechanical_case import digest, file_digest
from oxypanel.desktop_worker import dispatch
from oxypanel.worker_commands import run
from oxypanel.project_backup import backup_project, restore_project
from test_review_context import root as prepared_root
from test_dossier_inputs import bending
from test_project_comparison import calculate


@pytest.fixture
def root(tmp_path):
    return prepared_root.__wrapped__(tmp_path)


def expected(review):
    return (review["context"]["context_sha256"], review["epoch"], review["journal_id"])


def prepare(root, material="S355 déclarée"):
    from oxypanel import review_people

    identities = review_people.describe(projects.load(root)[1])
    if not identities["value"]["people"]:
        review_people.update(root, identities["etag"], {"action": "create", "name": "Auteur de recette"})
    p = projects.load(root)[1]
    count = p["settings"]["panels"]
    current = inputs.describe(root)
    value = deepcopy(current["inputs"])
    value["quantities"] = {"panel_count": count, "values": [2] * count, "unit": "piece"}
    inputs.save(root, current["etag"], value)
    c = choices.describe(projects.load(root)[1])
    choices.save(root, c["etag"], c["choices"])
    profile = workshop_profile.load(root)
    profile["profile"]["name"] = "Atelier de recette"
    profile["profile"]["rules"]["material"].update(
        value=material, source="Document de recette", date="2026-10-12"
    )
    workshop_profile.save(root, profile["etag"], profile["profile"])
    current = cutting.describe(root)
    for item in current["items"]:
        cutting.examine(root, *expected(current), item["id"], True)
    cutting.accept(root, *expected(cutting.describe(root)))
    return review.describe(root)


def examine_all(root):
    current = review.describe(root)
    for row in current["items"]:
        if row["requires_examination"]:
            review.examine(root, *expected(current), row["id"], True)
    return review.describe(root)


def accepted(root):
    prepare(root)
    current = examine_all(root)
    return review.accept(root, *expected(current))["dossier_review"]


def test_read_only_checklist_does_not_qualify_anything_or_infer_missing_inputs(root):
    before = {str(p.relative_to(root)): file_digest(p) for p in root.rglob("*") if p.is_file()}
    current = review.describe(root)
    assert current["status"] == "blocked" and not current["can_accept"]
    assert current["context"]["matrix_version"] == 2
    assert current["context"]["context_sha256"] == digest(
        {k: v for k, v in current["context"].items() if k != "context_sha256"}
    )
    assert all(p["quantity"] is None for p in current["context"]["bindings"]["pieces"])
    optional = next(i for i in current["items"] if i["id"] == "mechanics:optional")
    assert optional["state"] == "not_required" and not optional["blocking"] and not optional["requires_examination"]
    assert current["qualification_status"] == "not_evaluated" and not current["authorizes_export"]
    assert before == {str(p.relative_to(root)): file_digest(p) for p in root.rglob("*") if p.is_file()}


def test_explicit_choice_save_revokes_only_dossier_and_preserves_stale_writer(root):
    p = projects.load(root)[1]
    current = choices.describe(p)
    before = journal.inspect(root)["epochs"]
    value = deepcopy(current["choices"])
    value["pieces"][0]["bending_required"] = True
    snapshot = choices.save(root, current["etag"], value)
    assert snapshot["dossier_choices"]["state"] == "current"
    assert journal.inspect(root)["epochs"] == {"cutting": before["cutting"], "dossier": before["dossier"] + 1}
    # A different selection cannot overwrite the newer scope with its old base.
    with pytest.raises(InputError):
        choices.save(root, current["etag"], current["choices"])
    after = journal.inspect(root)
    choices.save(root, snapshot["dossier_choices"]["etag"], value)
    assert journal.inspect(root) == after


@pytest.mark.parametrize("change", ["bool", "panel", "count", "unknown_report", "extra", "future"])
def test_invalid_scope_never_replaces_project(root, change):
    current = choices.describe(projects.load(root)[1])
    value = deepcopy(current["choices"])
    if change == "bool":
        value["pieces"][0]["bending_required"] = "false"
    if change == "panel":
        value["pieces"][0]["panel"] = True
    if change == "count":
        value["panel_count"] = 2
    if change == "unknown_report":
        value["pieces"][0]["selected_report_id"] = "not-here"
    if change == "extra":
        value["approved"] = True
    if change == "future":
        value["schema_version"] = 2
    before = (root / "project.json").read_bytes()
    with pytest.raises((InputError, FutureSchema)):
        choices.save(root, current["etag"], value)
    assert (root / "project.json").read_bytes() == before


def test_local_review_acknowledges_provisional_supplier_rules_but_never_approves_manufacture(root):
    prepare(root)
    current = review.describe(root)
    assert current["status"] == "missing" and not current["can_accept"]
    assert any(i["state"] == "warning" and not i["blocking"] for i in current["items"])
    with pytest.raises(InputError, match="Examinez"):
        review.accept(root, *expected(current))
    ready = examine_all(root)
    before = journal.inspect(root)["epochs"]
    assert ready["can_accept"]
    decision = review.accept(root, *expected(ready))["dossier_review"]
    assert decision["status"] == "accepted" and decision["remaining"] == 0
    assert not decision["authorizes_export"] and not decision["decision"]["authorizes_export"]
    assert decision["qualification_status"] == "not_evaluated"
    assert journal.inspect(root)["epochs"] == before
    assert workshop_profile.load(root)["status"] == "provisional"


def test_optional_mechanics_is_not_an_examination_precondition(root):
    prepare(root)
    current = review.describe(root)
    with pytest.raises(InputError):
        review.examine(root, *expected(current), "mechanics:optional", True)
    ready = examine_all(root)
    assert (
        ready["can_accept"] and next(i for i in ready["items"] if i["id"] == "mechanics:optional")["examined"] is False
    )


@pytest.mark.parametrize("change", ["quantity", "profile", "scope", "bending"])
def test_dossier_changes_revoke_previous_local_review_without_revoking_cutting(root, change):
    previous = accepted(root)
    before = journal.inspect(root)["epochs"]
    if change == "quantity":
        c = inputs.describe(root)
        v = deepcopy(c["inputs"])
        v["quantities"]["values"][0] = 7
        inputs.save(root, c["etag"], v)
    if change == "profile":
        c = workshop_profile.load(root)
        c["profile"]["rules"]["finish"]["value"] = "Brut"
        workshop_profile.save(root, c["etag"], c["profile"])
    if change == "scope":
        c = choices.describe(projects.load(root)[1])
        v = deepcopy(c["choices"])
        v["pieces"][0]["bending_required"] = True
        choices.save(root, c["etag"], v)
    if change == "bending":
        c = inputs.describe(root)
        v = deepcopy(c["inputs"])
        v["bending"] = [bending(root)]
        inputs.save(root, c["etag"], v)
    current = review.describe(root)
    assert current["status"] != "accepted" and current["decision"] is None
    assert cutting.describe(root)["status"] == "accepted"
    assert journal.inspect(root)["epochs"] == {"cutting": before["cutting"], "dossier": before["dossier"] + 1}
    with pytest.raises(InputError):
        review.accept(root, *expected(previous))


def test_changed_quantity_then_restored_content_never_reactivates_approval(root):
    previous = accepted(root)
    current = inputs.describe(root)
    original = deepcopy(current["inputs"])
    changed = deepcopy(original)
    changed["quantities"]["values"][0] = 8
    middle = inputs.save(root, current["etag"], changed)
    inputs.save(root, middle["etag"], original)
    now = review.describe(root)
    assert now["context"] == previous["context"] and now["epoch"] > previous["epoch"]
    assert now["status"] == "stale" and not now["can_accept"]
    ready = examine_all(root)
    review.accept(root, *expected(ready))
    assert len(projects.load(root)[1]["dossier_review_history"]) == 2


def test_declared_bend_requires_current_bound_sheet(root):
    prepare(root)
    c = choices.describe(projects.load(root)[1])
    v = deepcopy(c["choices"])
    v["pieces"][0]["bending_required"] = True
    choices.save(root, c["etag"], v)
    assert next(i for i in review.describe(root)["items"] if i["kind"] == "bending")["blocking"]
    c = inputs.describe(root)
    v = deepcopy(c["inputs"])
    v["bending"] = [bending(root)]
    inputs.save(root, c["etag"], v)
    row = next(i for i in review.describe(root)["items"] if i["kind"] == "bending")
    assert row["state"] == "warning" and not row["blocking"]
    assert examine_all(root)["can_accept"]
    projects.analyze_project(root)
    row = next(i for i in review.describe(root)["items"] if i["kind"] == "bending")
    assert row["state"] == "stale" and row["blocking"]


def test_snapshot_and_native_receipt_replay_keep_one_examination(root):
    prepare(root)
    current = review.describe(root)
    payload = {
        "operation": "examine_dossier_item",
        "path": str(root),
        "review_context_sha256": current["context"]["context_sha256"],
        "review_epoch": current["epoch"],
        "journal_id": current["journal_id"],
        "item_id": current["items"][0]["id"],
        "examined": True,
    }
    expected_context = journal.inspect(root)["state_sha256"]
    first = run(payload, "dossier-once", expected_context, dispatch)
    after = (root / "project.json").read_bytes()
    assert run(payload, "dossier-once", expected_context, dispatch) == first
    assert (root / "project.json").read_bytes() == after
    assert first["dossier_review"]["items"][0]["examined"]
    assert len(projects.load(root)[1]["dossier_review_history"]) == 1


def test_metadata_move_and_backup_preserve_history_but_restore_requires_new_review(root, tmp_path):
    previous = accepted(root)
    p = projects.load(root)[1]
    p["name"] = "Nouveau nom"
    projects.save(root, p)
    assert review.describe(root)["context"] == previous["context"] and review.describe(root)["status"] == "accepted"
    moved = tmp_path / "moved"
    shutil.move(root, moved)
    assert review.describe(moved)["status"] == "accepted"
    archive = backup_project(moved, str(tmp_path / "saved.zip"))
    restored = restore_project(archive["archive"], str(tmp_path / "restored"))
    state = review.describe(restored["directory"])
    assert state["status"] != "accepted" and state["decision"] is None
    assert projects.load(restored["directory"])[1]["dossier_review_history"]


@pytest.mark.parametrize("phase", ["intent", "published:project.json"])
def test_sigkill_examination_resume_preserves_one_entry(root, phase):
    prepare(root)
    current = review.describe(root)
    code = """
import os,signal,sys
from oxypanel import dossier_review,review_journal
root,phase,context,epoch,journal_id,item=sys.argv[1:]
def stopped(current):
    if current==phase:os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stopped
dossier_review.examine(root,context,int(epoch),journal_id,item,True)
"""
    child = subprocess.run(
        [sys.executable, "-I", "-c", code, str(root), phase, *map(str, expected(current)), current["items"][0]["id"]],
        capture_output=True,
        timeout=20,
    )
    assert child.returncode == -signal.SIGKILL
    assert review.describe(root)["status"] == "blocked"
    projects.resume_pending(root)
    state = review.describe(root)
    assert state["items"][0]["examined"] and len(projects.load(root)[1]["dossier_review_history"]) == 1


def selected_report(root):
    current = choices.describe(projects.load(root)[1])
    value = deepcopy(current["choices"])
    value["pieces"][0]["selected_report_id"] = projects.load(root)[1]["history"][-1]["id"]
    return choices.save(root, current["etag"], value)


@pytest.mark.parametrize("study", [False, True])
def test_current_selected_report_is_informative_and_bound_to_actual_files(tmp_path, monkeypatch, study):
    root = calculate(tmp_path, monkeypatch, study=study)
    prepare(root)
    selected_report(root)
    row = next(i for i in review.describe(root)["items"] if i["kind"] == "mechanics")
    assert row["state"] == "warning" and not row["blocking"]
    context = checklist.build(root)[0]
    assert context["reports"][0]["input_sha256"] and context["reports"][0]["result_manifest_sha256"]
    assert context["qualification_status"] == "not_evaluated"
    assert examine_all(root)["can_accept"]


def test_selected_old_report_is_blocking_and_reverting_hypotheses_cannot_revive_approval(tmp_path, monkeypatch):
    root = calculate(tmp_path, monkeypatch)
    prepare(root)
    selected_report(root)
    ready = examine_all(root)
    old = review.accept(root, *expected(ready))["dossier_review"]
    p = projects.load(root)[1]
    original = deepcopy(p["mechanical"])
    p["mechanical"]["loads"]["pressure_MPa"] = 0.002
    projects.configure(root, p["settings"], p["mechanical"], p["raster"])
    row = next(i for i in review.describe(root)["items"] if i["kind"] == "mechanics")
    assert row["state"] == "stale" and row["blocking"]
    p = projects.load(root)[1]
    projects.configure(root, p["settings"], original, p["raster"])
    restored = review.describe(root)
    assert restored["context"] == old["context"] and restored["epoch"] > old["epoch"] and restored["status"] == "stale"


def test_forged_publication_future_history_and_incomplete_choice_are_preserved(root):
    accepted(root)
    p = projects.load(root)[1]
    p["dossier_review_history"][-1]["publication_sequence"] = 1
    projects.save(root, p)
    assert review.describe(root)["status"] == "invalid"
    before = (root / "project.json").read_bytes()
    p = projects.load(root)[1]
    p["dossier_review_history"][-1]["schema_version"] = 2
    with pytest.raises(FutureSchema):
        projects.save(root, p)
    assert (root / "project.json").read_bytes() == before


@pytest.mark.parametrize("artifact", ["input", "manifest", "result"])
def test_selected_report_tampering_revokes_local_dossier_review(tmp_path, monkeypatch, artifact):
    root = calculate(tmp_path, monkeypatch)
    prepare(root)
    selected_report(root)
    previous = review.accept(root, *expected(examine_all(root)))["dossier_review"]
    record = projects.load(root)[1]["history"][-1]
    folder = root / record["directory"]
    target = (
        folder / {"input": "input-case.json", "manifest": "result/manifest.json", "result": "result/run.json"}[artifact]
    )
    target.write_text("{}\n")
    current = review.describe(root)
    row = next(item for item in current["items"] if item["kind"] == "mechanics")
    assert row["state"] == "invalid" and row["blocking"]
    assert current["status"] != "accepted" and current["decision"] is None
    with pytest.raises(InputError):
        review.accept(root, *expected(previous))


def test_new_geometry_revision_revokes_both_reviews_without_reusing_old_dossier_examinations(root):
    previous = accepted(root)
    projects.analyze_project(root)
    current = review.describe(root)
    assert cutting.describe(root)["status"] != "accepted"
    assert current["status"] == "blocked" and current["decision"] is None
    assert current["context"] != previous["context"]
    assert not any(item["examined"] for item in current["items"])


def test_a_grade_notice_does_not_reopen_a_dossier_already_reviewed(root, monkeypatch):
    from oxypanel import dossier_grades

    # Reviewed with an engine that did not compare the grades yet.
    monkeypatch.setattr(dossier_grades, "grade_notice", lambda *_: None)
    prepare(root, "S355J2WP")
    review.accept(root, *expected(examine_all(root)))
    monkeypatch.undo()
    shown = review.describe(root)
    assert shown["status"] == "accepted"
    assert "Nuances différentes" in next(row for row in shown["items"] if row["id"] == "material")["message"]
