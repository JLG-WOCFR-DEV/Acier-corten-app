"""Published authorship, optional second reading, and explicit revocation."""

from copy import deepcopy
import re
from . import projects, review_people, review_journal as journal
from .mechanical_case import digest
from .model import FutureSchema, InputError

FIELD = "review_actions"
MAX_ACTIONS = 1024


def validate(project):
    actions = project.get(FIELD, [])
    if not isinstance(actions, list) or len(actions) > MAX_ACTIONS:
        raise InputError("Historique d’auteurs incompatible.", code="review_context")
    for row in actions:
        if isinstance(row, dict) and type(row.get("schema_version")) is int and row["schema_version"] > 1:
            raise FutureSchema("Historique d’auteurs futur conservé")
        if (
            not isinstance(row, dict)
            or set(row)
            != {
                "schema_version",
                "kind",
                "scope",
                "action",
                "record_sha256",
                "identity_id",
                "declared_name",
                "created_utc",
                "actor_id",
                "publication_sequence",
                "require_second_reviewer",
                "authorizes_export",
            }
            or type(row["schema_version"]) is not int
            or row["schema_version"] != 1
            or row["kind"] != "ReviewAction"
            or row["scope"] not in ("cutting", "dossier")
            or row["action"] not in ("author", "second_review", "revoke")
            or not isinstance(row["record_sha256"], str)
            or not re.fullmatch(r"[a-f0-9]{64}", row["record_sha256"])
            or type(row["publication_sequence"]) is not int
            or not 1 <= row["publication_sequence"] <= journal.MAX_EVENTS
            or type(row["require_second_reviewer"]) is not bool
            or row["authorizes_export"] is not False
            or not isinstance(row["actor_id"], str)
            or not re.fullmatch(r"actor-[a-f0-9]{32}", row["actor_id"])
            or not isinstance(row["created_utc"], str)
            or not row["created_utc"]
        ):
            raise InputError("Action de revue incompatible ; copie conservée.", code="review_context")
        review_people.person_id(row["identity_id"])
        review_people.name(row["declared_name"])
    return actions


def append(root, project, scope, action, record, status, person, required=False):
    actions = validate(project)
    if len(actions) >= MAX_ACTIONS:
        raise InputError("Historique de revue plein ; copies conservées.", code="review_context")
    row = {
        "schema_version": 1,
        "kind": "ReviewAction",
        "scope": scope,
        "action": action,
        "record_sha256": digest(record),
        "identity_id": person["id"],
        "declared_name": person["name"],
        "created_utc": projects.stamp(),
        "actor_id": journal._identity(root)["actor_id"],
        "publication_sequence": status["sequence"] + 1,
        "require_second_reviewer": required,
        "authorizes_export": False,
    }
    project.setdefault(FIELD, []).append(row)
    return row


def published(root, action, history):
    index = action["publication_sequence"] - 1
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
    return action in saved.get(FIELD, []) and action["actor_id"] == history["identity"]["actor_id"]


def participants(root, project, scope, record):
    selected = [a for a in validate(project) if a["scope"] == scope and a["record_sha256"] == digest(record)]
    history = journal._history(root)
    valid = all(published(root, a, history) for a in selected)
    authors = [a for a in selected if a["action"] == "author"]
    seconds = [a for a in selected if a["action"] == "second_review"]
    revocations = [a for a in selected if a["action"] == "revoke"]
    author = authors[0] if len(authors) == 1 else None
    second = seconds[0] if len(seconds) == 1 else None
    revocation = revocations[0] if len(revocations) == 1 else None
    valid = valid and len(authors) <= 1 and len(seconds) <= 1 and len(revocations) <= 1
    valid = valid and (second is None or author is not None and second["identity_id"] != author["identity_id"])
    if author and record["decision"]:
        valid = valid and author["actor_id"] == record["decision"]["actor_id"]
        valid = valid and author["publication_sequence"] == record["publication_sequence"]
    return {
        "author": deepcopy(author),
        "second_review": deepcopy(second),
        "revocation": deepcopy(revocation),
        "valid": valid,
    }


