"""Project workshop declarations, separate from geometry and physical qualification."""

from datetime import date
import json
import math
import re
from pathlib import Path

from .mechanical_case import digest, read_json, write_json
from .model import InputError

FIELDS = {
    "material": "Nuance et référence matière",
    "thicknesses": "Épaisseurs disponibles",
    "dxf": "Convention DXF",
    "bridges": "Largeur minimale des ponts",
    "holes": "Dimensions minimales des évidements",
    "borders": "Bordures et distances aux bords",
    "tolerance": "Tolérances de découpe",
    "finish": "Finition",
    "handling": "Manutention et pose",
    "quantities": "Quantités finales",
}
# Schéma 4 : mesures du procédé et de la tôle, toutes déclarées par l'atelier.
V4_FIELDS = {
    "process": "Procédé de découpe",
    "sheet_formats": "Formats de tôle disponibles",
    "inner_radius": "Rayon intérieur minimal",
    "lead_in": "Distance d’amorçage au contour",
    "thickness_factors": "Facteurs k du procédé (ponts, trous, bords)",
    "cut_density": "Densité de coupe maximale",
}
# Schéma 5 : tarifs indicatifs déclarés par l'atelier, sans valeur par défaut (voir price_estimate.py).
PRICING_FIELDS = {"pricing": "Tarifs indicatifs (devis)"}
SCHEMA_VERSION = 5
FILENAME = "workshop-profile.json"
NUMERIC_FIELDS = {"bridges", "holes", "borders", "tolerance", "thicknesses"}
LENGTH_FIELDS = {"bridges", "holes", "borders", "tolerance", "inner_radius", "lead_in"}
# Une règle de ces rubriques ne peut être confirmée sans sa mesure (schéma 4).
MEASURED_FIELDS = NUMERIC_FIELDS | set(V4_FIELDS) | set(PRICING_FIELDS)
PROCESSES = ("laser_fibre", "plasma", "jet_eau", "to_confirm")
FINISHES = ("raw", "pre_weathered", "other")
DXF_DIRECTIONS = ("outer_ccw_inner_cw", "outer_cw_inner_ccw", "any")
FACTOR_KEYS = ("bridges", "holes", "borders")
MAX_SHEET_FORMATS = 12
CURRENCIES = ("EUR",)
TAXES = ("HT", "TTC")
MATERIAL_BASES = ("kg", "m2")
PRICE_KEYS = ("material_price", "cut_per_m", "piercing")
MAX_PRICE = 100000
MAX_RATES = 12


def fields(version):
    return {**FIELDS, **(V4_FIELDS if version >= 4 else {}), **(PRICING_FIELDS if version >= 5 else {})}


def _refuse(message="Valeur atelier chiffrée incompatible ; unité mm requise"):
    raise InputError(message, code="workshop_profile")


def _positive(value, maximum=None):
    try:
        valid = type(value) in (int, float) and math.isfinite(value) and value > 0
    except OverflowError:
        valid = False
    if not valid or (maximum is not None and value > maximum):
        _refuse("Valeur atelier strictement positive et finie requise")
    return value


def _shape(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys):
        _refuse()


def measurement(value, key, version=3):
    """Mesure chiffrée d'une rubrique ; None quand elle n'est pas renseignée."""
    if value is None:
        return None
    if key == "thicknesses":
        _shape(value, ("unit", "minimum", "maximum"))
    elif key in LENGTH_FIELDS and (version >= 4 or key in NUMERIC_FIELDS):
        _shape(value, ("unit", "value"))
    elif version < 4:
        _refuse()
    elif key == "pricing":
        return pricing(value)
    elif key == "process":
        _shape(value, ("process",))
        if value["process"] not in PROCESSES:
            _refuse("Procédé de découpe inconnu")
        return dict(value)
    elif key == "finish":
        _shape(value, ("finish",))
        if value["finish"] not in FINISHES:
            _refuse("Finition inconnue")
        return dict(value)
    elif key == "dxf":
        _shape(value, ("outer_layer", "inner_layer", "direction"))
        for layer in ("outer_layer", "inner_layer"):
            if not isinstance(value[layer], str) or not re.fullmatch(r"[A-Za-z0-9_\-]{1,31}", value[layer]):
                _refuse("Nom de couche DXF : 1 à 31 lettres, chiffres, _ ou -")
        if value["outer_layer"] == value["inner_layer"] or value["direction"] not in DXF_DIRECTIONS:
            _refuse("Convention DXF incohérente")
        return dict(value)
    elif key == "thickness_factors":
        _shape(value, FACTOR_KEYS)
        return {k: _positive(value[k], 10) for k in FACTOR_KEYS}
    elif key == "cut_density":
        _shape(value, ("unit", "value"))
        if value["unit"] != "m/m2":
            _refuse("Densité de coupe : unité m/m² requise")
        return {"unit": "m/m2", "value": _positive(value["value"], 1000)}
    elif key == "sheet_formats":
        _shape(value, ("unit", "formats"))
        formats = value["formats"]
        if value["unit"] != "mm" or not isinstance(formats, list) or not 1 <= len(formats) <= MAX_SHEET_FORMATS:
            _refuse(f"Formats de tôle : 1 à {MAX_SHEET_FORMATS} formats en mm")
        rows = []
        for item in formats:
            _shape(item, ("width_mm", "height_mm"))
            rows.append({k: _positive(item[k], 20000) for k in ("width_mm", "height_mm")})
        return {"unit": "mm", "formats": rows}
    else:
        _refuse()
    if value["unit"] != "mm":
        _refuse()
    for field in set(value) - {"unit"}:
        _positive(value[field])
    if key == "thicknesses" and value["maximum"] < value["minimum"]:
        raise InputError("Intervalle d’épaisseurs inversé", code="workshop_profile")
    return dict(value)


