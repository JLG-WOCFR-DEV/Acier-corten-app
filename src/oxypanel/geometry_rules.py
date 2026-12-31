"""Workshop-rule resolution, cutting thresholds, and sheet-format fitting.

Extracted from ``geometry.py`` (Roadmap L2 / R4) with zero behaviour change.
"""

# Ordres de grandeur usuels (bilan du 17/10/2026, §C3), provisoires tant qu'Oxymax ne
# les a pas confirmés. Le jet d'eau, sans effet thermique, reprend le laser. Un procédé
# inconnu reçoit le facteur le plus strict (plasma), jamais une valeur plus tolérante.
THICKNESS_FACTORS = {
    "laser_fibre": {"bridges": 1.0, "holes": 1.0, "borders": 1.0},
    "plasma": {"bridges": 2.0, "holes": 1.5, "borders": 2.0},
    "jet_eau": {"bridges": 1.0, "holes": 1.0, "borders": 1.0},
}
STRICTEST_PROCESS = "plasma"
# Le brief de découpe nomme le laser sans préciser sa source.
PROCESS_ALIASES = {"laser": "laser_fibre"}
# Formats de tôle courants et marge de bord, provisoires. Oxymax ne publie que ses tables laser
# (oxymax_public.py), pas les formats de tôle en stock : ceux-ci restent à obtenir de l'atelier.
DEFAULT_SHEET_FORMATS = (
    {"width_mm": 1000.0, "height_mm": 2000.0},
    {"width_mm": 1250.0, "height_mm": 2500.0},
    {"width_mm": 1500.0, "height_mm": 3000.0},
)
SHEET_MARGIN_MM = 10.0
SOURCE_PHRASES = {
    "workshop_conflict": "conservateur en attente de résolution du conflit atelier",
    "workshop_profile": "du profil atelier",
    "cutting_brief": "du brief",
    "default": "de démonstration",
    "thickness_factor": "du facteur d'épaisseur provisoire",
    "long_bridge_factor": "des ponts longs, provisoire",
}
# Un pont long vibre et se voile plus qu'un pont court de même largeur : au-delà de
# LONG_BRIDGE_LENGTH_MM, il demande 1,5 fois le pont minimal (étude brise-vue du 26/10/2026,
# §5 : 4 mm, 6 mm s'il est long). Valeurs provisoires, à confirmer par Oxymax.
LONG_BRIDGE_FACTOR = 1.5
LONG_BRIDGE_LENGTH_MM = 100.0


def _profile_rule(workshop, key):
    return (workshop or {}).get("rules", {}).get(key, {})


def _rule(key, settings_value, brief_value, workshop, thickness, process):
    measured = _profile_rule(workshop, key).get("measurement")
    if measured is not None:
        absolute, source = float(measured["value"]), "workshop_profile"
        status = workshop["rules"][key]["status"]
    elif brief_value is not None and brief_value == settings_value:
        absolute, source, status = float(settings_value), "cutting_brief", "provisional"
    else:
        absolute, source, status = float(settings_value), "default", "provisional"
    # Facteur déclaré par l'atelier pour son procédé, sinon la table provisoire.
    declared = _profile_rule(workshop, "thickness_factors").get("measurement")
    if declared is not None:
        factor, factor_source = float(declared[key]), "workshop_profile"
        factor_status = workshop["rules"]["thickness_factors"]["status"]
    else:
        factor = THICKNESS_FACTORS.get(process, THICKNESS_FACTORS[STRICTEST_PROCESS])[key]
        factor_source, factor_status = "default", "provisional"
    term = factor * thickness
    governed = "thickness" if term > absolute else "absolute"
    if governed == "absolute":
        cited, cited_status = source, status
    elif factor_source == "workshop_profile":
        cited, cited_status = "workshop_profile", factor_status
    else:
        cited, cited_status = "thickness_factor", "provisional"
    citation = {}
    if cited == "workshop_profile":
        row = workshop["rules"][key if governed == "absolute" else "thickness_factors"]
        citation = {k: row[v] for k, v in (("rule_reference", "source"), ("rule_date", "date")) if row.get(v)}
    return {
        **citation,
        "threshold_mm": max(absolute, term),
        "source": cited,
        "status": cited_status,
        "governing_term": governed,
        "absolute_mm": absolute,
        "absolute_source": source,
        "absolute_status": status,
        "thickness_factor": factor,
        "factor_source": factor_source,
        "factor_status": factor_status,
        "thickness_term_mm": term,
    }


def _process(workshop, brief):
    """Procédé du profil atelier, sinon du brief, sinon à confirmer, avec sa provenance."""
    declared = _profile_rule(workshop, "process").get("measurement")
    if declared is not None and declared["process"] != "to_confirm":
        return declared["process"], "workshop_profile", workshop["rules"]["process"]["status"]
    if brief and brief["process"] != "to_confirm":
        return PROCESS_ALIASES.get(brief["process"], brief["process"]), "cutting_brief", "provisional"
    return "to_confirm", "default", "provisional"


