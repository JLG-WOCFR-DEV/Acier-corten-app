"""Read-only, versioned explanation of review states for every client."""

from . import projects, review_journal as journal
from .model import InputError

VERSION = 1


def explain(root, scope, describe, expected_project=None):
    # Keep journal and domain projection under the same writer lease. Inspection
    # does not repair files, append events, or manufacture a review decision.
    try:
        with projects.project_writer(root) as root:
            return _explain(root, scope, describe, expected_project)
    except (InputError, OSError, ValueError, KeyError, TypeError) as error:
        state = "busy" if isinstance(error, InputError) and error.code == "project_busy" else "unreadable"
        return unavailable(scope, "Lecture de la revue indisponible. Actualisez le projet.", state)


def unavailable(scope, reason, state="unreadable"):
    from .review_actions import empty_summary

    value = {
        "status": "blocked",
        "context": None,
        "journal_id": None,
        "epoch": None,
        "items": [],
        "remaining": 0,
        "can_accept": False,
        "decision": None,
        "reason": reason,
        "authorizes_export": False,
        **empty_summary(),
        "diagnostics": {
            "schema_version": VERSION,
            "kind": "ReviewDiagnostics",
            "scope": scope,
            "state": "blocked",
            "codes": ["journal_" + state, "context_unavailable"],
            "journal": {"state": state, "journal_id": None, "sequence": 0, "head_sha256": None, "epochs": None},
            "authorizes_export": False,
        },
    }
    if scope == "dossier":
        value["qualification_status"] = "not_evaluated"
    return value


def _explain(root, scope, describe, expected_project):
    value = describe(root, expected_project)
    try:
        status = journal.inspect(root)
        journal_info = {key: status[key] for key in ("state", "journal_id", "sequence", "head_sha256", "epochs")}
        # Transport begin/finish events are not new project publications. Bind
        # this projection to the stable publication, including on receipt replay.
        journal_info.update(sequence=status["publication_sequence"], head_sha256=status["publication_sha256"])
        from .worker_execution import owned_request_id

        if status["state"] == "command_pending" and status["pending_command"]["request_id"] == owned_request_id():
            journal_info["state"] = "current"
    except (InputError, OSError, ValueError, KeyError, TypeError):
        journal_info = {"state": "unreadable", "journal_id": None, "sequence": 0, "head_sha256": None, "epochs": None}
    state = value["status"]
    codes = []
    if journal_info["state"] != "current":
        codes.append("journal_" + journal_info["state"])
    code = {
        "missing": "not_started",
        "reviewing": "examination_remaining" if value["remaining"] else "ready_to_confirm",
        "accepted": "current_decision",
        "stale": "context_changed",
        "blocked": "inputs_incomplete" if value["context"] else "context_unavailable",
        "invalid": "publication_invalid",
        "revoked": "decision_withdrawn",
        "awaiting_reviewer": "second_reviewer_required",
    }[state]
    codes.append(code)
    if value["context"] and state in ("missing", "reviewing"):
        from . import review_people

        try:
            review_people.active(projects.load(root)[1])
        except InputError:
            codes.append("identity_required")
    value["diagnostics"] = {
        "schema_version": VERSION,
        "kind": "ReviewDiagnostics",
        "scope": scope,
        "state": state,
        "codes": codes,
        "journal": journal_info,
        "authorizes_export": False,
    }
    return value
