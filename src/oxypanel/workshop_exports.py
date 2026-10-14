"""Journalled preparation and exclusive publication; recovery never rebuilds a ZIP."""

from copy import deepcopy
import os
from pathlib import Path
import re
import stat
from uuid import uuid4

from . import projects, frozen_pieces, review_journal as journal, workshop_profile
from .mechanical_case import digest, file_digest
from .model import InputError, FutureSchema

FIELD = "workshop_exports"
MAX_EXPORTS = 32
OPERATIONS = frozenset(
    ("prepare_workshop_export", "publish_workshop_export", "cancel_workshop_export", "resume_workshop_export")
)
STATES = ("preparing", "prepared", "publishing", "published", "cancelled")
KEYS = {
    "schema_version",
    "kind",
    "purpose",
    "id",
    "directory",
    "state",
    "frozen_id",
    "frozen_manifest_sha256",
    "approval_sha256",
    "revision",
    "context",
    "prepare_request_id",
    "created_utc",
    "prepared_utc",
    "published_utc",
    "cancelled_utc",
    "archive_sha256",
    "destination",
    "publication_token",
    "destination_identity",
}


def error(message, code="review_context"):
    raise InputError(message, code=code)


def package_module():
    from . import workshop_package

    return workshop_package


def hash_value(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None


def validate_records(project):
    records = project.get(FIELD, [])
    if not isinstance(records, list) or len(records) > MAX_EXPORTS:
        error("Historique d’export incompatible ; copies conservées.")
    ids = set()
    for row in records:
        if isinstance(row, dict) and type(row.get("schema_version")) is int and row["schema_version"] > 1:
            raise FutureSchema("Préparation d’export future conservée")
        if (
            not isinstance(row, dict)
            or set(row) != KEYS
            or type(row["schema_version"]) is not int
            or row["schema_version"] != 1
            or row["kind"] != "WorkshopExport"
            or row["purpose"] != frozen_pieces.PURPOSE
            or row["state"] not in STATES
            or not isinstance(row["id"], str)
            or not re.fullmatch("export-[a-f0-9]{32}", row["id"])
            or row["id"] in ids
            or row["directory"] != "workshop-exports/" + row["id"]
            or not isinstance(row["frozen_id"], str)
            or not re.fullmatch("frozen-[a-f0-9]{32}", row["frozen_id"])
            or any(not hash_value(row[k]) for k in ("frozen_manifest_sha256", "approval_sha256"))
            or not isinstance(row["revision"], str)
            or not row["revision"]
            or not isinstance(row["created_utc"], str)
            or not row["created_utc"]
        ):
            error("Préparation d’export incompatible ; copie conservée.")
        ids.add(row["id"])
        context = row["context"]
        if (
            not isinstance(context, dict)
            or set(context) != {"journal_id", "epochs", "relevance_sha256", "decisions_sha256", "profile_sha256"}
            or not isinstance(context["journal_id"], str)
            or any(not hash_value(context[k]) for k in ("relevance_sha256", "decisions_sha256", "profile_sha256"))
        ):
            error("Contexte d’export incompatible.")
        journal._epochs(context["epochs"])
        journal._id(context["journal_id"], "journal")
        if row["prepare_request_id"] is not None:
            journal._request_id(row["prepare_request_id"])
        for k in ("prepared_utc", "published_utc", "cancelled_utc"):
            if row[k] is not None and (not isinstance(row[k], str) or not row[k]):
                error("Date d’export incompatible.")
        if row["archive_sha256"] is not None and not hash_value(row["archive_sha256"]):
            error("Empreinte d’export incompatible.")
        if (row["destination"] is None) != (row["publication_token"] is None):
            error("Publication d’export incompatible.")
        if row["destination"] is not None and (
            not isinstance(row["destination"], str)
            or not Path(row["destination"]).is_absolute()
            or Path(row["destination"]).suffix.lower() != ".zip"
            or not isinstance(row["publication_token"], str)
            or not re.fullmatch("[a-f0-9]{32}", row["publication_token"])
        ):
            error("Destination d’export incompatible.")
        identity = row["destination_identity"]
        if identity is not None and (
            not isinstance(identity, dict)
            or set(identity) != {"device", "inode"}
            or any(not isinstance(v, str) or not re.fullmatch("[0-9]{1,30}", v) for v in identity.values())
        ):
            error("Identité de fichier exporté incompatible.")
        state = row["state"]
        if (
            (
                state == "preparing"
                and any(row[k] is not None for k in ("archive_sha256", "prepared_utc", "destination"))
            )
            or (
                state in ("prepared", "publishing", "published")
                and (row["archive_sha256"] is None or row["prepared_utc"] is None)
            )
            or (state == "prepared" and row["destination"] is not None)
            or (state in ("publishing", "published") and row["destination"] is None)
            or (state == "published") != (row["published_utc"] is not None and identity is not None)
            or (state == "cancelled") != (row["cancelled_utc"] is not None)
            or (state != "published" and (row["published_utc"] is not None or identity is not None))
        ):
            error("Étapes d’export incohérentes.")
    return records


def context(root, project):
    # No journal.inspect()/snapshot here: this is also used by pending-command inspection.
    history = journal._history(root)
    identity = history["identity"]
    return {
        "journal_id": identity["journal_id"],
        "epochs": deepcopy(history["epochs"]),
        "relevance_sha256": digest(journal._relevance(project)),
        "decisions_sha256": digest(
            {k: project.get(k) for k in ("cutting_review_history", "dossier_review_history", "review_actions")}
        ),
        "profile_sha256": workshop_profile.load(root)["etag"],
    }


def archive_path(root, row):
    return journal._safe(root, row["directory"] + "/package.zip")


def verified_archive(root, row):
    result = package_module().inspect(archive_path(root, row), row["archive_sha256"])
    if (
        result["frozen_manifest_sha256"] != row["frozen_manifest_sha256"]
        or result["approval_sha256"] != row["approval_sha256"]
        or result["revision"] != row["revision"]
    ):
        error("Le paquet préparé concerne d’autres pièces.")
    return result


def identity(path):
    data = Path(path).lstat()
    if not stat.S_ISREG(data.st_mode):
        error("Destination remplacée ou indisponible.")
    return {"device": str(data.st_dev), "inode": str(data.st_ino)}


def temporary_path(row):
    return Path(row["destination"]).parent / (".acier-export-" + row["id"] + "-" + row["publication_token"] + ".zip")


def publication_proof(row):
    destination, temporary = Path(row["destination"]), temporary_path(row)
    if row["state"] == "published":
        return (
            identity(destination) == row["destination_identity"] and file_digest(destination) == row["archive_sha256"]
        )
    if identity(temporary) is None or file_digest(temporary) != row["archive_sha256"]:
        return False
    if destination.exists() or destination.is_symlink():
        return identity(destination) == identity(temporary) and file_digest(destination) == row["archive_sha256"]
    return True


def row_for(project, identifier, expected=None):
    row = next((r for r in validate_records(project) if r["id"] == identifier), None)
    if row is None or (expected is not None and digest(row) != expected):
        error("La préparation a changé. Actualisez le dossier.", "review_context_conflict")
    return row


def guard_current(root, project, row):
    if context(root, project) != row["context"]:
        error("Le dossier a changé. Reprenez les revues avant de télécharger.", "review_context_conflict")
    # Validate current referenced source/report bytes, not just JSON declarations.
    if file_digest(projects.local_file(root, project["source"]["path"])) != project["source"]["sha256"]:
        error("La source a changé ; reprenez les revues.", "review_context_conflict")
    projects.active(root, project)
    frozen_pieces.inspect(
        root / next(r["directory"] for r in frozen_pieces.validate_refs(project) if r["id"] == row["frozen_id"]),
        row["frozen_manifest_sha256"],
    )


def prepare(root, frozen_id, expected_manifest):
    from .worker_execution import owned_request_id

    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        if len(validate_records(project)) >= MAX_EXPORTS:
            error("Historique d’export plein ; copies conservées.")
        reference = next((r for r in frozen_pieces.validate_refs(project) if r["id"] == frozen_id), None)
        offer = frozen_pieces.preparation(root)
        if (
            reference is None
            or reference["manifest_sha256"] != expected_manifest
            or offer["state"] != "ready"
            or reference["approval_sha256"] != offer["approval_sha256"]
            or reference["revision"] != offer["revision"]
        ):
            error("Les pièces ne correspondent plus aux deux revues courantes.", "review_context_conflict")
        identifier = "export-" + uuid4().hex
        row = {
            "schema_version": 1,
            "kind": "WorkshopExport",
            "purpose": frozen_pieces.PURPOSE,
            "id": identifier,
            "directory": "workshop-exports/" + identifier,
            "state": "preparing",
            "frozen_id": frozen_id,
            "frozen_manifest_sha256": expected_manifest,
            "approval_sha256": reference["approval_sha256"],
            "revision": reference["revision"],
            "context": context(root, project),
            "prepare_request_id": owned_request_id(),
            "created_utc": projects.stamp(),
            "prepared_utc": None,
            "published_utc": None,
            "cancelled_utc": None,
            "archive_sha256": None,
            "destination": None,
            "publication_token": None,
            "destination_identity": None,
        }
        project.setdefault(FIELD, []).append(row)
        projects.save(root, project)
        journal._checkpoint("workshop_preparation_registered")
        directory = journal._safe(root, row["directory"])
        directory.parent.mkdir(exist_ok=True)
        journal._sync(root)
        directory.mkdir(exist_ok=False)
        journal._sync(directory.parent)
        package_module().export(root / reference["directory"], expected_manifest, str(directory / "package.zip"))
        journal._checkpoint("workshop_archive_staged")
        return finish_preparation(root, identifier)


def finish_preparation(root, identifier):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        row = row_for(project, identifier)
        if row["state"] not in ("preparing", "prepared"):
            error("Cette préparation ne peut pas être terminée.")
        guard_current(root, project, row)
        result = verified_archive(root, row)
        if row["state"] == "preparing":
            row.update(state="prepared", archive_sha256=result["sha256"], prepared_utc=projects.stamp())
            projects.save(root, project)
            journal._checkpoint("workshop_preparation_committed")
        return projects.snapshot(root)


def publish(root, identifier, expected_record, destination):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        row = row_for(project, identifier, expected_record)
        if row["state"] != "prepared":
            error("Terminez la préparation avant de télécharger.")
        guard_current(root, project, row)
        verified_archive(root, row)
        if not isinstance(destination, str) or not destination.strip():
            error("Destination ZIP requise.")
        requested = Path(destination).expanduser()
        if requested.is_symlink():
            error("Destination déjà présente ; lien conservé.")
        target = requested.resolve()
        if (
            target.suffix.lower() != ".zip"
            or target.is_relative_to(root)
            or target.exists()
            or not target.parent.is_dir()
        ):
            error("Choisissez un nouveau fichier ZIP hors du projet.")
        row.update(state="publishing", destination=str(target), publication_token=uuid4().hex)
        projects.save(root, project)
        journal._checkpoint("workshop_publication_registered")
        with archive_path(root, row).open("rb") as stream:
            value = stream.read(package_module().MAX_BYTES + frozen_pieces.MAX_FILE_BYTES + 1)
        if package_module().sha(value) != row["archive_sha256"]:
            error("Le paquet a changé pendant le téléchargement.")
        temporary = temporary_path(row)
        with temporary.open("xb") as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        journal._sync(temporary.parent)
        journal._checkpoint("workshop_external_staged")
        return finish_publication(root, identifier)


def finish_publication(root, identifier):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        row = row_for(project, identifier)
        if row["state"] not in ("publishing", "published"):
            error("Cette publication ne peut pas être terminée.")
        guard_current(root, project, row)
        verified_archive(root, row)
        if not publication_proof(row):
            error("Le fichier de destination ne correspond pas à cette publication.", "review_context_conflict")
        destination, temporary = Path(row["destination"]), temporary_path(row)
        if row["state"] == "publishing":
            if not destination.exists():
                try:
                    os.link(temporary, destination)
                except FileExistsError:
                    error("Destination créée par une autre action ; fichier conservé.", "review_context_conflict")
                journal._sync(destination.parent)
            journal._checkpoint("workshop_external_published")
            if not publication_proof(row):
                error("Le fichier publié a changé.", "review_context_conflict")
            row.update(state="published", destination_identity=identity(destination), published_utc=projects.stamp())
            projects.save(root, project)
            journal._checkpoint("workshop_export_committed")
        if temporary.exists() and not temporary.is_symlink() and identity(temporary) == row["destination_identity"]:
            temporary.unlink()
            journal._sync(temporary.parent)
        return projects.snapshot(root)


def cancel(root, identifier, expected_record):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        row = row_for(project, identifier, expected_record)
        if row["state"] == "published":
            error("Le fichier est déjà publié ; sa copie reste conservée.")
        if row["state"] != "cancelled":
            row.update(state="cancelled", cancelled_utc=projects.stamp())
            projects.save(root, project)
        return projects.snapshot(root)


def resume(root, identifier, expected_record):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        row = row_for(project, identifier, expected_record)
        if row["state"] in ("preparing", "prepared"):
            return finish_preparation(root, identifier)
        if row["state"] in ("publishing", "published"):
            return finish_publication(root, identifier)
        error("Cette préparation est arrêtée ; ses copies restent conservées.")


def pending_row(root, intent):
    _, project = projects.load(root)
    payload = intent["payload"]
    if payload["operation"] == "prepare_workshop_export":
        return project, next(
            (r for r in validate_records(project) if r["prepare_request_id"] == intent["request_id"]), None
        )
    return project, next((r for r in validate_records(project) if r["id"] == payload.get("export_id")), None)


def pending_can_finish(root, intent):
    try:
        project, row = pending_row(root, intent)
        if row is None:
            return False
        guard_current(root, project, row)
        verified_archive(root, row)
        return (
            intent["payload"]["operation"] == "prepare_workshop_export" and row["state"] in ("preparing", "prepared")
        ) or (
            intent["payload"]["operation"] == "publish_workshop_export"
            and row["state"] in ("publishing", "published")
            and publication_proof(row)
        )
    except (InputError, OSError, ValueError, StopIteration):
        return False


def finish_pending(root, intent):
    if not pending_can_finish(root, intent):
        error("La copie préparée ne peut pas être terminée ; conservez-la sans la relancer.")
    _, row = pending_row(root, intent)
    return (
        finish_preparation(root, row["id"])
        if intent["payload"]["operation"] == "prepare_workshop_export"
        else finish_publication(root, row["id"])
    )


def describe(root, project=None):
    if project is None:
        root, project = projects.load(root)
    rows = []
    for row in validate_records(project):
        current, issue = False, None
        try:
            guard_current(root, project, row)
            verified_archive(root, row)
            current = row["state"] == "prepared" or (row["state"] == "published" and publication_proof(row))
            if row["state"] == "published" and not current:
                issue = "Le fichier exporté ne correspond plus à cette copie."
        except (InputError, OSError, ValueError, StopIteration):
            issue = "Préparation interrompue, ancienne ou modifiée. Vérifiez les revues et les fichiers."
        rows.append(
            {
                "id": row["id"],
                "state": row["state"],
                "record_sha256": digest(row),
                "revision": row["revision"],
                "archive_sha256": row["archive_sha256"],
                "destination": row["destination"],
                "current": current,
                "issue": issue,
            }
        )
    return {"schema_version": 1, "kind": "WorkshopExports", "entries": rows, "authorizes_export": False}