def _price(value):
    """Tarif déclaré : nul accepté (poste inclus), jamais négatif ni infini."""
    if value is None:
        return None
    try:
        valid = type(value) in (int, float) and math.isfinite(value) and 0 <= value <= MAX_PRICE
    except OverflowError:
        valid = False
    if not valid:
        _refuse(f"Tarif atelier : nombre de 0 à {MAX_PRICE} requis")
    return value


def pricing(value):
    """Tarifs indicatifs du schéma 5 ; chaque prix absent reste « à préciser »."""
    _shape(value, ("currency", "taxes", "setup_fee", "rates"))
    if value["currency"] not in CURRENCIES or value["taxes"] not in TAXES:
        _refuse("Tarifs : devise EUR et base HT ou TTC requises")
    rates = value["rates"]
    if not isinstance(rates, list) or len(rates) > MAX_RATES:
        _refuse(f"Tarifs : au plus {MAX_RATES} épaisseurs")
    rows = []
    for item in rates:
        _shape(item, ("thickness_mm", "material_basis", *PRICE_KEYS))
        row = {"thickness_mm": _positive(item["thickness_mm"], 100), "material_basis": item["material_basis"]}
        row.update({k: _price(item[k]) for k in PRICE_KEYS})
        if row["material_basis"] not in (None, *MATERIAL_BASES) or (row["material_basis"] is None) != (
            row["material_price"] is None
        ):
            _refuse("Tarif matière : prix et base (kg ou m²) ensemble")
        if all(row[k] is None for k in PRICE_KEYS):
            _refuse("Tarif d’épaisseur sans aucun prix")
        rows.append(row)
    if len({round(r["thickness_mm"], 6) for r in rows}) != len(rows):
        _refuse("Tarifs : une ligne par épaisseur")
    setup = _price(value["setup_fee"])
    if not rows and setup is None:
        _refuse("Tarifs vides : retirer la mesure")
    return {"currency": value["currency"], "taxes": value["taxes"], "setup_fee": setup, "rates": rows}


def default_profile():
    return {
        "schema_version": 2,
        "kind": "WorkshopProfile",
        "revision": 0,
        "name": "",
        "rules": {
            key: {"value": "", "source": "", "date": "", "status": "provisional", "confirmed_by": ""} for key in FIELDS
        },
    }


def upgrade(profile):
    """Profil au schéma 5, sans perte : règles, mesures, statuts et révision conservés.

    Les rubriques nouvelles (schéma 4, puis tarifs du schéma 5) arrivent vides et provisoires.
    Depuis le schéma 2, les seuils chiffrés confirmés repassent provisoires, car leur mesure
    reste à saisir."""
    profile = validate(profile)
    version = profile["schema_version"]
    rules = {}
    for key in fields(SCHEMA_VERSION):
        row = profile["rules"].get(key)
        if row is None:
            row = {"value": "", "source": "", "date": "", "status": "provisional", "confirmed_by": ""}
        row = {**row, "measurement": row.get("measurement")}
        if version == 2 and key in MEASURED_FIELDS:
            row["status"] = "provisional"
        rules[key] = row
    return validate({**profile, "schema_version": SCHEMA_VERSION, "rules": rules})


def text(value, label, maximum):
    if not isinstance(value, str) or len(value) > maximum or any(ord(c) < 32 and c not in "\n\t" for c in value):
        raise InputError(f"{label} : texte requis, au plus {maximum} caractères")
    return value.strip()


