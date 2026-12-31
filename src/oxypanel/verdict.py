"""Verdict par critère d'un panneau : découpe, rigidité, planéité, format, épaisseur, manutention.

Chaque critère vaut « ok », « review » (à faire valider) ou « blocked » ; il cite les constats
qui le portent et la source de ses seuils : profil atelier confirmé, valeurs déclarées mais non
confirmées, ou défauts provisoires. Le verdict global est le pire des six. Tant qu'une source
n'est pas confirmée, aucun libellé ne dit « découpable » sans le qualifier : les seuils restent
provisoires jusqu'à leur confirmation par Oxymax.

`geometry_status` reste publié à côté, pour les lecteurs plus anciens.
"""

PROCESS_LABELS = {"laser_fibre": "laser fibre", "plasma": "plasma", "jet_eau": "jet d’eau"}
CRITERIA = {
    "cutting": "Découpe",
    "stiffness": "Rigidité",
    "flatness": "Planéité",
    "format": "Format",
    "thickness": "Épaisseur",
    "handling": "Manutention",
}
CODES = {
    "cutting": {
        "EMPTY",
        "INVALID",
        "DISCONNECTED_METAL",
        "CLOSE_CUTS",
        "CLOSE_CUTS_MORE",
        "SMALL_CUTOUT",
        "CUTOUT_NECK",
        "CUTOUT_TIP",
        "THIN_METAL",
        "LONG_BRIDGE",
        "LEAD_IN_CLEARANCE",
        "NARROW_SLOT",
        "EROSION_DISCONNECTION",
        "EROSION_COLLAPSE",
        "BORDER_INTERRUPTED",
        "IMAGE_READING",
        "STEPPED_CONTOUR",
        "BRIEF_SETTINGS_CHANGED",
        "WORKSHOP_CONFLICT",
    },
    "stiffness": {
        "WIND_YIELD",
        "NO_LOAD_PATH",
        "EDGE_GAP",
        "CORNER_PLACEMENT",
        "CANTILEVER",
        "STIFFENER_UNVERIFIED",
        "STIFFENER_INSUFFICIENT",
    },
    "flatness": {"CUT_DENSITY", "CUT_DENSITY_OUTSIDE_DOMAIN", "OPEN_AREA"},
    "format": {"SHEET_FORMAT", "LASER_TABLE_EXCEEDED"},
    "thickness": {
        "STOCK_TO_CONFIRM",
        "THICKNESS_OUTSIDE_PROFILE",
        "THICKNESS_OUTSIDE_PUBLISHED_RANGE",
        "MATERIAL_THICKNESS_OUTSIDE_SOURCE",
    },
    "handling": set(),
}
# Ces constats ne se règlent pas par une validation de l'atelier : la pièce ne tient pas dans
# la tôle, l'atelier n'a pas cette épaisseur, ou le panneau resterait plié au vent de calcul
# ou ne porterait rien jusqu'à ses appuis.
BLOCKING = {
    "WIND_YIELD",
    "NO_LOAD_PATH",
    "SHEET_FORMAT",
    "THICKNESS_OUTSIDE_PROFILE",
    "LASER_TABLE_EXCEEDED",
    "THICKNESS_OUTSIDE_PUBLISHED_RANGE",
}
STATUSES = ("ok", "review", "blocked")
SOURCES = ("default", "declared", "confirmed")
SOURCE_TEXTS = {
    "confirmed": "profil atelier confirmé",
    "declared": "valeurs déclarées, non confirmées par l'atelier",
    "default": "valeurs provisoires par défaut",
}
QUALIFIER = " selon les seuils provisoires"
# Critères que le profil atelier peut confirmer. La rigidité dépend du site et de la matière du
# projet, que l'atelier ne confirme pas : quand elle seule reste déclarée, le verdict le dit au lieu
# de laisser croire que les seuils de l'atelier sont encore provisoires.
WORKSHOP_CRITERIA = ("cutting", "flatness", "format", "thickness", "handling")
PROJECT_QUALIFIER = " : seuils atelier confirmés, site et matière du projet "
PROJECT_STATES = {"declared": "déclarés", "default": "provisoires"}
# Confirmation of one threshold, cited beside it in a line's detail.
CITED = {"confirmed": "profil atelier confirmé", "declared": "déclaré, non confirmé", "default": "provisoire"}
# Au-delà de deux personnes, la pose demande un moyen de levage.
HANDLING_PEOPLE = 2


