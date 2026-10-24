"""Read-only explanations of existing review states, with no protocol changes."""

from copy import deepcopy

import pytest

from oxypanel import projects, review_diagnostics, review_journal, review_people
from oxypanel.model import InputError


@pytest.fixture
def root(tmp_path):
    source = tmp_path / "plate.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><rect width="100" height="200"/></svg>')
    root = tmp_path / "project"
    projects.new_project(root, source)
    people = review_people.describe(projects.load(root)[1])
    review_people.update(root, people["etag"], {"action": "create", "name": "Fixture reviewer"})
    return root


@pytest.mark.parametrize("state,remaining,code", [
    ("missing", 2, "not_started"), ("reviewing", 1, "examination_remaining"),
    ("reviewing", 0, "ready_to_confirm"), ("accepted", 0, "current_decision"),
    ("stale", 0, "context_changed"), ("blocked", 0, "inputs_incomplete"),
    ("invalid", 0, "publication_invalid"), ("revoked", 0, "decision_withdrawn"),
    ("awaiting_reviewer", 0, "second_reviewer_required"),
])
def test_review_state_explains_stable_publication_without_writes(root, state, remaining, code):
    value = {"status": state, "context": {"fixture": True}, "remaining": remaining, "authorizes_export": False}
    expected = projects.load(root)[1]
    before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}

    def describe(path, project):
        assert path == root and project == expected
        return deepcopy(value)

    result = review_diagnostics.explain(root, "cutting", describe, expected)
    status = review_journal.inspect(root)
    diagnostics = result.pop("diagnostics")
    assert result == value
    assert diagnostics == {
        "schema_version": 1, "kind": "ReviewDiagnostics", "scope": "cutting", "state": state,
        "codes": [code], "authorizes_export": False,
        "journal": {"state": "current", "journal_id": status["journal_id"],
                    "sequence": status["publication_sequence"], "head_sha256": status["publication_sha256"],
                    "epochs": status["epochs"]},
    }
    assert before == {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("scope", ["cutting", "dossier"])
@pytest.mark.parametrize("error", [InputError("busy", code="project_busy"), ValueError("bad"), OSError("unreadable")])
def test_refused_or_unreadable_projection_closes_without_authorization(root, scope, error):
    def describe(*args):
        raise error

    result = review_diagnostics.explain(root, scope, describe)
    state = "busy" if isinstance(error, InputError) else "unreadable"
    assert result["status"] == "blocked" and result["context"] is None
    assert result["diagnostics"]["codes"] == [f"journal_{state}", "context_unavailable"]
    assert not result["can_accept"] and not result["authorizes_export"] and result["items"] == []
    if scope == "dossier":
        assert result["qualification_status"] == "not_evaluated"


def test_missing_identity_and_unreadable_journal_have_distinct_codes(root, monkeypatch):
    def fail(*args):
        raise InputError("unavailable")

    monkeypatch.setattr(review_journal, "inspect", fail)
    monkeypatch.setattr(review_people, "active", fail)
    value = {"status": "missing", "context": {"fixture": True}, "remaining": 1}
    result = review_diagnostics.explain(root, "cutting", lambda *_: deepcopy(value))
    assert result["diagnostics"]["codes"] == ["journal_unreadable", "not_started", "identity_required"]


def test_missing_context_explains_why_review_is_blocked(root):
    value = {"status": "blocked", "context": None, "remaining": 0}
    result = review_diagnostics.explain(root, "dossier", lambda *_: value)
    assert result["diagnostics"]["codes"] == ["context_unavailable"]
