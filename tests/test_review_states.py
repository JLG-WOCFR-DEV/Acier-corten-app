"""Backend review projections without React, on real disposable projects."""

from copy import deepcopy
import pytest
from oxypanel import projects, cutting_review as cutting, dossier_review as dossier, review_journal as journal
from oxypanel import dossier_inputs, review_actions, review_people
from oxypanel.model import InputError
from oxypanel.mechanical_case import file_digest, digest
from oxypanel.desktop_worker import dispatch
from test_dossier_review import prepare, accepted, examine_all, expected
from test_review_context import root as prepared_root


@pytest.fixture
def root(tmp_path):
    return prepared_root.__wrapped__(tmp_path)


def files(root):
    return {str(p.relative_to(root)): file_digest(p) for p in root.rglob("*") if p.is_file()}


def check(value, scope, state):
    assert value["status"] == state
    d = value["diagnostics"]
    assert d["schema_version"] == 1 and d["kind"] == "ReviewDiagnostics" and d["scope"] == scope
    assert d["state"] == state and not d["authorizes_export"]
    assert len(set(d["codes"])) == len(d["codes"])
    if value["context"]:
        assert d["journal"]["journal_id"] == value["journal_id"]
        assert d["journal"]["epochs"][scope] == value["epoch"]
    if state != "accepted":
        assert value["decision"] is None
    return d


def test_snapshots_and_dispatch_are_readonly_and_explain_both_reviews(root):
    before = files(root)
    snapshot = dispatch({"operation": "open_project", "path": str(root)})
    assert snapshot["review_projection_version"] == 1
    assert "identity_required" in check(snapshot["cutting_review"], "cutting", "missing")["codes"]
    check(snapshot["dossier_review"], "dossier", "blocked")
    assert files(root) == before
    prepare(root)
    current = examine_all(root)
    assert check(current, "dossier", "reviewing")["codes"] == ["ready_to_confirm"]
    result = dossier.accept(root, *expected(current))
    check(result["cutting_review"], "cutting", "accepted")
    check(result["dossier_review"], "dossier", "accepted")
    before = files(root)
    assert dispatch({"operation": "inspect_dossier_review", "path": str(root)})["review"] == result["dossier_review"]
    assert files(root) == before


@pytest.mark.parametrize("scope", ["cutting", "dossier"])
def test_old_requests_cannot_write_after_backend_quantity_change(root, scope):
    accepted(root)
    old = deepcopy((cutting if scope == "cutting" else dossier).describe(root))
    if scope == "cutting":
        project = projects.load(root)[1]
        projects.save(root, project, force_revoke=True)
    else:
        current = dossier_inputs.describe(root)
        value = deepcopy(current["inputs"])
        value["quantities"]["values"][0] = 9
        dossier_inputs.save(root, current["etag"], value)
    new = (cutting if scope == "cutting" else dossier).describe(root)
    assert check(new, scope, "stale")["codes"] == ["context_changed"]
    before = files(root)
    with pytest.raises(InputError) as caught:
        dispatch(
            {
                "operation": "examine_cutting_item" if scope == "cutting" else "examine_dossier_item",
                "path": str(root),
                "review_context_sha256": old["context"]["context_sha256"],
                "review_epoch": old["epoch"],
                "journal_id": old["journal_id"],
                "item_id": old["items"][0]["id"],
                "examined": True,
            }
        )
    assert caught.value.code == "review_context_conflict"
    assert files(root) == before


@pytest.mark.parametrize("damage", ["project", "source", "event"])
def test_external_mutations_close_both_reviews_without_repair(root, damage):
    accepted(root)
    if damage == "project":
        p = root / "project.json"
        p.write_text(p.read_text() + " ")
    elif damage == "source":
        project = projects.load(root)[1]
        p = root / project["source"]["path"]
        p.write_text(p.read_text() + " ")
    else:
        p = sorted((root / journal.FOLDER / "events").glob("*.json"))[-1]
        p.write_text("broken")
    before = files(root)
    for scope, engine in [("cutting", cutting), ("dossier", dossier)]:
        value = engine.describe(root)
        diag = check(value, scope, "blocked")
        assert (
            diag["journal"]["state"]
            == ({"event": "unreadable", "project": "inconsistent", "source": "current"}[damage])
        )
        assert not value["can_accept"] and not value["can_revoke"] and not value["can_second_review"]
    assert files(root) == before


