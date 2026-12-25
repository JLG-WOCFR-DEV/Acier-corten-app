"""Where every threshold in force comes from, and the way back to the workshop's own rule.

The analysis already picks each threshold (`geometry.analysis_rules`) and cites the weakest source of a criterion.
This reading names the source of each one. It also finds, in the profile's history, a rule the workshop had confirmed
and that a later entry replaced. Taking it back copies that rule as it was: its value, source, date, person and the
sheet it was confirmed for, never this project's.
"""

from pathlib import Path

from . import projects, workshop_profile
from .flatness import DEFAULTS, EDGE_GAP_FRACTION, EDGE_GAP_MAX_MM, LATTICE_FORCE_COEFFICIENT, YIELD_SOURCES
from .mechanical_case import read_json
from .model import InputError, Settings
from .site_conditions import SOURCES as SITE_DEFAULTS
from .site_conditions import SUPPORTS

HISTORY = "workshop-history"
PROCESS_NAMES = {"laser_fibre": "laser fibre", "plasma": "plasma", "jet_eau": "jet d’eau"}
ORIGINS = {
    "workshop_profile": ("workshop", "Profil atelier"),
    "workshop_conflict": ("workshop", "Profil atelier, en conflit avec le brief"),
    "cutting_brief": ("brief", "Brief de découpe"),
    "project_material": ("material", "Matière du projet"),
    "project_site": ("site", "Site et pose du projet"),
    "project_settings": ("settings", "Réglages du projet"),
    "oxymax_public": ("published", "Publié par Oxymax"),
    "thickness_factor": ("default", "Facteur d’épaisseur de l’application"),
    "long_bridge_factor": ("default", "Repère de l’application"),
    "default": ("default", "Repère de l’application"),
}
MINIMUMS = (
    ("bridges", "Largeur des ponts", "ligament_alert_mm"),
    ("holes", "Dimension des évidements", "hole_alert_mm"),
    ("borders", "Distance au bord", "ligament_alert_mm"),
)


def _fr(value, digits=2):
    # Thin spaces from ten thousand on, as in « 12 000 ».
    text = f"{value:,.{digits}f}" if value >= 10000 else f"{value:.{digits}f}"
    return text.rstrip("0").rstrip(".").replace(",", "\u202f").replace(".", ",")


def _row(key, label, value, source, status="provisional", *, reference="", dated="", note=""):
    origin, text = ORIGINS.get(source, ORIGINS["default"])
    return {
        "key": key,
        "label": label,
        "value": value,
        "origin": origin,
        "origin_text": text,
        # Only the workshop confirms a rule: everything else stays to be confirmed.
        "confirmed": source == "workshop_profile" and status == "confirmed",
        "reference": reference or "",
        "date": dated or "",
        "note": note,
    }


def _minimum(rules, key, label, setting):
    rule, t = rules[key], rules["thickness_mm"]
    source, note = rule["source"], ""
    if source == "default" and rule["absolute_mm"] != getattr(Settings, setting):
        source = "project_settings"
    if rule["governing_term"] == "thickness":
        process = PROCESS_NAMES.get(rules["process"])
        note = f"{_fr(rule['thickness_factor'])} × l’épaisseur de {_fr(t)} mm" + (
            f", {process}" if process else ", procédé à confirmer"
        )
        if rule["absolute_source"] == "workshop_profile":
            note += f". L’atelier déclare {_fr(rule['absolute_mm'])} mm : la valeur la plus stricte s’applique"
        note += "."
    return _row(
        key,
        label,
        f"au moins {_fr(rule['threshold_mm'])} mm",
        source,
        rule["status"],
        reference=rule.get("rule_reference"),
        dated=rule.get("rule_date"),
        note=note,
    )


def _site(site):
    texts = (
        ("wind_pressure_kN_m2", "Pression de vent", "{} kN/m²"),
        ("cp_net", "Coefficient de pression", "{}"),
        ("load_factor", "Coefficient de sécurité sur le vent", "{}"),
        ("deflection_ratio", "Flèche admissible", "portée / {}"),
    )
    for key, label, text in texts:
        declared = site["origins"][key] == "project_site"
        yield _row(
            key,
            label,
            text.format(_fr(site[key])),
            "project_site" if declared else "default",
            reference=site["source"] if declared else "",
            note=("" if declared else SITE_DEFAULTS[key][0].upper() + SITE_DEFAULTS[key][1:] + ". ")
            + (
                f"Un panneau ajouré prend {_fr(LATTICE_FORCE_COEFFICIENT)} × sa part de métal quand c’est moins."
                if key == "cp_net"
                else ""
            ),
        )
    declared = site["origins"]["supports"] == "project_site"
    yield _row(
        "supports",
        "Appuis",
        SUPPORTS[site["supports"]],
        "project_site" if declared else "default",
        reference=site["source"] if declared else "",
        note="" if declared else SITE_DEFAULTS["supports"][0].upper() + SITE_DEFAULTS["supports"][1:] + ".",
    )