def _declared(workshop, key, convert, fallback):
    """Mesure d'une rubrique du profil, convertie, avec sa provenance ; sinon la valeur provisoire."""
    measured = _profile_rule(workshop, key).get("measurement")
    if measured is None:
        return {"value": fallback, "source": "default", "status": "provisional"}
    return {"value": convert(measured), "source": "workshop_profile", "status": workshop["rules"][key]["status"]}


def _opening_rules(workshop):
    """Dégagement d'amorçage et largeur de fente, seulement quand l'atelier les a déclarés."""
    out = {}
    for key in ("lead_in", "slots"):
        measured = _profile_rule(workshop, key).get("measurement")
        if measured is not None:
            row = workshop["rules"][key]
            out[key] = {
                "threshold_mm": float(measured["value"]),
                "source": "workshop_profile",
                "status": row["status"],
                **{k: row[v] for k, v in (("rule_reference", "source"), ("rule_date", "date")) if row.get(v)},
            }
    return out


def _sheet_use(workshop):
    """Rive à retrancher des formats et rotation d'un quart de tour, selon ce que l'atelier déclare."""
    placement = _profile_rule(workshop, "placement").get("measurement")
    if placement is None:
        return {"margin_mm": SHEET_MARGIN_MM}
    return {
        "margin_mm": 0.0 if placement["edges_deducted"] else float(placement["edge_mm"]),
        "margin_source": "workshop_profile",
        "margin_status": workshop["rules"]["placement"]["status"],
        "quarter_turn": placement["rotations"] in ("quarter_turns", "free"),
    }