def _status_label(criterion, status, source):
    if status == "review":
        return "À faire valider"
    if criterion == "cutting":
        text = "Découpable" if status == "ok" else "Non découpable"
    else:
        text = "Conforme" if status == "ok" else "Non conforme"
    return text + ("" if source == "confirmed" else QUALIFIER)


def _weakest(sources):
    return min(sources, key=SOURCES.index)


def _rule_source(source, status):
    """Provenance d'un seuil cité par analysis_rules ou par un constat."""
    if source == "workshop_profile":
        return "confirmed" if status == "confirmed" else "declared"
    if source in ("project_material", "project_site", "oxymax_public"):
        return "declared"
    return "default"


def _fr(value, digits=0):
    text = f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")
    return text.rstrip("0").rstrip(",") if digits else text


def _cutting(rules):
    # Every rule the detail cites counts, the provisional long-bridge factor included; the
    # detail names the confirmation of each group of thresholds.
    base = _weakest([_rule_source(rules[k]["source"], rules[k]["status"]) for k in ("bridges", "holes", "borders")])
    long = rules.get("long_bridges")
    source = _weakest([base, _rule_source(long["source"], long["status"])]) if long else base
    process = rules.get("process", "to_confirm")
    detail = (
        f"Ponts ≥ {_fr(rules['bridges']['threshold_mm'], 1)} mm, ouvertures ≥ {_fr(rules['holes']['threshold_mm'], 1)} mm, "
        f"bords ≥ {_fr(rules['borders']['threshold_mm'], 1)} mm ({CITED[base]})"
        + (
            f", ponts de plus de {_fr(long['length_mm'])} mm ≥ {_fr(long['threshold_mm'], 1)} mm "
            f"({CITED[_rule_source(long['source'], long['status'])]})"
            if long
            else ""
        )
        + (
            " ; procédé à confirmer : facteur d'épaisseur le plus strict (plasma)"
            if process == "to_confirm"
            else f" ; procédé {PROCESS_LABELS.get(process, process)}"
        )
        + "."
    )
    return source, detail


def _stiffness(flat):
    if not flat:
        return "default", "Indicateurs de tenue non calculés.", None
    origins = flat.get("site_origins") or {}
    site = "declared" if origins and all(v == "project_site" for v in origins.values()) else "default"
    material = "declared" if flat.get("yield_source") == "project_material" else "default"
    case = flat["supports"].get(flat.get("governing_support", "vertical_edges"), {})
    pressure = flat.get("design_pressure_kN_m2", flat.get("wind_pressure_kN_m2"))
    load = (
        f"vent de calcul {_fr(pressure, 2)} kN/m² (vent × coefficient de pression × γ)"
        if flat.get("load_factor")
        else f"vent {_fr(pressure, 2)} kN/m²"
    )
    missing = None
    if case.get("max_stress_MPa") is None:
        detail = f"Sous {load}, une section ne porte aucun métal continu."
    elif case.get("yield_ratio") is None:
        missing = "Limite élastique non renseignée dans la matière du projet"
        detail = f"{missing} : contrainte {_fr(case['max_stress_MPa'])} MPa sous {load}, comparée à aucune limite."
    else:
        detail = f"Contrainte {_fr(100 * case['yield_ratio'])} % de la limite élastique sous {load}."
    detail += _placement(flat.get("corner_placement"))
    if case.get("deflection_mm") is not None and case.get("deflection_limit_mm"):
        over = case["deflection_mm"] > case["deflection_limit_mm"]
        detail += (
            f" Flèche {_fr(case['deflection_mm'], 1)} mm "
            f"{'au-delà de' if over else 'dans'} la flèche admissible ({_fr(case['deflection_limit_mm'], 1)} mm), "
            "indicateur seulement."
        )
    return _weakest([site, material]), detail, missing


def _placement(placed):
    """Ce que la contrainte doit au placement des coins d'une photo redressée."""
    if not placed:
        return ""
    if not placed["stress_MPa"] and not placed["unsupported"]:
        return " Effet du placement des coins de la photo non mesuré."
    if not placed["stress_MPa"] or placed["stress_MPa"][1] is None:
        return " Si les coins de la photo bougent de 0,1 %, une section peut ne porter aucun métal continu."
    low, high = ((_fr(100 * v) for v in placed["yield_ratio"]) if placed["yield_ratio"]
                 else (_fr(v) for v in placed["stress_MPa"]))
    unit = "%" if placed["yield_ratio"] else "MPa"
    return f" De {low} à {high} {unit} si les coins de la photo bougent de 0,1 %."


