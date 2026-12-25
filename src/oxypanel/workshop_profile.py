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
# Schéma 6 : les repères qui bornaient encore le verdict sans chemin de confirmation. La
# manutention (rubrique existante) y reçoit aussi sa mesure, en kg par personne.
V6_FIELDS = {
    "long_bridges": "Ponts longs (largeur minimale au-delà d’une longueur)",
    "open_area": "Ajour global maximal",
}
V6_MEASURED = set(V6_FIELDS) | {"handling"}
# Schéma 7 : ce que l'atelier seul peut dire pour placer les pièces sur la tôle, et la portée de
# chaque confirmation (nuance, épaisseur, procédé du projet au moment où elle a été déclarée).
V7_FIELDS = {
    "slots": "Largeur minimale des fentes",
    "kerf": "Largeur du trait de coupe",
    "warp": "Voile admis après découpe",
    "placement": "Placement sur la tôle",
}
SCOPE_KEYS = ("grade", "thickness_mm", "process")
# Ces rubriques ne dépendent pas de toute la portée : la convention DXF ou la masse maniable
# restent vraies d'une tôle à l'autre, la nuance ne dépend pas de l'épaisseur du dessin.
RULE_SCOPES = {
    "dxf": (),
    "quantities": (),
    "handling": (),
    "material": ("grade",),
    "thicknesses": ("grade",),
    "process": ("grade", "thickness_mm"),
    "finish": ("grade",),
    "sheet_formats": ("grade", "thickness_mm"),
    "thickness_factors": ("grade", "process"),
}
ROTATIONS = ("none", "half_turn", "quarter_turns", "free")
FACES = ("free", "fixed")
FILENAME = "workshop-profile.json"
NUMERIC_FIELDS = {"bridges", "holes", "borders", "tolerance", "thicknesses"}
LENGTH_FIELDS = {"bridges", "holes", "borders", "tolerance", "inner_radius", "lead_in"}
# Une règle de ces rubriques ne peut être confirmée sans sa mesure (schéma 4).
MEASURED_FIELDS = NUMERIC_FIELDS | set(V4_FIELDS)
PROCESSES = ("laser_fibre", "plasma", "jet_eau", "to_confirm")
FINISHES = ("raw", "pre_weathered", "other")
DXF_DIRECTIONS = ("outer_ccw_inner_cw", "outer_cw_inner_ccw", "any")
FACTOR_KEYS = ("bridges", "holes", "borders")
MAX_SHEET_FORMATS = 12


def fields(version):
    if version >= 7:
        return {**FIELDS, **V4_FIELDS, **V6_FIELDS, **V7_FIELDS}
    if version >= 6:
        return {**FIELDS, **V4_FIELDS, **V6_FIELDS}
    return {**FIELDS, **V4_FIELDS} if version >= 4 else dict(FIELDS)


def measured_fields(version):
    """Rubriques qui ne se confirment pas sans leur mesure, selon le schéma."""
    if version >= 7:
        return MEASURED_FIELDS | V6_MEASURED | set(V7_FIELDS)
    if version >= 6:
        return MEASURED_FIELDS | V6_MEASURED
    return MEASURED_FIELDS if version >= 4 else NUMERIC_FIELDS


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


def _placement(value):
    """Rives, espacement, rotations et sens de face d'une tôle. `edges_deducted` dit si les formats
    déclarés sont déjà la surface utile ; `spacing_covers_cut` dit si l'espacement comprend le trait
    et les entrées de coupe. Une rive ou un espacement nul est une réponse, pas un oubli."""
    _shape(value, ("unit", "edge_mm", "spacing_mm", "edges_deducted", "spacing_covers_cut", "rotations", "face"))
    if value["unit"] != "mm":
        _refuse()
    for name in ("edge_mm", "spacing_mm"):
        if value[name] != 0 or type(value[name]) not in (int, float):
            _positive(value[name], 1000)
    if type(value["edges_deducted"]) is not bool or type(value["spacing_covers_cut"]) is not bool:
        _refuse("Placement : préciser si les rives et le trait de coupe sont déjà compris")
    if value["rotations"] not in ROTATIONS or value["face"] not in FACES:
        _refuse("Placement : rotations ou sens de face inconnus")
    return dict(value)