def _strength(material):
    if material is None:
        return _row(
            "yield",
            "Limite élastique",
            f"{_fr(DEFAULTS['yield_MPa'])} MPa",
            "default",
            note=YIELD_SOURCES["provisional_default"] + ".",
        )
    if material.get("yield_strength_MPa") is None:
        return _row(
            "yield",
            "Limite élastique",
            "non renseignée",
            "project_material",
            note="La contrainte n’est comparée à aucune limite.",
        )
    return _row(
        "yield",
        "Limite élastique",
        f"{_fr(material['yield_strength_MPa'])} MPa",
        "project_material",
        reference=material.get("yield_strength_source"),
    )


def rows(rules, brief=None):
    """Every threshold these analysis rules put in force, with its source."""
    t = rules["thickness_mm"]
    out = [_minimum(rules, *item) for item in MINIMUMS]
    long = rules["long_bridges"]
    out.append(
        _row(
            "long_bridges",
            f"Ponts de plus de {_fr(long['length_mm'])} mm",
            f"au moins {_fr(long['threshold_mm'])} mm",
            long["source"],
            long["status"],
            note=f"{_fr(long['factor'])} × la largeur des ponts." if "factor" in long else "",
        )
    )
    for key, label in (("slots", "Largeur des fentes"), ("lead_in", "Dégagement d’amorçage")):
        if key in rules:
            rule = rules[key]
            out.append(
                _row(
                    key,
                    label,
                    f"au moins {_fr(rule['threshold_mm'])} mm",
                    rule["source"],
                    rule["status"],
                    reference=rule.get("rule_reference"),
                    dated=rule.get("rule_date"),
                )
            )
    if brief:
        spec = brief["spec"]
        out.append(_row("brief_border", "Bordure continue", f"{_fr(spec['border_mm'])} mm", "cutting_brief"))
        if "image_mask" in brief:
            mask = brief["image_mask"]
            out.append(
                _row(
                    "brief_occlusion",
                    "Part de métal visée",
                    f"{_fr(mask['target_percent'])} ± {_fr(mask['tolerance_points'])} %",
                    "cutting_brief",
                )
            )
    density = rules["cut_density"]
    declared = density.get("value") is not None
    limit = density["value"] if declared else DEFAULTS["cut_density_m_per_m2_per_mm"] * t
    out.append(
        _row(
            "cut_density",
            "Densité de coupe",
            f"au plus {_fr(limit)} m/m²",
            density["source"],
            density["status"],
            reference=density.get("rule_reference"),
            dated=density.get("rule_date"),
            note="La règle du profil a été établie pour une autre tôle : elle n’est pas appliquée ici."
            if density.get("outside_domain")
            else ""
            if declared
            else f"{_fr(DEFAULTS['cut_density_m_per_m2_per_mm'])} m/m² par mm d’épaisseur.",
        )
    )
    for key, label, unit, fallback in (
        ("open_area", "Ajour global", "%", DEFAULTS["max_open_percent"]),
        ("handling", "Masse par personne", "kg", DEFAULTS["handling_kg"]),
    ):
        rule = rules.get(key) or {"value": fallback, "source": "default", "status": "provisional"}
        out.append(_row(key, label, f"au plus {_fr(rule['value'])} {unit}", rule["source"], rule["status"]))
    sheets = rules["sheet_formats"]
    out.append(
        _row(
            "sheet_formats",
            "Formats de tôle",
            ", ".join(f"{_fr(s['width_mm'])} × {_fr(s['height_mm'])}" for s in sheets["formats"]) + " mm",
            sheets["source"],
            sheets["status"],
        )
    )
    out.append(
        _row(
            "placement",
            "Rive retranchée de la tôle",
            f"{_fr(sheets['margin_mm'])} mm",
            sheets.get("margin_source", "default"),
            sheets.get("margin_status", "provisional"),
        )
    )
    thicknesses, published = rules.get("thicknesses"), rules.get("published_capacity")
    if thicknesses:
        out.append(
            _row(
                "thicknesses",
                "Épaisseurs disponibles",
                f"{_fr(thicknesses['minimum_mm'])} à {_fr(thicknesses['maximum_mm'])} mm",
                thicknesses["source"],
                thicknesses["status"],
            )
        )
    if published:
        largest = max(published["tables"], key=lambda table: table["width_mm"] * table["height_mm"])
        cited = {"reference": "Site d’Oxymax, page « Découpe laser »", "dated": published["verified"]}
        out.append(
            _row(
                "published_thickness",
                "Épaisseurs découpées",
                f"{_fr(published['thickness_minimum_mm'])} à {_fr(published['thickness_maximum_mm'])} mm",
                "oxymax_public",
                **cited,
            )
        )
        out.append(
            _row(
                "published_table",
                "Plus grande table laser",
                f"{_fr(largest['width_mm'])} × {_fr(largest['height_mm'])} mm",
                "oxymax_public",
                **cited,
            )
        )
    out.append(_strength(rules.get("material")))
    out += _site(rules["site"])
    out.append(
        _row("hand_force", "Poussée de la main sur une languette", f"{_fr(DEFAULTS['hand_force_N'])} N", "default")
    )
    if rules["site"]["supports"] != "ground_stakes":
        out.append(
            _row(
                "edge_gap",
                "Vide toléré avant un appui",
                f"{_fr(100 * EDGE_GAP_FRACTION)} % de la portée, {_fr(EDGE_GAP_MAX_MM)} mm au plus",
                "default",
            )
        )
    return out


