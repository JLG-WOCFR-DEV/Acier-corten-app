"""Explicit, journal-bound examination and cutting decisions; no export authority."""

from copy import deepcopy
import re

from . import projects, review_context, review_journal as journal
from .mechanical_case import digest
from .model import FutureSchema, InputError

FIELD = "cutting_review_history"
MAX_REVIEWS = 256


def validate_history(project, field=FIELD, kind="CuttingReview", matrix=1):
    records = project.get(field, [])
    if not isinstance(records, list) or len(records) > MAX_REVIEWS:
        raise InputError("Historique de revue incompatible", code="review_context")
    for row in records:
        if isinstance(row, dict) and type(row.get("schema_version")) is int and row["schema_version"] > 1:
            raise FutureSchema("Version de revue future conservée")
        if (
            not isinstance(row, dict)
            or set(row)
            != {
                "schema_version",
                "kind",
                "context_sha256",
                "matrix_version",
                "journal_id",
                "epoch",
                "publication_sequence",
                "examined",
                "decision",
            }
            or type(row["schema_version"]) is not int
            or row["schema_version"] != 1
            or row["kind"] != kind
            or type(row["matrix_version"]) is not int
            or row["matrix_version"] != matrix
            or not isinstance(row["context_sha256"], str)
            or not re.fullmatch("[a-f0-9]{64}", row["context_sha256"])
            or not isinstance(row["journal_id"], str)
            or not re.fullmatch("journal-[a-f0-9]{32}", row["journal_id"])
            or type(row["epoch"]) is not int
            or not 0 <= row["epoch"] <= 2**53 - 1
            or type(row["publication_sequence"]) is not int
            or not 1 <= row["publication_sequence"] <= journal.MAX_EVENTS
            or not isinstance(row["examined"], list)
            or len(row["examined"]) > 10000
            or any(not isinstance(item, str) or not 1 <= len(item) <= 160 for item in row["examined"])
            or len(set(row["examined"])) != len(row["examined"])
        ):
            raise InputError("Historique de revue incompatible", code="review_context")
        decision = row["decision"]
        if decision is not None and (
            not isinstance(decision, dict)
            or set(decision) != {"status", "actor_id", "created_utc", "authorizes_export"}
            or decision["status"] != "accepted"
            or decision["authorizes_export"] is not False
            or not isinstance(decision["actor_id"], str)
            or not re.fullmatch("actor-[a-f0-9]{32}", decision["actor_id"])
            or not isinstance(decision["created_utc"], str)
            or not decision["created_utc"]
        ):
            raise InputError("Décision de revue incompatible", code="review_context")
    return records


def _current(root, expected_project=None):
    status = journal.inspect(root)
    from .worker_execution import owned_request_id

    own_command = status["pending_command"] and status["pending_command"]["request_id"] == owned_request_id()
    if status["state"] != "current" and not (status["state"] == "command_pending" and own_command):
        raise InputError("Enregistrement à reprendre avant la revue.", code="review_context")
    context, root, project, report = review_context._cutting(root)
    if expected_project is not None and project != expected_project:
        raise InputError("Le dessin a changé. Rouvrez la revue.", code="review_context_conflict")
    items = []
    for panel in report["panels"]:
        index = panel["index"]
        items.append({"id": f"panel:{index}", "panel": index, "kind": "panel", "finding": None})
        for number, finding in enumerate(panel["findings"]):
            items.append(
                {
                    "id": f"finding:{index}:{number}:" + digest(finding),
                    "panel": index,
                    "kind": "finding",
                    "finding": deepcopy(finding),
                }
            )
    if len(items) > 10000:
        raise InputError("Trop d’observations pour cette revue.", code="review_context")
    return context, status, project, items


def _matches(row, context, status):
    return (
        row["context_sha256"] == context["context_sha256"]
        and row["matrix_version"] == context["matrix_version"]
        and row["journal_id"] == status["journal_id"]
        and row["epoch"] == status["epochs"]["cutting"]
    )


def _published(root, row, field=FIELD):
    history = journal._history(root)
    index = row["publication_sequence"] - 1
    if index + 1 >= len(history["events"]):
        return False
    intent, commit = history["events"][index : index + 2]
    if (
        intent["action"] != "intent"
        or commit["action"] != "commit"
        or commit["data"]["intent_sha256"] != intent["sha256"]
    ):
        return False
    manifest, folder = journal._manifest(root, intent)
    saved = journal._read(journal._safe(folder, manifest["files"]["project.json"]["after_file"]))
    records = saved.get(field, [])
    return bool(
        records
        and records[-1] == row
        and (row["decision"] is None or row["decision"]["actor_id"] == history["identity"]["actor_id"])
    )