def _domain(value):
    """Portée d'une confirmation, ou None quand elle n'a pas été enregistrée."""
    if value is None:
        return None
    _shape(value, SCOPE_KEYS)
    grade = value["grade"]
    if grade is not None and (not isinstance(grade, str) or not 0 < len(grade.strip()) <= 40):
        _refuse("Portée d’une règle : nuance de 40 caractères au plus")
    if value["process"] not in PROCESSES:
        _refuse("Portée d’une règle : procédé inconnu")
    return {"grade": grade, "thickness_mm": _positive(value["thickness_mm"], 500), "process": value["process"]}


def covers(rule, key, scope):
    """La confirmation d'une règle vaut-elle pour cette nuance, cette épaisseur et ce procédé ?"""
    needed = RULE_SCOPES.get(key, SCOPE_KEYS)
    if not needed:
        return True
    domain = rule.get("domain")
    return domain is not None and all(
        domain[k] == scope[k] and domain[k] not in (None, "to_confirm") for k in needed
    )


def scoped(profile, scope):
    """Le profil tel qu'il vaut pour une portée : au schéma 7, une règle confirmée pour une autre tôle
    garde sa valeur mais redevient provisoire. Les schémas antérieurs n'enregistraient pas de portée."""
    if not profile or profile.get("schema_version", 0) < 7:
        return profile
    rules = {
        key: {**row, "status": "provisional"} if row["status"] == "confirmed" and not covers(row, key, scope) else row
        for key, row in profile["rules"].items()
    }
    return {**profile, "rules": rules}


def project_scope(profile, project, brief=None):
    """Nuance, épaisseur et procédé du projet, lus comme l'analyse les lit."""
    from .geometry import _process

    spec = (brief or {}).get("spec")
    grade = (project["mechanical"].get("material") or {}).get("grade") or (spec or {}).get("material")
    return {
        "grade": grade or None,
        "thickness_mm": project["settings"]["thickness_mm"],
        "process": _process(profile, spec)[0],
    }


def measurement(value, key, version=3):
    """Mesure chiffrée d'une rubrique ; None quand elle n'est pas renseignée."""
    if value is None:
        return None
    if version >= 7 and key in ("slots", "kerf"):
        _shape(value, ("unit", "value"))
        if value["unit"] != "mm":
            _refuse()
        return {"unit": "mm", "value": _positive(value["value"], 500 if key == "slots" else 20)}
    if version >= 7 and key == "warp":
        _shape(value, ("unit", "value"))
        if value["unit"] != "mm/m":
            _refuse("Voile admis : unité mm/m requise")
        return {"unit": "mm/m", "value": _positive(value["value"], 100)}
    if version >= 7 and key == "placement":
        return _placement(value)
    if version >= 6 and key == "long_bridges":
        _shape(value, ("unit", "value", "length_mm"))
        if value["unit"] != "mm":
            _refuse()
        return {"unit": "mm", "value": _positive(value["value"], 500), "length_mm": _positive(value["length_mm"], 20000)}
    if version >= 6 and key == "open_area":
        _shape(value, ("unit", "value"))
        if value["unit"] != "%" or not (type(value["value"]) in (int, float) and 0 < value["value"] < 100):
            _refuse("Ajour global : pourcentage strictement compris entre 0 et 100 requis")
        return {"unit": "%", "value": value["value"]}
    if version >= 6 and key == "handling":
        _shape(value, ("unit", "value"))
        if value["unit"] != "kg":
            _refuse("Manutention : masse par personne en kg requise")
        return {"unit": "kg", "value": _positive(value["value"], 200)}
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
    elif key == "thickness_factors":
        _shape(value, FACTOR_KEYS)
        return {k: _positive(value[k], 10) for k in FACTOR_KEYS}
    elif key == "cut_density":
        domain = value.get("domain") if isinstance(value, dict) else None
        _shape(value, ("unit", "value", "domain") if domain is not None else ("unit", "value"))
        if domain is not None:
            _shape(domain, ("grade", "process", "thickness_mm", "window_mm"))
            if (not isinstance(domain["grade"], str) or not 0 < len(domain["grade"].strip()) <= 40
                    or domain["process"] not in PROCESSES[:-1]):
                _refuse("Nuance et procédé de calibration requis.")
            _positive(domain["thickness_mm"], 500)
            _positive(domain["window_mm"], 2000)
            if domain["window_mm"] < 10:
                _refuse("Fenêtre de calibration inférieure à 10 mm.")
        if value["unit"] != "m/m2":
            _refuse("Densité de coupe : unité m/m² requise")
        return {"unit": "m/m2", "value": _positive(value["value"], 1000), **({"domain":dict(domain)} if domain else {})}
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
    """Profil au schéma 4, sans perte : règles, mesures, statuts et révision conservés.

    Les rubriques nouvelles arrivent vides et provisoires. Depuis le schéma 2, les seuils
    chiffrés confirmés repassent provisoires, car leur mesure reste à saisir."""
    profile = validate(profile)
    version = profile["schema_version"]
    if version >= 5:
        return profile
    rules = {}
    for key in fields(4):
        row = profile["rules"].get(key)
        if row is None:
            row = {"value": "", "source": "", "date": "", "status": "provisional", "confirmed_by": ""}
        row = {**row, "measurement": row.get("measurement")}
        if version == 2 and key in MEASURED_FIELDS:
            row["status"] = "provisional"
        rules[key] = row
    return validate({**profile, "schema_version": 4, "rules": rules})


