"""Trial coupons handed to the workshop and what was measured on them once cut.

``project.json`` keeps, for each coupon, the revision and thresholds it came from, the digests of its files and every
reading, append only. A reading never changes a rule: raising a threshold stays a decision taken in the workshop
profile, for one grade, one thickness and one process.
"""

import csv
import hashlib
import io
import json
import os
import re
import tempfile
import zipfile
from datetime import date
from pathlib import Path
from uuid import uuid4

from . import projects, trial_coupon, workshop_profile
from .cutting_workflow import prepare_project_analysis
from .dxf import write_dxf
from .dxf_check import verified
from .laser_zones import _rule
from .mechanical_case import number
from .model import InputError

FIELD = "coupons"
MAX_COUPONS = 24
MAX_READINGS = 40
FILES = {"references": "coupon-1-references", "graded": "coupon-2-series", "density": "coupon-3-densite", "bamboo": "coupon-4-bambou"}
SPECIMEN_KEYS = {"id", "piece", "quantity", "nominal", "unit", "side"}
RECORD_KEYS = {"id", "created_utc", "revision_id", "scope", "choices", "pieces", "series", "specimens", "archive_name",
               "archive_sha256", "readings"}
READING_KEYS = {"recorded_utc", "measured_on", "person", "instrument", "rows"}
ROW_KEYS = {"id", "value", "uncertainty", "observation"}
READ_ME = """Coupon d’essai
Un fichier DXF par pièce, en millimètres, contours fermés sur DECOUPE_INTERIEURE et DECOUPE_EXTERIEURE.
Aucun texte dans les contours : les repères sont sur planche.svg. Le coin coupé est en haut à gauche.
Aucune compensation du trait de coupe : les contours sont nominaux.
releve.csv : tableau à remplir après la découpe, avec une incertitude pour chaque mesure.
Les éprouvettes sous le repère sont volontaires. Ce coupon ne valide aucune règle à lui seul.
"""


def _prepare(root, choices, expected_revision):
    prepared = prepare_project_analysis(root)
    project = prepared.project
    if project["dirty"] or not project["active_revision"]:
        raise InputError("Analysez le panneau avant de préparer un coupon : ses réglages ont changé.")
    if expected_revision is not None and expected_revision != project["active_revision"]:
        raise InputError("La révision a changé : préparez de nouveau le coupon.", code="review_context_conflict")
    profile = workshop_profile.load(prepared.root)["profile"]
    scope = workshop_profile.project_scope(profile, project, prepared.brief)
    profile = workshop_profile.scoped(profile, scope)
    # Not a threshold of the analysis: read from the profile, and only when the workshop gave a figure.
    row = profile["rules"].get("inner_radius") or {}
    measured = row.get("measurement")
    radius = None
    if measured is not None:
        radius = float(measured["value"]), _rule("workshop_profile", row["status"], row.get("source", ""), row.get("date", ""))
    settings = prepared.settings
    plan = trial_coupon.build(prepared.rules, settings.thickness_mm, settings.density_kg_m3, choices, radius)
    return prepared, scope, plan


def _public(plan):
    return {**plan, "pieces": [{k: v for k, v in piece.items() if k != "geometry"} for piece in plan["pieces"]]}


def describe(root, choices, expected_revision=None):
    """The coupon as it would be written; read only."""
    prepared, scope, plan = _prepare(root, choices, expected_revision)
    return {"schema_version": 1, "kind": "TrialCoupon", "revision": prepared.project["active_revision"], "scope": scope,
            **_public(plan), "sheet_svg": trial_coupon.sheet_svg(plan), "authorizes_export": False}


def reading_table(specimens):
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    writer.writerow(["Repère", "Cote", "Nominal", "Unité", "Mesuré", "Incertitude", "Observation"])
    for row in specimens:
        writer.writerow([row["id"], row["quantity"], trial_coupon.number(row["nominal"]), row["unit"], "", "", ""])
    return ("\ufeff" + out.getvalue()).encode()