def _past(root):
    """Saved states of the profile before the current one, latest first, and how many could not be read."""
    folder = Path(root) / HISTORY
    if folder.is_symlink():
        raise InputError("Lien d’historique atelier refusé")
    states, unread = [], 0
    for path in folder.glob("*.json") if folder.is_dir() else []:
        try:
            if path.is_symlink() or path.stat().st_size > 65536:
                raise InputError("Historique atelier illisible")
            profile = workshop_profile.validate(read_json(path))
            if path.stem != f"{profile['revision']}-{workshop_profile.digest(profile)}":
                raise InputError("Historique atelier modifié")
            states.append((path.stem, profile))
        except (InputError, OSError, ValueError, KeyError, TypeError):
            unread += 1
    return sorted(states, key=lambda state: state[1]["revision"], reverse=True), unread


def _same(first, second):
    kept = ("value", "source", "date", "confirmed_by", "status", "measurement", "domain")
    return all(first.get(k) == second.get(k) for k in kept)


def _taken_back(profile, key, row):
    """The current profile with one past rule put back, or None when today's schema refuses it."""
    current = profile["rules"][key]
    try:
        return workshop_profile.validate(
            {**profile, "rules": {**profile["rules"], key: {field: row.get(field) for field in current}}}
        )
    except InputError:
        return None


def _rule_text(key, row):
    """A rule in few words: its figure when it has one, its sentence otherwise."""
    m = row.get("measurement")
    if not m:
        return row["value"]
    if key == "thicknesses":
        return f"{_fr(m['minimum'])} à {_fr(m['maximum'])} mm"
    if key == "long_bridges":
        return f"{_fr(m['value'])} mm au-delà de {_fr(m['length_mm'])} mm"
    if key == "thickness_factors":
        return f"ponts {_fr(m['bridges'])}, évidements {_fr(m['holes'])}, bords {_fr(m['borders'])}"
    if key == "sheet_formats":
        return ", ".join(f"{_fr(f['width_mm'])} × {_fr(f['height_mm'])}" for f in m["formats"]) + " mm"
    if key == "process":
        return PROCESS_NAMES.get(m["process"], "à confirmer")
    if "value" in m:
        return f"{_fr(m['value'])} {m['unit'].replace('m/m2', 'm/m²')}"
    return row["value"]


def _figures(row):
    return row["value"], row.get("measurement")


def _outside(key, row, scope):
    """Why a confirmation does not count for this project; empty when it does."""
    if workshop_profile.covers(row, key, scope):
        return ""
    if row.get("domain") is None:
        return "La tôle de cette confirmation n’a pas été enregistrée : elle reste provisoire ici."
    needed = workshop_profile.RULE_SCOPES.get(key, workshop_profile.SCOPE_KEYS)
    missing = [
        name
        for field, name, unknown in (("grade", "la nuance", None), ("process", "le procédé", "to_confirm"))
        if field in needed and scope[field] == unknown
    ]
    if missing:
        return f"Confirmée, mais il manque au projet {' et '.join(missing)} : elle reste provisoire ici."
    return "Confirmée pour une autre tôle ou un autre procédé : elle reste provisoire ici."


