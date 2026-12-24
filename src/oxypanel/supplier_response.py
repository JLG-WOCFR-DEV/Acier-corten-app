"""Oxymax's dated reply to one declared transmission, and the explicit copy of its rules.

A reply is bound to the transmission it answers: its export, archive and revision. It
proves nothing about another revision. The rules it confirms stay in the reply until a
person copies them into the workshop profile, which is a separate, explicit step.
"""

from datetime import date
import re
from uuid import uuid4

from . import frozen_pieces, projects, workshop_profile as profiles
from .mechanical_case import read_json
from .model import InputError

FIELD = "supplier_responses"
KEYS = {
    "schema_version",
    "kind",
    "id",
    "transmission_id",
    "export_id",
    "archive_sha256",
    "revision",
    "recorded_utc",
    "response_date",
    "reference",
    "quantity",
    "decision",
    "reservations",
    "confirmed_rules",
}
DECISIONS = ("accepted", "accepted_with_reservations", "refused")
DECISION_LABELS = {
    "accepted": "acceptée",
    "accepted_with_reservations": "acceptée avec réserves",
    "refused": "refusée",
}
PROFILE_VERSION = 7
MAX_RESPONSES = 64


def _refuse(message):
    raise InputError(message, code="supplier_response")


def _text(value, label, maximum, required):
    if not isinstance(value, str) or len(value) > maximum or any(ord(c) < 32 and c not in "\n\t" for c in value):
        _refuse(f"{label} : texte d’au plus {maximum} caractères requis.")
    value = value.strip()
    if required and not value:
        _refuse(f"{label} requis.")
    return value


def _rules(value):
    labels = profiles.fields(PROFILE_VERSION)
    if not isinstance(value, dict) or len(value) > len(labels):
        _refuse("Règles confirmées incompatibles.")
    rules = {}
    for key, rule in value.items():
        if key not in labels:
            _refuse("Règle atelier inconnue.")
        if not isinstance(rule, dict) or set(rule) != {"value", "measurement"}:
            _refuse(f"{labels[key]} : valeur et mesure requises.")
        measurement = profiles.measurement(rule["measurement"], key, PROFILE_VERSION)
        if key in profiles.measured_fields(PROFILE_VERSION) and measurement is None:
            _refuse(f"{labels[key]} : valeur chiffrée requise.")
        rules[key] = {"value": _text(rule["value"], labels[key], 2000, True), "measurement": measurement}
    return rules


def _response_date(value, declared_utc):
    try:
        parsed = date.fromisoformat(value)
        valid = parsed.isoformat() == value
    except (TypeError, ValueError):
        valid = False
    if not valid:
        _refuse("Date de la réponse AAAA-MM-JJ requise.")
    if parsed > date.today():
        _refuse("La date de la réponse est dans le futur.")
    if value < declared_utc[:10]:
        _refuse("La réponse ne peut pas précéder l’envoi déclaré.")
    return value


def _fields(declaration, fields):
    decision = fields.get("decision")
    if decision not in DECISIONS:
        _refuse("Décision inconnue : acceptée, acceptée avec réserves ou refusée.")
    quantity = fields.get("quantity")
    if type(quantity) is not int or not 1 <= quantity <= 100000:
        _refuse("Quantité entière entre 1 et 100 000 requise.")
    return {
        "response_date": _response_date(fields.get("response_date"), declaration["declared_utc"]),
        "reference": _text(fields.get("reference"), "Référence de la réponse", 120, True),
        "quantity": quantity,
        "decision": decision,
        "reservations": _text(
            fields.get("reservations", ""),
            "Réserves ou motif du refus",
            2000,
            decision != "accepted",
        ),
        "confirmed_rules": _rules(fields.get("confirmed_rules", {})),
    }


def validate(project):
    records = project.get(FIELD, [])
    if not isinstance(records, list) or len(records) > MAX_RESPONSES:
        _refuse("Historique des réponses fournisseur incompatible ; copie conservée.")
    declarations = {r["id"]: r for r in project.get("workshop_transmissions", [])}
    revisions = {r["id"]: r["revision"] for r in project.get("workshop_exports", [])}
    ids = set()
    for r in records:
        if (
            not isinstance(r, dict)
            or set(r) != KEYS
            or type(r["schema_version"]) is not int
            or r["schema_version"] != 1
            or r["kind"] != "SupplierResponse"
            or not isinstance(r["id"], str)
            or not re.fullmatch("response-[a-f0-9]{32}", r["id"])
            or r["id"] in ids
            or r["transmission_id"] not in declarations
            or declarations[r["transmission_id"]]["export_id"] != r["export_id"]
            or declarations[r["transmission_id"]]["archive_sha256"] != r["archive_sha256"]
            or revisions.get(r["export_id"]) != r["revision"]
            or not isinstance(r["recorded_utc"], str)
            or not r["recorded_utc"]
        ):
            _refuse("Réponse fournisseur incompatible ; copie conservée.")
        fields = _fields(declarations[r["transmission_id"]], r)
        if any(fields[k] != r[k] for k in fields):
            _refuse("Réponse fournisseur incompatible ; copie conservée.")
        ids.add(r["id"])
    return records