def _files(prepared, scope, plan, identifier):
    """Every file of the archive. Each DXF is read back from its own bytes before it is kept."""
    files, tolerance = {}, prepared.settings.tolerance_mm
    with tempfile.TemporaryDirectory(prefix="acier-coupon-") as work:
        for index, piece in enumerate(plan["pieces"], 1):
            path = Path(work) / (FILES[piece["key"]] + ".dxf")
            # True arcs first, plain vertices if they do not read back exactly: same order as the panels.
            for arcs in (tolerance / 4, None):
                write_dxf(path, piece["geometry"], piece["height_mm"], arc_tolerance_mm=arcs)
                try:
                    verified(path, piece["geometry"], piece["height_mm"], tolerance, f"Pièce {index} · {piece['title']}")
                    break
                except InputError:
                    if arcs is None:
                        raise
            files[path.name] = path.read_bytes()
    files["planche.svg"] = trial_coupon.sheet_svg(plan).encode()
    files["releve.csv"] = reading_table(plan["specimens"])
    files["LISEZMOI.txt"] = READ_ME.encode()
    files["coupon.json"] = json.dumps({
        "schema_version": 1, "kind": "TrialCoupon", "id": identifier, "project": prepared.project["name"],
        "revision": prepared.project["active_revision"], "scope": scope, **_public(plan),
        "sha256": {name: hashlib.sha256(value).hexdigest() for name, value in files.items()},
        "authorizes_production": False,
    }, ensure_ascii=False, indent=2, allow_nan=False).encode()
    return files


def _target(root, destination):
    if not isinstance(destination, str) or not destination.strip():
        raise InputError("Destination ZIP requise.")
    target = Path(destination).expanduser().resolve()
    if target.suffix.lower() != ".zip":
        raise InputError("L’archive doit porter l’extension .zip.")
    if target.is_relative_to(root):
        raise InputError("Enregistrez le coupon hors du dossier du projet.")
    if target.exists():
        raise InputError("Destination déjà présente ; aucun fichier remplacé.")
    if not target.parent.is_dir():
        raise InputError("Le dossier de destination doit exister.")
    return target


def export(root, destination, choices, expected_revision):
    """Write the archive outside the project, then keep what a later reading needs."""
    with projects.project_writer(root) as root:
        prepared, scope, plan = _prepare(root, choices, expected_revision)
        root, project = projects.load(root)
        records = project.setdefault(FIELD, [])
        if len(records) >= MAX_COUPONS:
            raise InputError(f"Ce projet garde déjà {MAX_COUPONS} coupons.")
        target = _target(root.resolve(), destination)
        identifier = "coupon-" + uuid4().hex
        files = _files(prepared, scope, plan, identifier)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(prefix=".acier-coupon-", suffix=".zip", dir=target.parent, delete=False) as stream:
                temporary = Path(stream.name)
                with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                    for name, value in files.items():
                        archive.writestr(name, value)
                stream.flush()
                os.fsync(stream.fileno())
            sha256 = hashlib.sha256(temporary.read_bytes()).hexdigest()
            os.link(temporary, target)
        except OSError as error:
            raise InputError(f"Coupon non enregistré : {error}. Aucun fichier existant remplacé.") from error
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        public = _public(plan)
        records.append({
            "id": identifier, "created_utc": projects.stamp(), "revision_id": project["active_revision"], "scope": scope,
            "choices": public["choices"],
            "pieces": [{"key": p["key"], "title": p["title"], "width_mm": p["width_mm"], "height_mm": p["height_mm"],
                        "dxf": FILES[p["key"]] + ".dxf",
                        "dxf_sha256": hashlib.sha256(files[FILES[p["key"]] + ".dxf"]).hexdigest()} for p in public["pieces"]],
            "series": [{k: s[k] for k in ("key", "code", "title", "unit", "threshold", "rule")} for s in public["series"]],
            "specimens": [{k: row[k] for k in SPECIMEN_KEYS} for row in public["specimens"]],
            "archive_name": target.name, "archive_sha256": sha256, "readings": [],
        })
        try:
            projects.save(root, project)
        except BaseException:
            # The archive was created just above; without its record no reading could be tied to it.
            target.unlink(missing_ok=True)
            raise
    return {"file": str(target), "sha256": sha256, "coupon_id": identifier, "authorizes_production": False,
            "project_snapshot": projects.snapshot(root)}


def _text(value, label, limit, required=True):
    text = value.strip() if isinstance(value, str) else None
    if text is None or len(text) > limit or (required and not text):
        raise InputError(f"{label} : texte de {1 if required else 0} à {limit} caractères attendu.")
    return text