def validate(profile):
    if (
        not isinstance(profile, dict)
        or set(profile) != {"schema_version", "kind", "revision", "name", "rules"}
        or type(profile["schema_version"]) is not int
        or profile["schema_version"] not in (2, 3, 4, 5)
        or profile["kind"] != "WorkshopProfile"
        or type(profile["revision"]) is not int
        or profile["revision"] < 0
    ):
        raise InputError("Profil atelier incompatible ; fichier conservé")
    name = text(profile["name"], "Nom de l’atelier", 120)
    version = profile["schema_version"]
    labels = fields(version)
    if not isinstance(profile["rules"], dict) or set(profile["rules"]) != set(labels):
        raise InputError("Rubriques du profil atelier incomplètes ou inconnues")
    rules = {}
    for key, label in labels.items():
        rule = profile["rules"][key]
        keys = {"value", "source", "date", "status", "confirmed_by"} | ({"measurement"} if version >= 3 else set())
        if not isinstance(rule, dict) or set(rule) != keys:
            raise InputError(f"{label} : structure incomplète")
        row = {
            field: text(rule[field], label, limit)
            for field, limit in [("value", 2000), ("source", 1000), ("date", 10), ("confirmed_by", 120)]
        }
        if row["date"]:
            try:
                parsed = date.fromisoformat(row["date"])
                if parsed.isoformat() != row["date"]:
                    raise ValueError()
            except ValueError:
                raise InputError(f"{label} : date AAAA-MM-JJ requise") from None
        if rule["status"] not in ("provisional", "confirmed"):
            raise InputError(f"{label} : statut inconnu")
        if rule["status"] == "confirmed" and (not name or not all(row.values())):
            raise InputError(f"{label} : valeur, source, date, nom de l’atelier et personne confirmant requis")
        rules[key] = {**row, "status": rule["status"]}
        if version >= 3:
            rules[key]["measurement"] = measurement(rule["measurement"], key, version)
            required = MEASURED_FIELDS if version >= 4 else NUMERIC_FIELDS
            if key in required and rule["status"] == "confirmed" and rules[key]["measurement"] is None:
                raise InputError(f"{label} : valeur chiffrée requise avant confirmation", code="workshop_profile")
    result = {**profile, "name": name, "rules": rules}
    if len((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()) > 65536:
        raise InputError("Profil atelier trop volumineux (64 Kio maximum)")
    return result


def describe(profile):
    profile = validate(profile)
    confirmed = sum(row["status"] == "confirmed" for row in profile["rules"].values())
    labels = fields(profile["schema_version"])
    required = MEASURED_FIELDS if profile["schema_version"] >= 4 else NUMERIC_FIELDS
    return {
        "profile": profile,
        "etag": digest(profile),
        "fields": labels,
        "confirmed_count": confirmed,
        "status": "confirmed" if confirmed == len(labels) else "provisional",
        "missing": [
            key
            for key, row in profile["rules"].items()
            if not row["value"] or (profile["schema_version"] >= 3 and key in required and row["measurement"] is None)
        ],
    }


def load(root):
    path = Path(root) / FILENAME
    if path.is_symlink():
        raise InputError("Lien de profil atelier refusé ; fichier conservé")
    if not path.exists():
        return describe(default_profile())
    if not path.is_file() or path.stat().st_size > 65536:
        raise InputError("Profil atelier illisible ou trop volumineux")
    try:
        return describe(read_json(path))
    except (ValueError, OSError) as exc:
        raise InputError("Profil atelier illisible ; fichier conservé") from exc


def save(root, expected, profile):
    from .projects import project_writer, load as load_project, save as save_project

    with project_writer(root) as root:
        _, project = load_project(root)
        current = load(root)
        if expected != current["etag"]:
            raise InputError(
                "Le profil atelier a changé. Rechargez-le avant de réappliquer votre saisie.", code="workshop_conflict"
            )
        profile = validate(profile)
        if profile["revision"] != current["profile"]["revision"]:
            raise InputError("Révision du profil atelier périmée", code="workshop_conflict")
        if profile == current["profile"]:
            return current
        history = root / "workshop-history"
        if history.is_symlink():
            raise InputError("Lien d’historique atelier refusé")
        history.mkdir(exist_ok=True)
        # A failed publication can leave an extra valid history entry, never erase the live profile.
        previous = history / (str(current["profile"]["revision"]) + "-" + current["etag"] + ".json")
        if previous.is_symlink():
            raise InputError("Lien d’historique atelier refusé")
        if previous.exists():
            if read_json(previous) != current["profile"]:
                raise InputError("Historique atelier incohérent, conservé")
        else:
            write_json(previous, current["profile"])
        import os
        from .review_journal import _sync

        with previous.open("rb") as stream:
            os.fsync(stream.fileno())
        _sync(history)
        _sync(root)
        saved = {**profile, "revision": profile["revision"] + 1}
        save_project(root, project, sidecars={FILENAME: saved})
        return describe(saved)