def _source(record, supplier="Oxymax"):
    return f"Réponse {supplier} réf. {record['reference']} du {record['response_date']} ({record['id']})"


def _supplier(project, record):
    """Who the answered dossier was declared sent to, in the words of the decision sheet."""
    from .decision_sheet import workshop_named

    sent = next(r for r in project["workshop_transmissions"] if r["id"] == record["transmission_id"])
    return workshop_named(sent["recipient"])[0]


def _applied(record, profile, supplier):
    """Rules of this reply that the workshop profile holds as confirmed from it."""
    if profile is None:
        return []
    rules = profile["rules"]
    return [
        key
        for key, rule in record["confirmed_rules"].items()
        if key in rules
        and rules[key]["status"] == "confirmed"
        # Before the workshop was named, every reply was written as Oxymax's.
        and rules[key]["source"] in (_source(record, supplier), _source(record))
        and rules[key]["value"] == rule["value"]
        and rules[key].get("measurement") == rule["measurement"]
    ]


def describe(project, delivery, profile=None):
    records = validate(project)
    current = {
        (row["export_id"], row["archive_sha256"]) for row in (delivery or {}).get("entries", []) if row["current"]
    }
    entries = []
    for record in records:
        supplier = _supplier(project, record)
        applied = _applied(record, profile, supplier)
        entries.append(
            {
                **record,
                "supplier": supplier,
                "current": (record["export_id"], record["archive_sha256"]) in current,
                "rules_applied": applied,
                "rules_pending": [key for key in record["confirmed_rules"] if key not in applied],
            }
        )
    return {"schema_version": 1, "kind": "SupplierResponses", "entries": entries}


def record(root, transmission_id, expected_archive, fields):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        declaration = next(
            (r for r in project.get("workshop_transmissions", []) if r["id"] == transmission_id), None
        )
        if declaration is None or declaration["archive_sha256"] != expected_archive:
            raise InputError(
                "Cette transmission a changé. Actualisez le dossier avant d’enregistrer la réponse.",
                code="review_context_conflict",
            )
        export = next(r for r in project["workshop_exports"] if r["id"] == declaration["export_id"])
        response = {
            "schema_version": 1,
            "kind": "SupplierResponse",
            "id": "response-" + uuid4().hex,
            "transmission_id": transmission_id,
            "export_id": declaration["export_id"],
            "archive_sha256": declaration["archive_sha256"],
            "revision": export["revision"],
            "recorded_utc": projects.stamp(),
            **_fields(declaration, fields),
        }
        existing = validate(project)
        if len(existing) >= MAX_RESPONSES:
            _refuse(f"Au plus {MAX_RESPONSES} réponses par projet.")
        project.setdefault(FIELD, []).append(response)
        validate(project)
        projects.save(root, project)
        return projects.snapshot(root)


def _sent(root, project, response):
    """The workshop named in the dossier that was sent, and its grade, thickness and process."""
    export = next(r for r in project["workshop_exports"] if r["id"] == response["export_id"])
    reference = next(r for r in project["frozen_pieces"] if r["id"] == export["frozen_id"])
    folder = projects.local_file(root, reference["directory"])
    frozen_pieces.inspect(folder, reference["manifest_sha256"])
    inputs = read_json(folder / "inputs.json")
    brief = read_json(folder / "cutting-brief.json") if (folder / "cutting-brief.json").exists() else None
    profile = inputs["workshop"]["profile"]
    return profile["name"], profiles.project_scope(profile, inputs, brief)


def apply_rules(root, response_id, expected, confirmed_by):
    """Copy the rules a reply confirmed into the workshop profile, as confirmed by a named person."""
    confirmed_by = _text(confirmed_by, "Personne qui valide", 120, True)
    root, project = projects.load(root)
    response = next((r for r in validate(project) if r["id"] == response_id), None)
    if response is None:
        _refuse("Réponse introuvable. Actualisez le dossier.")
    if not response["confirmed_rules"]:
        _refuse("Cette réponse ne confirme aucune règle atelier.")
    profile = profiles.upgrade_v7(profiles.load(root)["profile"])
    sender, scope = _sent(root, project, response)
    sender = sender or "Oxymax"
    if profile["name"] and profiles.supplier_key(profile["name"]) != profiles.supplier_key(sender):
        _refuse(f"Cette réponse vaut pour {sender}. Le profil atelier est au nom de {profile['name']} : ses règles ne changent pas.")
    rules = dict(profile["rules"])
    for key, rule in response["confirmed_rules"].items():
        rules[key] = {
            "value": rule["value"],
            "source": _source(response, _supplier(project, response)),
            "date": response["response_date"],
            "status": "confirmed",
            "confirmed_by": confirmed_by,
            "measurement": rule["measurement"],
            "domain": None,
        }
    updated = {**profile, "name": profile["name"] or sender, "rules": rules}
    # save() checks the expected etag, so a profile edited meanwhile is refused, not overwritten.
    return profiles.save(root, expected, updated, scope=scope)