def _day(value, label="Date de mesure"):
    try:
        read = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise InputError(f"{label} : jour attendu, au format AAAA-MM-JJ.") from None
    if read.isoformat() != value or read > date.today():
        raise InputError(f"{label} : jour passé ou présent attendu.")
    return value


def read_reading(value, specimens):
    """A checked reading: known specimens, a doubt beside every figure, blanks left out."""
    if not isinstance(value, dict) or set(value) != READING_KEYS - {"recorded_utc"}:
        raise InputError("Relevé du coupon : champs manquants ou inconnus.")
    if not isinstance(value["rows"], list) or not value["rows"] or len(value["rows"]) > len(specimens):
        raise InputError("Relevé du coupon : au moins une éprouvette mesurée ou commentée attendue.")
    known, seen, rows = {row["id"] for row in specimens}, set(), []
    for row in value["rows"]:
        if not isinstance(row, dict) or set(row) != ROW_KEYS or row["id"] not in known or row["id"] in seen:
            raise InputError("Relevé du coupon : éprouvette inconnue ou en double.")
        seen.add(row["id"])
        measured, doubt = row["value"], row["uncertainty"]
        if (measured is None) != (doubt is None):
            raise InputError(f"{row['id']} : indiquez la mesure et son incertitude ensemble.")
        observation = _text(row["observation"], f"{row['id']}, observation", 500, required=False)
        if measured is None and not observation:
            raise InputError(f"{row['id']} : mesure ou observation attendue.")
        if measured is not None:
            # Zero is a reading: a bridge burnt away or a slot that never opened.
            measured, doubt = number(measured, f"{row['id']}, mesure", 0, 5000), number(doubt, f"{row['id']}, incertitude", 0, 100)
            if doubt == 0:
                raise InputError(f"{row['id']} : une mesure a toujours une incertitude, même faible.")
        rows.append({"id": row["id"], "value": measured, "uncertainty": doubt, "observation": observation})
    return {"measured_on": _day(value["measured_on"]), "person": _text(value["person"], "Personne", 120),
            "instrument": _text(value["instrument"], "Instrument", 160), "rows": rows}


def measure(root, coupon_id, archive_sha256, reading):
    """Add one reading; earlier ones are never rewritten."""
    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        record = next((r for r in project.get(FIELD, []) if r["id"] == coupon_id), None)
        if record is None or record["archive_sha256"] != archive_sha256:
            raise InputError("Ce coupon n’est pas celui du projet.")
        if len(record["readings"]) >= MAX_READINGS:
            raise InputError(f"Ce coupon garde déjà {MAX_READINGS} relevés.")
        record["readings"].append({"recorded_utc": projects.stamp(), **read_reading(reading, record["specimens"])})
        projects.save(root, project)
    return {"coupon_id": coupon_id, "readings": len(record["readings"]), "rules_changed": False,
            "project_snapshot": projects.snapshot(root)}


def validate(project):
    error = InputError("Coupon d’essai enregistré illisible.", code="schema")
    records = project.get(FIELD, [])
    if not isinstance(records, list) or len(records) > MAX_COUPONS:
        raise error
    seen = set()
    for record in records:
        if (
            not isinstance(record, dict) or set(record) != RECORD_KEYS
            or not isinstance(record["id"], str) or not re.fullmatch("coupon-[a-f0-9]{32}", record["id"]) or record["id"] in seen
            or not isinstance(record["archive_sha256"], str) or not re.fullmatch("[a-f0-9]{64}", record["archive_sha256"])
            or not isinstance(record["specimens"], list) or not isinstance(record["readings"], list)
            or len(record["readings"]) > MAX_READINGS
            or any(not isinstance(row, dict) or set(row) != SPECIMEN_KEYS for row in record["specimens"])
        ):
            raise error
        seen.add(record["id"])
        trial_coupon.read_choices(record["choices"])
        for reading in record["readings"]:
            if not isinstance(reading, dict) or set(reading) != READING_KEYS or not isinstance(reading["recorded_utc"], str):
                raise error
            read_reading({k: v for k, v in reading.items() if k != "recorded_utc"}, record["specimens"])
