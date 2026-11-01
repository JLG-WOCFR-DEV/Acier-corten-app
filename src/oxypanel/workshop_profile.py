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
    "bridges": "Largeur recommandée des ponts",
    "holes": "Dimensions recommandées des évidements",
    "borders": "Bordures et distances aux bords recommandées",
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
# Schéma 5 : seuils coupables, à côté des seuils recommandés (ponts, ouvertures, bords),
# et règle des ponts longs. Le coupable est ce que la machine sait couper ; le recommandé,
# ce qu'un panneau exposé au vent et manipulé doit garder (bilan du 01/11/2026, § 4.2).
V5_FIELDS = {
    "cuttable_bridges": "Pont minimal coupable",
    "cuttable_holes": "Ouverture minimale coupable",
    "cuttable_borders": "Distance au bord minimale coupable",
    "cuttable_factors": "Facteurs k coupables du procédé (ponts, trous, bords)",
    "long_bridges": "Ponts longs : longueur et facteur",
}
CUTTABLE_KEYS = {"bridges": "cuttable_bridges", "holes": "cuttable_holes", "borders": "cuttable_borders"}
LATEST = 5
FILENAME = "workshop-profile.json"
NUMERIC_FIELDS = {"bridges", "holes", "borders", "tolerance", "thicknesses"}
LENGTH_FIELDS = {"bridges", "holes", "borders", "tolerance", "inner_radius", "lead_in", *CUTTABLE_KEYS.values()}
# Une règle de ces rubriques ne peut être confirmée sans sa mesure (schémas 4 et 5).
MEASURED_FIELDS = NUMERIC_FIELDS | set(V4_FIELDS) | set(V5_FIELDS)
PROCESSES = ("laser_fibre", "plasma", "jet_eau", "to_confirm")
FINISHES = ("raw", "pre_weathered", "other")
DXF_DIRECTIONS = ("outer_ccw_inner_cw", "outer_cw_inner_ccw", "any")
FACTOR_KEYS = ("bridges", "holes", "borders")
MAX_SHEET_FORMATS = 12


def fields(version):
    return {**FIELDS, **(V4_FIELDS if version >= 4 else {}), **(V5_FIELDS if version >= 5 else {})}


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
    elif key in ("thickness_factors", "cuttable_factors"):
        _shape(value, FACTOR_KEYS)
        return {k: _positive(value[k], 10) for k in FACTOR_KEYS}
    elif key == "long_bridges":
        _shape(value, ("unit", "length", "factor"))
        if value["unit"] != "mm":
            _refuse()
        return {"unit": "mm", "length": _positive(value["length"], 20000), "factor": _positive(value["factor"], 10)}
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
    """Profil au dernier schéma (5), sans perte : règles, mesures, statuts et révision conservés.

    Les rubriques nouvelles arrivent vides et provisoires : depuis le schéma 4, les seuils
    coupables et les ponts longs ; avant, aussi celles du schéma 4. Depuis le schéma 2, les
    seuils chiffrés confirmés repassent provisoires, car leur mesure reste à saisir. Les seuils
    déclarés avant le schéma 5 restent les seuils recommandés."""
    profile = validate(profile)
    version = profile["schema_version"]
    rules = {}
    for key in fields(LATEST):
        row = profile["rules"].get(key)
        if row is None:
            row = {"value": "", "source": "", "date": "", "status": "provisional", "confirmed_by": ""}
        row = {**row, "measurement": row.get("measurement")}
        if version == 2 and key in MEASURED_FIELDS:
            row["status"] = "provisional"
        rules[key] = row
    return validate({**profile, "schema_version": LATEST, "rules": rules})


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