def upgrade_v6(profile):
    """Profil au schéma 6, sans perte : schéma 4 d'abord, puis les rubriques des repères (vides,
    provisoires) et un catalogue de tôles vide s'il n'y en avait pas. Comme au schéma 3, une
    manutention confirmée sans masse chiffrée repasse provisoire : sa mesure reste à saisir."""
    profile = upgrade(profile)
    if profile["schema_version"] >= 6:
        return profile
    empty = {"value": "", "source": "", "date": "", "status": "provisional", "confirmed_by": "", "measurement": None}
    rules = {**profile["rules"], **{key: dict(empty) for key in V6_FIELDS}}
    if rules["handling"]["measurement"] is None:
        rules["handling"] = {**rules["handling"], "status": "provisional"}
    return validate({**profile, "schema_version": 6, "rules": rules, "stock": profile.get("stock", [])})


def upgrade_v7(profile):
    """Profil au schéma 7, sans perte. Une confirmation antérieure garde sa valeur et son statut, mais
    sa portée n'a jamais été enregistrée : elle ne compte plus comme confirmée tant qu'elle n'est pas
    redonnée pour ce dossier."""
    profile = upgrade_v6(profile)
    if profile["schema_version"] == 7:
        return profile
    empty = {"value": "", "source": "", "date": "", "status": "provisional", "confirmed_by": "", "measurement": None}
    rules = {key: {**row, "domain": None} for key, row in profile["rules"].items()}
    rules.update({key: {**empty, "domain": None} for key in V7_FIELDS})
    return validate({**profile, "schema_version": 7, "rules": rules})


def text(value, label, maximum):
    if not isinstance(value, str) or len(value) > maximum or any(ord(c) < 32 and c not in "\n\t" for c in value):
        raise InputError(f"{label} : texte requis, au plus {maximum} caractères")
    return value.strip()


def stock_entry(entry, workshop):
    keys = ("reference", "grade", "thickness_mm", "tolerance_mm", "width_mm", "height_mm",
            "process", "availability", "source", "date")
    _shape(entry, keys)
    row = dict(entry)
    for key, limit in (("reference", 120), ("grade", 40), ("source", 1000)):
        row[key] = text(row[key], key, limit)
        if not row[key]:
            _refuse(f"Champ de tôle obligatoire : {key}")
    for key in ("thickness_mm", "width_mm", "height_mm"):
        _positive(row[key], 20000)
    if row["tolerance_mm"] is not None:
        _positive(row["tolerance_mm"], row["thickness_mm"])
    if row["process"] not in PROCESSES[:-1] or row["availability"] not in ("capacity", "quote", "confirmed"):
        _refuse("Procédé ou disponibilité de tôle inconnu.")
    try:
        parsed = date.fromisoformat(row["date"])
        if not workshop or parsed.isoformat() != row["date"] or parsed > date.today():
            raise ValueError()
    except (TypeError, ValueError):
        _refuse("Atelier et date de source AAAA-MM-JJ requis.")
    return row


