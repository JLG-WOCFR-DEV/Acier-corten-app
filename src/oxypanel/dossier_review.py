"""Second local review, bound to verified dossier inputs and journal publication."""

from copy import deepcopy
from . import projects, review_journal as journal, cutting_review, dossier_checklist
from .model import InputError

FIELD = "dossier_review_history"


def validate_history(project):
    return cutting_review.validate_history(project, FIELD, "DossierReview", dossier_checklist.MATRIX_VERSION)


def _current(root, expected_project=None):
    status = journal.inspect(root)
    from .worker_execution import owned_request_id

    own = status["pending_command"] and status["pending_command"]["request_id"] == owned_request_id()
    if status["state"] != "current" and not (status["state"] == "command_pending" and own):
        raise InputError("Reprendre l’enregistrement avant la revue du dossier.", code="review_context")
    checklist, project = dossier_checklist.build(root, expected_project)
    return checklist, status, project


def _matches(row, checklist, status):
    context = checklist["context"]
    return (
        row["context_sha256"] == context["context_sha256"]
        and row["matrix_version"] == context["matrix_version"]
        and row["journal_id"] == status["journal_id"]
        and row["epoch"] == status["epochs"]["dossier"]
    )


def _published(root, row):
    return cutting_review._published(root, row, FIELD)


def _required(checklist):
    return {item["id"] for item in checklist["items"] if item["requires_examination"]}


def describe(root, expected_project=None):
    from .review_diagnostics import explain

    return explain(root, "dossier", _describe, expected_project)


def _describe(root, expected_project=None):
    from . import review_people, review_actions

    base = {
        "status": "blocked",
        "context": None,
        "journal_id": None,
        "epoch": None,
        "items": [],
        "remaining": 0,
        "can_accept": False,
        "decision": None,
        "reason": None,
        "qualification_status": "not_evaluated",
        "authorizes_export": False,
        **review_actions.empty_summary(),
    }
    try:
        with projects.project_writer(root) as root:
            checklist, status, project = _current(root, expected_project)
            records = validate_history(project)
            row = records[-1] if records else None
            matched = bool(row and _matches(row, checklist, status))
            valid = not row or row["journal_id"] != status["journal_id"] or _published(root, row)
            examined = set(row["examined"]) if matched and valid else set()
            required = _required(checklist)
            valid = valid and examined <= required
            remaining = len(required - examined)
            state = "missing" if row is None else "reviewing" if matched else "stale"
            if not valid:
                state = "invalid"
            elif not checklist["ready"]:
                state = "blocked"
            elif matched and row["decision"] is not None and remaining == 0:
                state = "accepted"
            state, authors, author_reason = review_actions.apply_summary(root, project, "dossier", row, state, matched)
            try:
                review_people.active(project)
                named = True
            except InputError:
                named = False
            reason = (
                author_reason
                or ("Renseignez votre nom avant de confirmer." if not named else None)
                or (
                    "Complétez les points manquants."
                    if not checklist["ready"]
                    else "Revue enregistrée à vérifier."
                    if not valid
                    else None
                )
            )
            return {
                **base,
                **authors,
                "status": state,
                "context": checklist["context"],
                "journal_id": status["journal_id"],
                "epoch": status["epochs"]["dossier"],
                "items": [{**item, "examined": item["id"] in examined} for item in checklist["items"]],
                "remaining": remaining,
                "can_accept": named
                and valid
                and checklist["ready"]
                and remaining == 0
                and state == "reviewing"
                and row["decision"] is None,
                "decision": deepcopy(row["decision"]) if matched and valid and state == "accepted" else None,
                "reason": reason,
            }
    except (InputError, OSError, ValueError, KeyError, TypeError) as error:
        return {**base, "reason": str(error)}


def _expected(checklist, status, expected_context, expected_epoch, journal_id):
    if (
        expected_context != checklist["context"]["context_sha256"]
        or type(expected_epoch) is not int
        or expected_epoch != status["epochs"]["dossier"]
        or journal_id != status["journal_id"]
    ):
        raise InputError("Le dossier a changé. Rouvrez sa revue.", code="review_context_conflict")


def examine(root, expected_context, expected_epoch, journal_id, item_id, examined):
    if type(examined) is not bool:
        raise InputError("Choix d’examen incompatible", code="schema")
    with projects.project_writer(root) as root:
        checklist, status, project = _current(root)
        _expected(checklist, status, expected_context, expected_epoch, journal_id)
        required = _required(checklist)
        if not isinstance(item_id, str) or item_id not in required:
            raise InputError("Ce point ne fait pas partie de la revue du dossier.", code="review_context_conflict")
        records = validate_history(project)
        row = records[-1] if records else None
        if row and row["journal_id"] == status["journal_id"] and not _published(root, row):
            raise InputError("Revue enregistrée à vérifier.", code="review_context")
        if row is None or not _matches(row, checklist, status) or row["decision"] is not None:
            if len(records) >= cutting_review.MAX_REVIEWS:
                raise InputError("Historique de revue plein ; copies conservées.", code="review_context")
            row = {
                "schema_version": 1,
                "kind": "DossierReview",
                "matrix_version": dossier_checklist.MATRIX_VERSION,
                "context_sha256": checklist["context"]["context_sha256"],
                "journal_id": status["journal_id"],
                "epoch": status["epochs"]["dossier"],
                "publication_sequence": status["sequence"] + 1,
                "examined": [],
                "decision": None,
            }
            project.setdefault(FIELD, []).append(row)
        elif not set(row["examined"]) <= required:
            raise InputError("Points enregistrés incompatibles.", code="review_context")
        selected = set(row["examined"])
        if examined:
            selected.add(item_id)
        else:
            selected.discard(item_id)
        row["examined"] = [item["id"] for item in checklist["items"] if item["id"] in selected]
        row["publication_sequence"] = status["sequence"] + 1
        projects.save(root, project)
        return projects.snapshot(root)


def accept(root, expected_context, expected_epoch, journal_id, expected_identity=None):
    from . import review_people, review_actions

    with projects.project_writer(root) as root:
        checklist, status, project = _current(root)
        _expected(checklist, status, expected_context, expected_epoch, journal_id)
        records = validate_history(project)
        row = records[-1] if records else None
        if (
            row is None
            or not _matches(row, checklist, status)
            or not _published(root, row)
            or set(row["examined"]) != _required(checklist)
        ):
            raise InputError("Examinez chaque point du dossier.", code="review_incomplete")
        if not checklist["ready"]:
            raise InputError("Complétez les points manquants avant la revue.", code="review_context")
        if row["decision"] is not None:
            raise InputError("Ce dossier a déjà été revu.", code="review_context_conflict")
        row["decision"] = {
            "status": "accepted",
            "actor_id": journal._identity(root)["actor_id"],
            "created_utc": projects.stamp(),
            "authorizes_export": False,
        }
        row["publication_sequence"] = status["sequence"] + 1
        person = review_people.active(project, expected_identity)
        required = review_people.describe(project)["value"]["require_second_reviewer"]
        review_actions.append(root, project, "dossier", "author", row, status, person, required)
        projects.save(root, project)
        return projects.snapshot(root)