def empty_summary():
    return {
        "author": None,
        "second_review": None,
        "can_second_review": False,
        "can_revoke": False,
        "record_sha256": None,
    }


def apply_summary(root, project, scope, record, state, matched):
    """Only a published declared author can satisfy a new current decision."""
    roles = participants(root, project, scope, record) if record and record["decision"] else None
    summary = empty_summary()
    reason = None
    if roles:
        summary.update(author=roles["author"], second_review=roles["second_review"], record_sha256=digest(record))
        own = record["journal_id"] == journal._identity(root)["journal_id"]
        if own and not roles["valid"]:
            state, reason = "invalid", "Historique de relecture à vérifier."
        elif own and roles["revocation"] and state not in ("blocked", "invalid"):
            state, reason = "revoked", "Revue retirée ; examinez à nouveau les points courants."
        elif matched and state == "accepted":
            required = scope == "dossier" and review_people.describe(project)["value"]["require_second_reviewer"]
            if not roles["author"]:
                state, reason = "stale", "Ancienne revue sans nom déclaré ; reprenez son examen."
            elif roles["author"]["require_second_reviewer"] != required:
                state, reason = "stale", "La politique de relecture a changé."
            elif required and roles["second_review"] is None:
                state, reason = "awaiting_reviewer", "Une autre identité doit relire le dossier."
        if matched and state in ("accepted", "awaiting_reviewer") and roles["author"]:
            try:
                person = review_people.active(project)
                summary["can_second_review"] = (
                    roles["second_review"] is None and person["id"] != roles["author"]["identity_id"]
                )
                summary["can_revoke"] = True
            except InputError:
                pass
    return state, summary, reason


def engine(scope):
    from . import cutting_review, dossier_review

    if scope not in ("cutting", "dossier"):
        raise InputError("Revue inconnue.", code="schema")
    return cutting_review if scope == "cutting" else dossier_review


def act(root, scope, action, context, epoch, journal_id, record_sha256, identity_etag):
    with projects.project_writer(root) as root:
        review = engine(scope)
        current = review.describe(root)
        if (
            not current["context"]
            or current["context"]["context_sha256"] != context
            or type(epoch) is not int
            or current["epoch"] != epoch
            or current["journal_id"] != journal_id
        ):
            raise InputError("La revue a changé. Rouvrez-la.", code="review_context_conflict")
        if action not in ("second_review", "revoke") or not current["can_" + action]:
            raise InputError("Cette relecture exige une autre identité ou une revue courante.", code="review_identity")
        _, project = projects.load(root)
        row = review.validate_history(project)[-1]
        if digest(row) != record_sha256:
            raise InputError("La décision a changé. Rouvrez la revue.", code="review_context_conflict")
        person = review_people.active(project, identity_etag)
        status = journal.inspect(root)
        author = current["author"]
        append(root, project, scope, action, row, status, person, author["require_second_reviewer"])
        projects.save(root, project)
        return projects.snapshot(root)


def inspect_history(root, scope):
    with projects.project_writer(root) as root:
        review = engine(scope)
        _, project = projects.load(root)
        shown = review.describe(root)
        current = review.validate_history(project)[-1:] if shown["status"] in ("accepted", "awaiting_reviewer") else []
        rows = []
        for record in review.validate_history(project):
            if record["decision"] is None:
                continue
            roles = participants(root, project, scope, record)
            own = record["journal_id"] == journal._identity(root)["journal_id"]
            rows.append(
                {
                    "record_sha256": digest(record),
                    "context_sha256": record["context_sha256"],
                    "decision": deepcopy(record["decision"]),
                    "author": roles["author"],
                    "second_review": roles["second_review"],
                    "revocation": roles["revocation"],
                    "publication_verified": own and roles["valid"] and review._published(root, record),
                    "state": "historical"
                    if not own
                    else "invalid"
                    if not roles["valid"]
                    else "revoked"
                    if roles["revocation"]
                    else "current"
                    if record in current
                    else "historical",
                }
            )
        return {"scope": scope, "records": rows, "authorizes_export": False}