def test_second_reviewer_and_revocation_have_distinct_diagnostics(root):
    prepare(root)
    people = review_people.describe(projects.load(root)[1])
    review_people.update(root, people["etag"], {"action": "policy", "required": True})
    current = examine_all(root)
    shown = dossier.accept(root, *expected(current))["dossier_review"]
    assert check(shown, "dossier", "awaiting_reviewer")["codes"] == ["second_reviewer_required"]
    people = review_people.describe(projects.load(root)[1])
    review_people.update(root, people["etag"], {"action": "create", "name": "Autre personne"})
    shown = dossier.describe(root)
    people = review_people.describe(projects.load(root)[1])
    review_actions.act(root, "dossier", "second_review", *expected(shown), shown["record_sha256"], people["etag"])
    shown = dossier.describe(root)
    check(shown, "dossier", "accepted")
    review_actions.act(root, "dossier", "revoke", *expected(shown), shown["record_sha256"], people["etag"])
    assert check(dossier.describe(root), "dossier", "revoked")["codes"] == ["decision_withdrawn"]


def test_unavailable_root_is_closed_instead_of_throwing(tmp_path):
    for scope, engine in [("cutting", cutting), ("dossier", dossier)]:
        d = check(engine.describe(tmp_path / "absent"), scope, "blocked")
        assert d["codes"] == ["journal_unreadable", "context_unavailable"]
        assert not (tmp_path / "absent").exists()


def test_unpublished_decision_is_invalid_even_with_valid_json(root):
    accepted(root)
    project = projects.load(root)[1]
    project[dossier.FIELD][-1]["publication_sequence"] = 1
    projects.save(root, project)
    shown = dossier.describe(root)
    assert check(shown, "dossier", "invalid")["codes"] == ["publication_invalid"]
    assert not shown["can_accept"]
    assert shown["record_sha256"] == digest(project[dossier.FIELD][-1])


def test_read_only_snapshot_during_external_writer_closes_both_reviews(root):
    import fcntl

    accepted(root)
    before = files(root)
    with (root / ".writer.lock").open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        shown = projects.snapshot(root)
        assert shown["project"] == projects.load(root)[1]
        for scope in ["cutting", "dossier"]:
            d = check(shown[scope + "_review"], scope, "blocked")
            assert d["journal"]["state"] == "busy"
            assert d["codes"] == ["journal_busy", "context_unavailable"]
        assert files(root) == before
    shown = projects.snapshot(root)
    check(shown["cutting_review"], "cutting", "accepted")
    check(shown["dossier_review"], "dossier", "accepted")


@pytest.mark.parametrize(
    "rule,field",
    [
        ("material_density_or_thickness", "density_kg_m3"),
        ("material_density_or_thickness", "thickness_mm"),
        ("camera_theme_hdpi_selection_zoom", "display"),
        ("project_name_timestamp_or_root_location", "name"),
    ],
)
def test_matrix_keeps_display_preferences_and_closes_physical_changes(root, rule, field):
    from pathlib import Path
    import json

    matrix = json.loads((Path(__file__).parents[1] / "docs/implementation/REVIEW_INVALIDATION_V2.json").read_text())
    expected_rule = next(row for row in matrix["rules"] if row["change"] == rule)
    accepted(root)
    project = projects.load(root)[1]
    if field in ["density_kg_m3", "thickness_mm"]:
        project["settings"][field] += 1
    elif field == "display":
        project[field] = {"hdpi": 200, "theme": "dark", "camera": [1, 2, 3], "zoom": 2, "selection": 2}
    else:
        project[field] = "Nom modifié hors interface"
    projects.save(root, project)
    before = files(root)
    shown = projects.snapshot(root)
    for scope in ["cutting", "dossier"]:
        value = shown[scope + "_review"]
        assert (value["status"] == "accepted") is not expected_rule[scope]
        assert (value["decision"] is not None) is not expected_rule[scope]
        assert not value["authorizes_export"]
        assert value["diagnostics"]["state"] == value["status"]
    assert files(root) == before