def describe(root, expected_project=None):
    from .review_diagnostics import explain

    return explain(root, "cutting", _describe, expected_project)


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
        "authorizes_export": False,
        **review_actions.empty_summary(),
    }
    try:
        with projects.project_writer(root) as root:
            context, status, project, items = _current(root, expected_project)
            records = validate_history(project)
            row = records[-1] if records else None
            matched = bool(row and _matches(row, context, status))
            valid = not row or row["journal_id"] != status["journal_id"] or _published(root, row)
            examined = set(row["examined"]) if matched and valid else set()
            required = {item["id"] for item in items}
            valid = valid and examined <= required
            remaining = len(required - examined)
            state = "missing" if row is None else "reviewing" if matched else "stale"
            if not valid:
                state = "invalid"
            elif not context["geometry_eligible"]:
                state = "blocked"
            elif matched and row["decision"] is not None and remaining == 0:
                state = "accepted"
            state, authors, author_reason = review_actions.apply_summary(root, project, "cutting", row, state, matched)
            try:
                review_people.active(project)
                named = True
            except InputError:
                named = False
            reason = (
                author_reason
                or ("Renseignez votre nom avant de confirmer." if not named else None)
                or (
                    "Corrigez les observations bloquantes."
                    if not context["geometry_eligible"]
                    else "Revue enregistrée à vérifier."
                    if not valid
                    else None
                )
            )
            return {
                **base,
                **authors,
                "status": state,
                "context": context,
                "journal_id": status["journal_id"],
                "epoch": status["epochs"]["cutting"],
                "items": [{**item, "examined": item["id"] in examined} for item in items],
                "remaining": remaining,
                "can_accept": named
                and valid
                and context["geometry_eligible"]
                and remaining == 0
                and state == "reviewing"
                and row["decision"] is None,
                "decision": deepcopy(row["decision"]) if matched and valid and state == "accepted" else None,
                "reason": reason,
            }
    except (InputError, OSError, ValueError, KeyError, TypeError) as exc:
        return {**base, "reason": str(exc)}


def _expected(context, status, expected_context, expected_epoch, journal_id):
    if (
        expected_context != context["context_sha256"]
        or type(expected_epoch) is not int
        or expected_epoch != status["epochs"]["cutting"]
        or journal_id != status["journal_id"]
    ):
        raise InputError("Le dessin a changé. Rouvrez la revue.", code="review_context_conflict")


def examine(root, expected_context, expected_epoch, journal_id, item_ids, examined):
    """Record one point, or several of them read together, in a single save.

    Every point keeps its own identifier in the record: a group is a shorter gesture, not a wider approval.
    """
    if type(examined) is not bool:
        raise InputError("Choix d’examen incompatible", code="schema")
    named = [item_ids] if isinstance(item_ids, str) else item_ids
    if not isinstance(named, list) or not named or not all(isinstance(item, str) for item in named):
        raise InputError("Observations à examiner incompatibles", code="schema")
    if len(set(named)) != len(named):
        raise InputError("Observation citée deux fois", code="schema")
    with projects.project_writer(root) as root:
        context, status, project, items = _current(root)
        _expected(context, status, expected_context, expected_epoch, journal_id)
        required = {item["id"] for item in items}
        if not set(named) <= required:
            raise InputError("Observation d’une autre revue", code="review_context_conflict")
        records = validate_history(project)
        row = records[-1] if records else None
        if row is not None and row["journal_id"] == status["journal_id"] and not _published(root, row):
            raise InputError("Revue enregistrée à vérifier.", code="review_context")
        if row is None or not _matches(row, context, status) or row["decision"] is not None:
            if len(records) >= MAX_REVIEWS:
                raise InputError("Historique de revue plein ; copies conservées.", code="review_context")
            row = {
                "schema_version": 1,
                "kind": "CuttingReview",
                "context_sha256": context["context_sha256"],
                "matrix_version": context["matrix_version"],
                "journal_id": status["journal_id"],
                "epoch": status["epochs"]["cutting"],
                "publication_sequence": status["sequence"] + 1,
                "examined": [],
                "decision": None,
            }
            project.setdefault(FIELD, []).append(row)
        elif not set(row["examined"]) <= required:
            raise InputError("Observations enregistrées incompatibles.", code="review_context")
        selected = set(row["examined"])
        if examined:
            selected.update(named)
        else:
            selected.difference_update(named)
        row["examined"] = [item["id"] for item in items if item["id"] in selected]
        row["publication_sequence"] = status["sequence"] + 1
        projects.save(root, project)
        return projects.snapshot(root)


def accept(root, expected_context, expected_epoch, journal_id, expected_identity=None):
    from . import review_people, review_actions

    with projects.project_writer(root) as root:
        context, status, project, items = _current(root)
        _expected(context, status, expected_context, expected_epoch, journal_id)
        records = validate_history(project)
        row = records[-1] if records else None
        if (
            row is None
            or not _matches(row, context, status)
            or not _published(root, row)
            or set(row["examined"]) != {item["id"] for item in items}
        ):
            raise InputError("Examinez chaque panneau et chaque observation.", code="review_incomplete")
        if not context["geometry_eligible"]:
            raise InputError("Corrigez les observations bloquantes.", code="review_context")
        if row["decision"] is not None:
            raise InputError("Cette découpe a déjà été revue.", code="review_context_conflict")
        row["decision"] = {
            "status": "accepted",
            "actor_id": journal._identity(root)["actor_id"],
            "created_utc": projects.stamp(),
            "authorizes_export": False,
        }
        row["publication_sequence"] = status["sequence"] + 1
        person = review_people.active(project, expected_identity)
        review_actions.append(root, project, "cutting", "author", row, status, person)
        projects.save(root, project)
        return projects.snapshot(root)
