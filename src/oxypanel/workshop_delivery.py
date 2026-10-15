"""Manual transmission declarations, distinct from download and connector receipts."""

from uuid import uuid4
import re
from . import projects, workshop_exports as exports
from .model import InputError, FutureSchema

FIELD = "workshop_transmissions"
KEYS = {
    "schema_version",
    "kind",
    "id",
    "state",
    "source",
    "export_id",
    "archive_sha256",
    "recipient",
    "channel",
    "declared_utc",
    "connector_receipt",
    "received",
    "accepted",
}


def validate(project):
    records = project.get(FIELD, [])
    if not isinstance(records, list) or len(records) > 128:
        raise InputError("Historique de transmission incompatible ; copies conservées.")
    jobs = {r["id"]: r for r in exports.validate_records(project)}
    ids = set()
    for r in records:
        if isinstance(r, dict) and (
            (type(r.get("schema_version")) is int and r["schema_version"] > 1) or r.get("state") == "sent_confirmed"
        ):
            raise FutureSchema("Transmission de connecteur non prise en charge ; copie conservée")
        if (
            not isinstance(r, dict)
            or set(r) != KEYS
            or type(r["schema_version"]) is not int
            or r["schema_version"] != 1
            or r["kind"] != "WorkshopTransmissionDeclaration"
            or not isinstance(r["id"], str)
            or not re.fullmatch("transmission-[a-f0-9]{32}", r["id"])
            or r["id"] in ids
            or r["state"] != "sent_declared"
            or r["source"] != "local_declaration"
            or not isinstance(r["export_id"], str)
            or r["export_id"] not in jobs
            or not exports.hash_value(r["archive_sha256"])
            or jobs[r["export_id"]]["archive_sha256"] != r["archive_sha256"]
            or not isinstance(r["recipient"], str)
            or not r["recipient"].strip()
            or len(r["recipient"]) > 240
            or any(ord(c) < 32 or ord(c) == 127 for c in r["recipient"])
            or r["channel"] not in ("email", "manual")
            or not isinstance(r["declared_utc"], str)
            or not r["declared_utc"]
            or r["connector_receipt"] is not None
            or r["received"] != "not_confirmed"
            or r["accepted"] != "not_confirmed"
        ):
            raise InputError("Déclaration de transmission incompatible ; copie conservée.")
        ids.add(r["id"])
    return records


def describe(project, projection):
    records = validate(project)
    rows = []
    for row in projection["entries"]:
        declaration = next(
            (
                r
                for r in reversed(records)
                if r["export_id"] == row["id"] and r["archive_sha256"] == row["archive_sha256"]
            ),
            None,
        )
        rows.append(
            {
                "export_id": row["id"],
                "archive_sha256": row["archive_sha256"],
                "current": row["current"],
                "state": "sent_declared" if declaration else "prepared",
                "declaration": declaration,
                "connector_receipt": None,
                "received": "not_confirmed",
                "accepted": "not_confirmed",
            }
        )
    return {"schema_version": 1, "kind": "WorkshopDelivery", "entries": rows, "authorizes_export": False}


def declare(root, identifier, expected_record, expected_archive, recipient, channel):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        row = exports.row_for(project, identifier, expected_record)
        exports.guard_current(root, project, row)
        exports.verified_archive(root, row)
        if (
            row["state"] != "published"
            or not exports.publication_proof(row)
            or row["archive_sha256"] != expected_archive
        ):
            raise InputError(
                "Téléchargez la copie courante avant de déclarer sa transmission.", code="review_context_conflict"
            )
        declaration = {
            "schema_version": 1,
            "kind": "WorkshopTransmissionDeclaration",
            "id": "transmission-" + uuid4().hex,
            "state": "sent_declared",
            "source": "local_declaration",
            "export_id": identifier,
            "archive_sha256": expected_archive,
            "recipient": recipient.strip() if isinstance(recipient, str) else recipient,
            "channel": channel,
            "declared_utc": projects.stamp(),
            "connector_receipt": None,
            "received": "not_confirmed",
            "accepted": "not_confirmed",
        }
        existing = validate(project)
        if existing and all(
            existing[-1][k] == declaration[k] for k in ("export_id", "archive_sha256", "recipient", "channel")
        ):
            return projects.snapshot(root)
        project.setdefault(FIELD, []).append(declaration)
        validate(project)
        projects.save(root, project)
        return projects.snapshot(root)


def summary(root, identifier, expected_archive):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        row = exports.row_for(project, identifier)
        exports.guard_current(root, project, row)
        info = exports.verified_archive(root, row)
        if row["state"] not in ("prepared", "published") or row["archive_sha256"] != expected_archive:
            raise InputError("Préparez le dossier courant avant de copier le résumé.", code="review_context_conflict")
        if row["state"] == "published" and not exports.publication_proof(row):
            raise InputError("Vérifiez le fichier téléchargé avant de copier le résumé.")
        settings = project["settings"]
        text = (
            f"Dossier atelier - {project['name']}\nRévision : {row['revision']}\n"
            f"{info['panels']} panneau(x) - {settings['panel_width_mm']:g} × {settings['panel_height_mm']:g} mm - épaisseur {settings['thickness_mm']:g} mm\n"
            f"Quantités : {', '.join(str(q) for q in info['quantities_by_panel'])}\n"
            "Dessins SVG/DXF, plan coté et déclarations inclus.\nRéception et accord atelier à confirmer.\n"
            f"Archive SHA-256 : {row['archive_sha256']}"
        )
        return {
            "schema_version": 1,
            "kind": "WorkshopDeliverySummary",
            "export_id": identifier,
            "archive_sha256": expected_archive,
            "text": text,
            "received": "not_confirmed",
            "accepted": "not_confirmed",
            "authorizes_export": False,
        }