def _flatness(flat, rules):
    if not flat:
        return "default", "Indicateurs de planéité non calculés."
    density_rule = rules.get("cut_density") or {}
    source = _rule_source(flat.get("cut_density_source"), density_rule.get("status"))
    detail = (
        f"Densité de coupe {_fr(flat['max_local_cut_density_m_per_m2'])} m/m² au plus dense, "
        f"seuil {_fr(flat['cut_density_limit_m_per_m2'])} m/m² ({CITED[source]}) ; ajour local {_fr(flat['max_local_open_percent'])} %"
    )
    # Analyses antérieures à l'alerte d'ajourage : pas de chiffre global à citer. Le repère d'ajour
    # global reste provisoire tant que le profil atelier (schéma 6) ne le déclare pas.
    if "open_percent" in flat:
        open_source = _rule_source(flat.get("open_percent_source"), flat.get("open_percent_status"))
        detail += (f", ajour global {_fr(flat['open_percent'])} % (repère {CITED[open_source]} "
                   f"{_fr(flat['max_open_percent'])} %)")
        source = _weakest([source, open_source])
    return source, detail + "."


def _format(rules, settings_size):
    from .geometry import sheet_fit

    sheets = rules.get("sheet_formats")
    if not sheets or not settings_size:
        return "default", "Formats de tôle non renseignés.", None
    source = _rule_source(sheets["source"], sheets["status"])
    fit = sheet_fit(*settings_size, sheets)
    origin = "du profil atelier" if sheets["source"] == "workshop_profile" else "courants, liste provisoire"
    if fit is None:
        detail = f"Aucun format {origin} ne contient le panneau (marge de bord {_fr(sheets['margin_mm'])} mm)."
    else:
        sheet = fit["sheet"]
        detail = (
            f"Tient dans une tôle {_fr(sheet['width_mm'])} × {_fr(sheet['height_mm'])} mm ({origin}"
            + (", panneau tourné" if fit["orientation"] == "rotated" else "")
            + f", marge {_fr(sheets['margin_mm'])} mm)."
        )
    return source, detail, fit


def _thickness(rules):
    thickness = rules.get("thicknesses")
    material = rules.get("material") or {}
    t = rules.get("thickness_mm")
    if "stock_options" in rules:
        rows = rules["stock_options"]
        ref = rules.get("stock_reference") or "Références atelier"
        confirmed = any(row["availability"] == "confirmed" for row in rows)
        return ("confirmed" if confirmed else "declared", f"{ref} · {_fr(t, 1)} mm · " +
                ("disponibilité confirmée pour cette commande." if confirmed else "disponibilité à confirmer."))
    if thickness:
        return (
            _rule_source(thickness["source"], thickness["status"]),
            f"{_fr(t, 1)} mm ; plage du profil atelier {_fr(thickness['minimum_mm'], 1)} à {_fr(thickness['maximum_mm'], 1)} mm.",
        )
    if material.get("yield_thickness_min_mm") is not None:
        return (
            "declared",
            f"{_fr(t, 1)} mm ; aucune plage d'épaisseurs dans le profil atelier, seule celle de la limite "
            f"élastique de la matière ({_fr(material['yield_thickness_min_mm'], 1)} à "
            f"{_fr(material['yield_thickness_max_mm'], 1)} mm).",
        )
    return "default", f"{_fr(t, 1)} mm ; aucune plage d'épaisseurs déclarée : à confirmer avec l'atelier."


def _handling(flat, mass_kg):
    flat = flat or {}
    limit = flat.get("handling_limit_kg", 25.0)
    source = _rule_source(flat.get("handling_source"), flat.get("handling_status"))
    people = 1 if mass_kg <= limit else 2 if mass_kg <= HANDLING_PEOPLE * limit else None
    text = {1: "une personne", 2: "deux personnes"}.get(people, "moyen de levage à prévoir")
    origin = "provisoire" if source == "default" else CITED[source]
    return (
        "ok" if people else "review",
        f"{_fr(mass_kg, 1)} kg : {text} (repère {origin} de {_fr(limit)} kg par personne).",
        source,
    )