def analysis_rules(settings, workshop=None, brief=None, material=None, site=None):
    """Seuils d'analyse : mesures du profil atelier, sinon brief, sinon réglages.

    `workshop` est un profil validé (`workshop_profile.describe()["profile"]`),
    `brief` la spécification du brief de découpe. Chaque seuil vaut
    max(valeur absolue, k × épaisseur) selon le procédé. `material` (Material du
    projet) et `site` (bloc « Site et pose » du projet) accompagnent les seuils
    jusqu'aux indicateurs de tenue, qui les citent.
    """
    from .oxymax_public import rule as published_rule
    from .site_conditions import resolve as resolve_site
    from .workshop_profile import scoped, supplier_key

    profile_revision = (workshop or {}).get("revision")
    supplier = (brief or {}).get("supplier") or (workshop or {}).get("name")
    declared_process = _profile_rule(workshop, "process").get("measurement")
    incompatible = bool(
        workshop
        and brief
        and (
            (brief.get("supplier") and workshop.get("name") and supplier_key(brief["supplier"]) != supplier_key(workshop["name"]))
            or (
                declared_process
                and declared_process["process"] != "to_confirm"
                and brief.get("process") not in (None, "to_confirm")
                and PROCESS_ALIASES.get(brief["process"], brief["process"]) != declared_process["process"]
            )
        )
    )
    conflicting_profile = workshop if incompatible else None
    if incompatible:
        workshop = None
    process = _process(workshop, brief)[0]
    t = settings.thickness_mm
    # Une règle confirmée pour une autre nuance, épaisseur ou un autre procédé reste appliquée, mais
    # ne compte plus comme confirmée pour ce dossier.
    scope = {
        "grade": getattr(material, "grade", None) or (brief or {}).get("material"),
        "thickness_mm": t,
        "process": process,
    }
    scope_used = {"scope": scope} if (workshop or {}).get("schema_version", 0) >= 7 else {}
    workshop = scoped(workshop, scope)
    process, process_source, process_status = _process(workshop, brief)
    bridges = _rule("bridges", settings.ligament_alert_mm, brief and brief["bridge_mm"], workshop, t, process)
    holes = _rule("holes", settings.hole_alert_mm, brief and brief["hole_mm"], workshop, t, process)
    # Sans mesure atelier, la distance au bord reprend le pont : la bordure
    # continue du brief reste contrôlée à part (BORDER_INTERRUPTED).
    borders = _rule("borders", settings.ligament_alert_mm, brief and brief["bridge_mm"], workshop, t, process)
    if conflicting_profile:
        conflict_process = _process(conflicting_profile, brief)[0]
        for key, effective in (("bridges", bridges), ("holes", holes), ("borders", borders)):
            alternate = _rule(key, effective["absolute_mm"], None, conflicting_profile, t, conflict_process)
            if alternate["threshold_mm"] > effective["threshold_mm"]:
                effective.update(alternate)
                effective.update(
                    source="workshop_conflict",
                    status="provisional",
                    absolute_status="provisional",
                    factor_status="provisional",
                )
    thicknesses = None
    measured = (workshop or {}).get("rules", {}).get("thicknesses", {}).get("measurement")
    if measured is not None:
        thicknesses = {
            "minimum_mm": float(measured["minimum"]),
            "maximum_mm": float(measured["maximum"]),
            "source": "workshop_profile",
            "status": workshop["rules"]["thicknesses"]["status"],
        }
    reference = (brief or {}).get("stock_reference")
    stock = {"stock_reference": reference, "stock_options": [], "stock_revision": None} if reference else {}
    if workshop and workshop.get("schema_version", 0) >= 5:
        from .workshop_profile import stock_matches

        grade = material.grade if material is not None else (brief or {}).get("material")
        stock = {
            "stock_reference": reference,
            "stock_revision": workshop["revision"],
            "stock_options": stock_matches(
                workshop, grade, t, process, settings.panel_width_mm, settings.panel_height_mm
            ),
        }
        if brief and (
            supplier_key(brief.get("supplier", "")) != supplier_key(workshop["name"])
            or PROCESS_ALIASES.get(brief["process"], brief["process"]) != process
        ):
            stock["stock_options"] = []
        if reference is not None:
            stock["stock_options"] = [row for row in stock["stock_options"] if row["reference"] == reference]
    formats = _declared(
        workshop,
        "sheet_formats",
        lambda m: [dict(f) for f in m["formats"]],
        [dict(f) for f in DEFAULT_SHEET_FORMATS],
    )
    density = _declared(workshop, "cut_density", lambda m: float(m["value"]), None)
    if density["source"] == "workshop_profile":
        row = workshop["rules"]["cut_density"]
        domain = row["measurement"].get("domain")
        if domain is None:
            density["status"] = "provisional"
        elif (
            domain["grade"] != (getattr(material, "grade", None) or (brief or {}).get("material"))
            or domain["thickness_mm"] != t
            or domain["process"] != process
            or domain["window_mm"] > min(settings.panel_width_mm, settings.panel_height_mm)
        ):
            density = {"value": None, "source": "default", "status": "provisional", "outside_domain": True}
        else:
            density["window_mm"] = domain["window_mm"]
        if density["source"] == "workshop_profile":
            density.update(rule_reference=row.get("source", ""), rule_date=row.get("date", ""))
    long_bridges = {
        "threshold_mm": LONG_BRIDGE_FACTOR * bridges["threshold_mm"],
        "length_mm": LONG_BRIDGE_LENGTH_MM,
        "factor": LONG_BRIDGE_FACTOR,
        "source": "long_bridge_factor",
        "status": "provisional",
    }
    declared_long = _profile_rule(workshop, "long_bridges").get("measurement")
    if declared_long is not None:
        # The workshop's own rule replaces the factor, never below the minimum bridge in force.
        long_bridges = {
            "threshold_mm": max(float(declared_long["value"]), bridges["threshold_mm"]),
            "length_mm": float(declared_long["length_mm"]),
            "source": "workshop_profile",
            "status": workshop["rules"]["long_bridges"]["status"],
        }
    open_area = _declared(workshop, "open_area", lambda m: float(m["value"]), None)
    handling = _declared(workshop, "handling", lambda m: float(m["value"]), None)
    published = published_rule(supplier)
    return {
        **stock,
        **scope_used,
        **({"published_capacity": published} if published else {}),
        **({"workshop_conflict": True, "stock_revision": profile_revision} if incompatible else {}),
        "process": process,
        "process_source": process_source,
        "process_status": process_status,
        "thickness_mm": t,
        "bridges": bridges,
        "holes": holes,
        "borders": borders,
        "long_bridges": long_bridges,
        "thicknesses": thicknesses,
        "material": material.to_dict() if material is not None else None,
        "sheet_formats": {
            "formats": formats["value"],
            **_sheet_use(workshop),
            "source": formats["source"],
            "status": formats["status"],
        },
        "cut_density": density,
        "site": resolve_site(site),
        **_opening_rules(workshop),
        **({"open_area": open_area} if open_area["source"] == "workshop_profile" else {}),
        **({"handling": handling} if handling["source"] == "workshop_profile" else {}),
    }


def sheet_fit(width_mm, height_mm, sheets):
    """Plus petit format de tôle qui contient le panneau, marge de bord comprise, et son
    orientation ("portrait" : panneau dans le sens du format, "rotated" : tourné d'un quart
    de tour) ; None si aucun ne convient."""
    margin = 2 * sheets["margin_mm"]
    fits = []
    for sheet in sheets["formats"]:
        w, h = sheet["width_mm"] - margin, sheet["height_mm"] - margin
        for orientation, (a, b) in (("portrait", (width_mm, height_mm)), ("rotated", (height_mm, width_mm))):
            if orientation == "rotated" and not sheets.get("quarter_turn", True):
                continue
            if a <= w + 1e-9 and b <= h + 1e-9:
                fits.append((sheet["width_mm"] * sheet["height_mm"], orientation != "portrait", dict(sheet), orientation))
    if not fits:
        return None
    _, _, sheet, orientation = min(fits, key=lambda item: item[:2])
    return {"sheet": sheet, "orientation": orientation}


def _cites(rule):
    return {
        **{k: rule[k] for k in ("rule_reference", "rule_date") if k in rule},
        "threshold_mm": rule["threshold_mm"],
        "rule_source": rule["source"],
        "rule_status": rule["status"],
    }