def supplier_key(name):
    normalized = " ".join(name.casefold().split())
    return "oxymax" if normalized == "oxymax (bretagne)" else normalized


def new_order(profile):
    """Availability commitments apply to a single order."""
    return {**profile, "stock": [{**row, "availability": "quote" if row["availability"] == "confirmed" else row["availability"]}
                                  for row in profile["stock"]]} if "stock" in profile else profile


def brief_signature(profile):
    # A change of order availability leaves the design rules and requested material intact.
    design = {key:value for key,value in profile.items() if key not in ("revision","stock")}
    if "stock" in profile:
        design["stock"] = [{k:v for k,v in row.items() if k != "availability"} for row in profile["stock"]]
    return digest(design)


def stock_bindings(project):
    bindings = project.get("stock_geometry", {})
    return bindings if isinstance(bindings,dict) else {}  # legacy global signatures need reconfirmation


def stock_matches(profile, grade, thickness, process, width, height):
    size = sorted((width, height))
    return [entry for entry in profile.get("stock", []) if entry["grade"] == grade
            and entry["thickness_mm"] == thickness and entry["process"] == process
            and all(a <= b for a, b in zip(size, sorted((entry["width_mm"], entry["height_mm"]))))]


def validate(profile):
    if (
        not isinstance(profile, dict)
        or set(profile) != ({"schema_version", "kind", "revision", "name", "rules"} | ({"stock"} if profile.get("schema_version") in (5, 6, 7) else set()))
        or type(profile["schema_version"]) is not int
        or profile["schema_version"] not in (2, 3, 4, 5, 6, 7)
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
        keys |= {"domain"} if version >= 7 else set()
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
            required = measured_fields(version)
            if key in required and rule["status"] == "confirmed" and rules[key]["measurement"] is None:
                raise InputError(f"{label} : valeur chiffrée requise avant confirmation", code="workshop_profile")
        if version >= 7:
            rules[key]["domain"] = _domain(rule["domain"])
    result = {**profile, "name": name, "rules": rules}
    if version >= 5:
        entries = profile["stock"]
        if not isinstance(entries, list) or len(entries) > 48:
            _refuse("Le catalogue accepte au plus 48 références de tôle.")
        result["stock"] = [stock_entry(entry, name) for entry in entries]
        if len({entry["reference"] for entry in result["stock"]}) != len(entries):
            _refuse("Références de tôle dupliquées.")
    if len((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()) > 65536:
        raise InputError("Profil atelier trop volumineux (64 Kio maximum)")
    return result


def describe(profile):
    profile = validate(profile)
    confirmed = sum(row["status"] == "confirmed" for row in profile["rules"].values())
    labels = fields(profile["schema_version"])
    required = measured_fields(profile["schema_version"])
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


def active_shapes(root, project):
    """Signature de chaque panneau de la révision active ; vide tant que rien n'est analysé."""
    from . import projects
    from shapely import wkt
    from .geometry import metal_signature

    revision = next((r for r in project["revisions"] if r["id"] == project["active_revision"]), None)
    if not revision:
        return []
    location = projects.local_file(root, revision["directory"])
    return [metal_signature(wkt.loads(p.read_text())) for p in sorted(location.glob("panel-*.wkt"))]


def _record_domains(profile, previous, scope, taken_back=None):
    """Portée des confirmations nouvelles ou reprises : celle du projet, jamais celle que la saisie
    annonce. Une règle provisoire n'en a pas ; une confirmation inchangée, ou reprise telle quelle de
    l'historique (`taken_back`), garde la sienne."""
    if profile["schema_version"] < 7:
        return profile
    rules = {}
    for key, row in profile["rules"].items():
        old = previous["rules"].get(key)
        if row["status"] != "confirmed":
            domain = None
        elif key == taken_back or (old is not None and row == {"domain": None, **old}):
            domain = row["domain"]
        else:
            domain = dict(scope)
        rules[key] = {**row, "domain": domain}
    return {**profile, "rules": rules}


def changes_supplier(previous, profile):
    """Un profil encore sans nom reçoit son atelier ; un profil nommé qui change de nom change d'atelier."""
    return bool(previous["name"]) and supplier_key(previous["name"]) != supplier_key(profile["name"])


def _reopened(profile, previous):
    """Ce que l'ancien atelier avait confirmé redevient un repère provisoire pour le nouveau. Une règle
    ressaisie avec sa propre source reste confirmée."""
    kept = ("value", "source", "date", "confirmed_by", "measurement")
    rules = {}
    for key, row in profile["rules"].items():
        old = previous["rules"].get(key)
        same = old is not None and old["status"] == "confirmed" and all(row.get(k) == old.get(k) for k in kept)
        rules[key] = {**row, "status": "provisional"} if same and row["status"] == "confirmed" else row
    return {**profile, "rules": rules}


def with_scope(root, result):
    """Profil décrit, plus la portée du projet et les règles confirmées qui ne valent pas pour elle."""
    from .cutting_workflow import load_project_brief
    from .projects import load as load_project

    root, project = load_project(root)
    profile = result["profile"]
    scope = project_scope(profile, project, load_project_brief(root))
    outside = [key for key, row in profile["rules"].items()
               if profile["schema_version"] >= 7 and row["status"] == "confirmed" and not covers(row, key, scope)]
    return {**result, "scope": scope, "outside_scope": outside}


def save(root, expected, profile, *, scope=None, taken_back=None):
    """`scope` : portée des règles que la réponse d'un atelier confirme pour un dossier envoyé.
    `taken_back` : règle reprise de l'historique ; l'analyse est alors à refaire, quel que soit le schéma."""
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
        from .cutting_workflow import load_project_brief

        if changes_supplier(current["profile"], profile):
            profile = _reopened(profile, current["profile"])
        if profile["schema_version"] >= 7:
            profile = _record_domains(
                profile, current["profile"], scope or project_scope(profile, project, load_project_brief(root)), taken_back
            )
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
        if current["profile"].get("stock") and supplier_key(profile["name"]) != supplier_key(current["profile"]["name"]):
            profile = new_order(profile)
        saved = {**profile, "revision": profile["revision"] + 1}
        current_dirty = project["dirty"]
        if taken_back or profile["schema_version"] >= 5 or current["profile"]["schema_version"] >= 5:
            project["dirty"] = True
        sidecars = {FILENAME: saved}
        downgraded = []
        if "stock" not in saved and "stock_geometry" in project:
            project.pop("stock_geometry")
        if "stock" in saved:
            brief = load_project_brief(root)
            if brief and brief.get("workshop_sha256") == digest(current["profile"]):
                # Migrate a matching legacy signature without acknowledging any subsequent edits.
                sidecars["cutting-brief.json"] = {**brief, "workshop_sha256": brief_signature(current["profile"])}
            previous_rows = {row["reference"]:row for row in current["profile"].get("stock", [])}
            previous_bindings = stock_bindings(project)
            next_bindings = {}
            shapes = None
            for row in saved["stock"]:
                if row["availability"] != "confirmed":
                    continue
                reference = row["reference"]
                old = previous_rows.get(reference)
                if old == row and reference in previous_bindings:
                    next_bindings[reference] = previous_bindings[reference]
                    continue
                if current_dirty or old is None or old["availability"] == "confirmed" or any(old[k] != v for k,v in row.items() if k != "availability"):
                    row["availability"] = "quote"
                    downgraded.append(reference)
                    continue
                if shapes is None:
                    shapes = active_shapes(root, project)
                if shapes:
                    next_bindings[reference] = shapes
                else:
                    row["availability"] = "quote"
                    downgraded.append(reference)
            project["stock_geometry"] = next_bindings
        save_project(root, project, sidecars=sidecars)
        result = describe(saved)
        if downgraded:
            result["downgraded_stock_references"] = downgraded
        return result