def panel_verdict(analysis, panel_size_mm=None):
    """Verdict d'une analyse de panneau (`geometry.analyze`), constats éventuels du brief compris.

    `panel_size_mm` : (largeur, hauteur) du panneau pour le critère de format."""
    findings, rules, metrics = analysis["findings"], analysis["rules"], analysis["metrics"]
    flat = metrics.get("flatness")
    owner = {code: criterion for criterion, codes in CODES.items() for code in codes}
    members = {criterion: [] for criterion in CRITERIA}
    for index, item in enumerate(findings):
        members[owner.get(item["code"], "cutting")].append(index)
    stiffness_source, stiffness_detail, missing_yield = _stiffness(flat)
    format_source, format_detail, fit = _format(rules, panel_size_mm)
    handling_status, handling_detail, handling_source = _handling(flat, metrics["mass_kg"])
    sources = {
        "cutting": _cutting(rules),
        "stiffness": (stiffness_source, stiffness_detail),
        "flatness": _flatness(flat, rules),
        "format": (format_source, format_detail),
        "thickness": _thickness(rules),
        "handling": (handling_source, handling_detail),
    }
    lines = []
    for criterion, label in CRITERIA.items():
        indices = members[criterion]
        codes = [findings[i]["code"] for i in indices]
        if any(findings[i]["severity"] == "error" or findings[i]["code"] in BLOCKING for i in indices):
            status = "blocked"
        elif indices:
            status = "review"
        else:
            status = "ok"
        if criterion == "stiffness" and status == "ok" and missing_yield:
            status = "review"
        if criterion in ("stiffness", "flatness") and status == "ok" and not flat:
            status = "review"
        if criterion == "handling" and status == "ok":
            status = handling_status
        source, detail = sources[criterion]
        # A finding's own rule can be weaker than the criterion's thresholds: the line keeps the weakest.
        cited = [findings[i].get("evidence") or {} for i in indices]
        source = _weakest([source] + [_rule_source(e["rule_source"], e.get("rule_status")) for e in cited
                                      if "rule_source" in e])
        lines.append(
            {
                "criterion": criterion,
                "label": label,
                "status": status,
                "status_label": _status_label(criterion, status, source),
                "source": source,
                "source_text": SOURCE_TEXTS[source],
                "finding_indices": indices,
                "codes": codes,
                "detail": detail,
            }
        )
    verdict = summarize(lines)
    if fit is not None:
        verdict["sheet"] = fit
    return verdict


def summarize(lines):
    """Verdict global : le pire des critères, qualifié tant qu'une source n'est pas confirmée."""
    status = max((line["status"] for line in lines), key=STATUSES.index)
    source = _weakest([line["source"] for line in lines])
    label = {"ok": "Découpable", "review": "À faire valider", "blocked": "Non découpable"}[status]
    workshop = _weakest([line["source"] for line in lines if line["criterion"] in WORKSHOP_CRITERIA] or [source])
    if status != "review" and source != "confirmed":
        label += PROJECT_QUALIFIER + PROJECT_STATES[source] if workshop == "confirmed" else QUALIFIER
    return {"schema_version": 1, "status": status, "label": label, "source": source, "criteria": lines}


def attach(analysis, panel_size_mm):
    """Calcule (ou recalcule, après ajout de constats) le verdict d'une analyse de panneau."""
    analysis["verdict"] = panel_verdict(analysis, panel_size_mm)
    return analysis


def combine(verdicts):
    """Verdict d'un rapport : pour chaque critère, le pire des panneaux et la plus faible source."""
    if not verdicts:
        return None
    lines = []
    for criterion, label in CRITERIA.items():
        rows = [line for verdict in verdicts for line in verdict["criteria"] if line["criterion"] == criterion]
        status = max((row["status"] for row in rows), key=STATUSES.index)
        source = _weakest([row["source"] for row in rows])
        lines.append(
            {
                "criterion": criterion,
                "label": label,
                "status": status,
                "status_label": _status_label(criterion, status, source),
                "source": source,
                "source_text": SOURCE_TEXTS[source],
                "panels": [i + 1 for i, verdict in enumerate(verdicts) for row in verdict["criteria"]
                           if row["criterion"] == criterion and row["status"] != "ok"],
            }
        )
    return summarize(lines)