def _replaced(profile, past, scope):
    """Rules this workshop had confirmed and that a later entry replaced without confirming its own."""
    if not profile["name"]:
        return []
    labels, mine = workshop_profile.fields(profile["schema_version"]), workshop_profile.supplier_key(profile["name"])
    out = []
    for key, current in profile["rules"].items():
        if current["status"] == "confirmed":
            continue
        for stem, state in past:
            old = state["rules"].get(key)
            if old is None or old["status"] != "confirmed" or workshop_profile.supplier_key(state["name"]) != mine:
                continue
            if _taken_back(profile, key, old) is not None:
                out.append(
                    {
                        "key": key,
                        "label": labels[key],
                        "history": stem,
                        "current": _rule_text(key, current),
                        "confirmed": _rule_text(key, old),
                        "reference": old["source"],
                        "figures": _figures(old),
                        "date": old["date"],
                        "confirmed_by": old["confirmed_by"],
                        "note": _outside(key, old, scope) if profile["schema_version"] >= 7 else "",
                    }
                )
            break
    return out


def _undo(profile, past):
    """The rule the last save took back, so that it can be undone; None after any other save."""
    before = next((state for state in past if state[1]["revision"] == profile["revision"] - 1), None)
    if before is None or {**before[1], "revision": 0, "rules": 0} != {**profile, "revision": 0, "rules": 0}:
        return None
    changed = [key for key, row in profile["rules"].items() if not _same(row, before[1]["rules"][key])]
    if len(changed) != 1:
        return None
    key = changed[0]
    row = profile["rules"][key]
    if row["status"] != "confirmed" or before[1]["rules"][key]["status"] == "confirmed":
        return None
    if not any(
        key in state["rules"]
        and _same(row, {**{"measurement": row.get("measurement"), "domain": row.get("domain")}, **state["rules"][key]})
        for _, state in past
    ):
        return None
    return {
        "key": key,
        "label": workshop_profile.fields(profile["schema_version"])[key],
        "history": before[0],
        "current": _rule_text(key, row),
        "previous": _rule_text(key, before[1]["rules"][key]),
    }


def _choices(root):
    described = workshop_profile.with_scope(root, workshop_profile.load(root))
    past, unread = _past(root)
    profile = described["profile"]
    return described, past, unread, _replaced(profile, past, described["scope"]), _undo(profile, past)


def describe(root):
    from .cutting_workflow import prepare_project_analysis

    root, project = projects.load(root)
    prepared = prepare_project_analysis(root, project=project)
    in_force = rows(prepared.rules, prepared.brief)
    analysed = None
    if project["active_revision"] and not project["dirty"]:
        _, _, report = projects.active(root, project)
        try:
            analysed = rows(report["panels"][0]["rules"], prepared.brief)
        except (KeyError, TypeError):
            analysed = None  # an analysis from before these rules: to be made again
    to_analyse = analysed != in_force
    described, _, unread, replaced, undo = _choices(root)
    earlier = {item["key"]: item for item in replaced}
    for row in in_force:
        # The rules cite the source of a few keys only; the profile holds it for all.
        rule = described["profile"]["rules"].get(row["key"])
        if rule and row["origin_text"] == ORIGINS["workshop_profile"][1] and not row["reference"]:
            row.update(reference=rule["source"], date=rule["date"])
        if rule and row["origin"] == "workshop" and rule["status"] == "confirmed" and not row["confirmed"]:
            if described["profile"]["schema_version"] >= 7:
                row["note"] = " ".join(filter(None, (row["note"], _outside(row["key"], rule, described["scope"]))))
        past = earlier.get(row["key"])
        if past and rule and _figures(rule) != past["figures"] and row["reference"] == past["reference"]:
            # The profile keeps the source of the confirmed rule beside the value typed over it: that sheet says another.
            row.update(reference="", date="", note=" ".join(filter(None, (row["note"], "Saisi sans nouvelle source."))))
    for item in replaced:
        del item["figures"]
    return {
        "schema_version": 1,
        "kind": "ThresholdOrigins",
        "workshop": described["profile"]["name"],
        "etag": described["etag"],
        "rows": in_force,
        "replaced": replaced,
        "undo": undo,
        "conflict": bool(prepared.rules.get("workshop_conflict")),
        "to_analyse": to_analyse,
        "unread_history": unread,
    }


def restore(root, expected, key, history):
    """Take back a rule of the profile's history, or undo that: only what `describe` offers. The analysis is to redo."""
    with projects.project_writer(root) as root:
        described, past, _, replaced, undo = _choices(root)
        if expected != described["etag"]:
            raise InputError("Le profil atelier a changé. Relisez l’origine des seuils.", code="workshop_conflict")
        offered = {(item["key"], item["history"]) for item in [*replaced, *([undo] if undo else [])]}
        if (key, history) not in offered:
            raise InputError("Cette règle n’est plus proposée. Relisez l’origine des seuils.", code="workshop_conflict")
        row = dict(past)[history]["rules"][key]
        workshop_profile.save(root, expected, _taken_back(described["profile"], key, row), taken_back=key)
        return projects.snapshot(root)
