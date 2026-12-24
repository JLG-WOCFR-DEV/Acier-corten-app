"""Questions to ask the workshop before ordering, with what the project already assumes.

Every value carries its unit, the sheet it holds for, a status, a dated source and the person who
confirmed it. Four statuses are kept apart: published by the workshop on its site, assumed by this
project, confirmed for this very sheet, or confirmed for another one and to be asked again. The
sheet is text to read and copy: nothing here is sent, ordered or written to the project.
"""

from datetime import date

from . import dossier_inputs, oxymax_public, workshop_profile
from .flatness import DEFAULTS
from .geometry import SHEET_MARGIN_MM

STATUS_LABELS = {
    "confirmed": "Confirmé pour ce dossier",
    "reconfirm": "À reconfirmer",
    "assumed": "Hypothèse",
    "published": "Publié",
    "missing": "À demander",
}
# The most useful answer a row holds gives its status.
ORDER = ("confirmed", "reconfirm", "assumed", "published")
PROCESS_LABELS = {"laser_fibre": "laser fibre", "plasma": "plasma", "jet_eau": "jet d’eau"}
FINISH_LABELS = {"raw": "brut", "pre_weathered": "pré-patiné", "other": "autre, voir la règle"}
DIRECTION_LABELS = {
    "outer_ccw_inner_cw": "extérieur antihoraire, intérieurs horaires",
    "outer_cw_inner_ccw": "extérieur horaire, intérieurs antihoraires",
    "any": "sens indifférent",
}
ROTATION_LABELS = {
    "none": "aucune rotation",
    "half_turn": "demi-tour seulement",
    "quarter_turns": "quarts de tour",
    "free": "rotation libre",
}
AVAILABILITY_LABELS = {"capacity": "capacité machine", "quote": "sur devis", "confirmed": "disponible"}
APP = "Repère provisoire de l’application"
STUDY = "Étude brise-vue du 26 octobre 2026, repère non confirmé"
REVIEW = "Bilan du 17 octobre 2026, ordre de grandeur non confirmé"

# (key, group, label, question). `placement.*` rows split one profile rule into the questions it answers.
QUESTIONS = (
    ("material", "sheet", "Nuance", "Quelle nuance autopatinable exacte, avec quelle référence et quel certificat matière ?"),
    ("thicknesses", "sheet", "Épaisseur", "Quelles épaisseurs nominales dans cette nuance, avec quelle tolérance d’épaisseur ?"),
    ("sheet_formats", "sheet", "Format de tôle", "Quel format brut, et quelle surface utile une fois les rives déduites ?"),
    ("process", "sheet", "Procédé", "Quel procédé de coupe pour cette nuance et cette épaisseur ?"),
    ("finish", "sheet", "Finition", "Quel état de surface à la livraison ?"),
    ("bridges", "cut", "Pont court", "Quelle largeur minimale pour un pont court ?"),
    ("long_bridges", "cut", "Pont long", "Quelle largeur minimale pour un pont long, et à partir de quelle longueur ?"),
    ("holes", "cut", "Trou", "Quelle dimension minimale pour un trou ou un ajour ?"),
    ("slots", "cut", "Fente", "Quelle largeur minimale pour une fente, et sur quelle longueur ?"),
    ("inner_radius", "cut", "Rayon intérieur", "Quel rayon minimal dans un angle rentrant ?"),
    ("borders", "cut", "Bord", "Quelle distance minimale entre une découpe et le bord de la pièce ?"),
    ("thickness_factors", "cut", "Effet de l’épaisseur", "Ces minimums suivent-ils l’épaisseur, et dans quel rapport ?"),
    ("cut_density", "cut", "Densité de coupe", "Quelle longueur de coupe maximale par surface, mesurée sur quelle fenêtre ?"),
    ("open_area", "cut", "Ajour global", "Quelle part de vide maximale dans un panneau ?"),
    ("lead_in", "cut", "Amorçage", "Quel dégagement pour l’amorçage dans les petits ajours ?"),
    ("kerf", "cut", "Trait de coupe", "Quelle largeur de trait, et qui la compense : le dessin ou votre FAO ?"),
    ("tolerance", "cut", "Tolérance de coupe", "Quelle tolérance dimensionnelle sur les contours ?"),
    ("warp", "cut", "Voile", "Quel voile prévoir après découpe, et quelles zones de ce dessin sont à risque ?"),
    ("placement.edge", "nesting", "Rives", "Quelle rive laisser au bord de la tôle ?"),
    ("placement.spacing", "nesting", "Espacement", "Quel espacement entre deux pièces ?"),
    ("placement.cut", "nesting", "Trait et entrées de coupe", "Cet espacement comprend-il le trait et les entrées de coupe ?"),
    ("placement.rotations", "nesting", "Rotations", "Quelles rotations de la pièce sont admises sur la tôle ?"),
    ("placement.face", "nesting", "Sens de face", "Une face ou un sens de laminage est-il imposé ?"),
    ("handling", "delivery", "Manutention", "Quelle masse et quelle taille de pièce au plus pour la manutention et l’emballage ?"),
    ("dxf", "delivery", "Convention DXF", "Quels calques, quelle unité et quel sens des contours attendez-vous dans le DXF ?"),
    ("quantities", "delivery", "Quantités et délai", "Quel délai et quel minimum de commande pour ces quantités ?"),
)
GROUPS = (
    ("sheet", "Tôle"),
    ("cut", "Découpe"),
    ("nesting", "Placement sur la tôle"),
    ("delivery", "Fichiers et livraison"),
)


def _fr(value):
    return f"{value:.10g}".replace(".", ",")


def _mm(value):
    return _fr(value) + " mm"


def _sizes(rows):
    return " ; ".join(f"{_fr(r['width_mm'])} × {_fr(r['height_mm'])} mm" for r in rows)


def _day(value):
    return date.fromisoformat(value).strftime("%d/%m/%Y") if value else ""


def scope_text(scope, keys=workshop_profile.SCOPE_KEYS):
    """Portée en clair ; une donnée absente est nommée, jamais remplacée."""
    parts = []
    if "grade" in keys:
        parts.append(scope["grade"] or "nuance à préciser")
    if "thickness_mm" in keys:
        parts.append(_mm(scope["thickness_mm"]))
    if "process" in keys:
        parts.append(PROCESS_LABELS.get(scope["process"], "procédé à confirmer"))
    return ", ".join(parts)


def _measured(key, m):
    """Mesure d'une règle du profil, en clair et avec son unité."""
    rule, _, part = key.partition(".")
    if rule == "placement":
        return {
            "edge": _mm(m["edge_mm"]) + (", déjà déduite des formats" if m["edges_deducted"] else ", à déduire du format"),
            "spacing": _mm(m["spacing_mm"]),
            "cut": "compris dans l’espacement" if m["spacing_covers_cut"] else "à ajouter à l’espacement",
            "rotations": ROTATION_LABELS[m["rotations"]],
            "face": "face imposée" if m["face"] == "fixed" else "face indifférente",
        }[part]
    if rule == "thicknesses":
        return f"{_fr(m['minimum'])} à {_mm(m['maximum'])}"
    if rule == "sheet_formats":
        return _sizes(m["formats"])
    if rule == "process":
        return PROCESS_LABELS.get(m["process"], "à confirmer")
    if rule == "finish":
        return FINISH_LABELS[m["finish"]]
    if rule == "dxf":
        return f"calques {m['outer_layer']} et {m['inner_layer']}, {DIRECTION_LABELS[m['direction']]}"
    if rule == "thickness_factors":
        return f"ponts {_fr(m['bridges'])} × e, trous {_fr(m['holes'])} × e, bords {_fr(m['borders'])} × e"
    if rule == "long_bridges":
        return f"{_mm(m['value'])} au-delà de {_mm(m['length_mm'])}"
    if rule == "handling":
        return f"{_fr(m['value'])} kg par personne"
    if rule == "cut_density":
        window = m.get("domain", {}).get("window_mm")
        return f"{_fr(m['value'])} m/m²" + (f" sur une fenêtre de {_mm(window)}" if window else "")
    return f"{_fr(m['value'])} {m['unit']}"


def _value(status, text, scope, source, dated, by="", reason=""):
    return {
        "status": status,
        "status_label": STATUS_LABELS[status],
        "text": text,
        "scope": scope,
        "source": source,
        "date": dated,
        "confirmed_by": by,
        "reason": reason,
    }


def _from_profile(key, profile, scope):
    """Value the workshop profile holds, or None. A confirmation counts for the sheet it was given for."""
    rule = key.partition(".")[0]
    row = profile["rules"].get(rule)
    if row is None or (not row["value"] and row.get("measurement") is None):
        return None
    measured = row.get("measurement")
    if rule == "process" and measured == {"process": "to_confirm"} and not row["value"]:
        return None
    text = _measured(key, measured) if measured is not None else row["value"]
    keys = workshop_profile.RULE_SCOPES.get(rule, workshop_profile.SCOPE_KEYS)
    everywhere = "toute tôle de l’atelier"
    source, dated = row["source"] or "Profil atelier, source non précisée", row["date"]
    if row["status"] != "confirmed":
        return _value("assumed", text, scope_text(scope, keys) if keys else everywhere, source, dated)
    if workshop_profile.covers(row, rule, scope):
        return _value("confirmed", text, scope_text(scope, keys) if keys else everywhere, source, dated, row["confirmed_by"])
    domain = row.get("domain")
    if domain is None:
        given, reason = "portée non enregistrée", "La tôle pour laquelle cette règle a été confirmée n’a pas été enregistrée."
    else:
        given = scope_text(domain, keys)
        reason = f"Confirmée pour {given} ; ce dossier demande {scope_text(scope, keys)}."
    return _value("reconfirm", text, given, source, dated, row["confirmed_by"], reason)


def _stock(rules, reference, bound):
    """Sheets the catalogue holds for this panel. An availability holds for the drawing it was given for."""
    out = []
    for row in rules.get("stock_options", []):
        if reference is not None and row["reference"] != reference:
            continue
        text = f"{row['reference']} : {_sizes([row])}, {_mm(row['thickness_mm'])}"
        if row["tolerance_mm"] is not None:
            text += f" ± {_mm(row['tolerance_mm'])}"
        text += f", {AVAILABILITY_LABELS[row['availability']]}"
        stated = f"{row['grade']}, {_mm(row['thickness_mm'])}, {PROCESS_LABELS[row['process']]}"
        if row["availability"] != "confirmed":
            out.append(_value("assumed", text, stated, row["source"], row["date"]))
        elif row["reference"] in bound:
            out.append(_value("confirmed", text, stated, row["source"], row["date"]))
        else:
            out.append(_value("reconfirm", text, stated, row["source"], row["date"], "",
                              "Disponibilité donnée pour un autre dessin ; à redemander."))
    return out


def _published(key, supplier):
    """What Oxymax states on its site; nothing for another workshop."""
    if not oxymax_public.applies(supplier):
        return None
    data = oxymax_public.load()
    laser, urls = data["laser"], {k: row["url"] for k, row in data["sources"].items()}
    text, scope, source = {
        "material": (", ".join(data["grades"]["published"]), "nuances citées", urls["grades"]),
        "thicknesses": (
            f"{_fr(laser['thickness_minimum_mm'])} à {_mm(laser['thickness_maximum_mm']['steel'])}",
            "acier au laser, sans précision de nuance",
            urls["laser"],
        ),
        "sheet_formats": (
            "tables laser de " + _sizes(laser["tables_mm"]),
            "taille des machines, pas des tôles en stock",
            urls["laser"],
        ),
        "process": (
            "laser " + " et ".join({"fibre": "fibre", "co2": "CO₂"}[p] for p in laser["processes"]),
            "sans précision de nuance ni d’épaisseur",
            urls["laser"],
        ),
    }.get(key, (None, None, None))
    return _value("published", text, scope, source, data["verified"]) if text else None


def _assumed(key, settings, rules, scope, quantities, today):
    """Value the project uses when the profile says nothing, with where it comes from."""
    here = f"Réglages du projet au {_day(today)}"
    where = scope_text(scope)

    def threshold(name):
        rule = rules[name]
        if rule["governing_term"] == "thickness":
            text = f"{_mm(rule['threshold_mm'])}, soit {_fr(rule['thickness_factor'])} × l’épaisseur"
            return text, where, REVIEW, "2026-10-17"
        source = "Brief de découpe du projet" if rule["source"] == "cutting_brief" else here
        return _mm(rule["threshold_mm"]), where, source, today

    if key == "material":
        row = (scope["grade"], "ce projet", here, today) if scope["grade"] else None
    elif key == "thicknesses":
        row = (_mm(settings.thickness_mm), "ce projet", here, today)
    elif key == "sheet_formats" and rules["sheet_formats"]["source"] == "default":
        row = (_sizes(rules["sheet_formats"]["formats"]), "formats courants du commerce", APP, today)
    elif key == "process" and rules["process"] != "to_confirm":
        row = (PROCESS_LABELS[rules["process"]], "ce projet", "Brief de découpe du projet", today)
    elif key in ("bridges", "holes", "borders"):
        row = threshold(key)
    elif key == "long_bridges":
        rule = rules["long_bridges"]
        row = (f"{_mm(rule['threshold_mm'])} au-delà de {_mm(rule['length_mm'])}", where, STUDY, "2026-10-26")
    elif key == "thickness_factors":
        row = (_measured(key, {k: rules[k]["thickness_factor"] for k in ("bridges", "holes", "borders")}), where, REVIEW,
               "2026-10-17")
    elif key == "cut_density":
        row = (f"{_fr(DEFAULTS['cut_density_m_per_m2_per_mm'] * settings.thickness_mm)} m/m² sur une fenêtre de "
               f"{_mm(DEFAULTS['window_mm'])}", where, APP, today)
    elif key == "open_area":
        row = (f"{_fr(DEFAULTS['max_open_percent'])} %", where, STUDY, "2026-10-26")
    elif key == "placement.edge":
        row = (_mm(SHEET_MARGIN_MM), "contrôle du format de tôle", APP, today)
    elif key == "handling":
        row = (f"{_fr(DEFAULTS['handling_kg'])} kg par personne", "pose à la main", APP, today)
    elif key == "dxf":
        row = ("millimètres, calques DECOUPE_EXTERIEURE et DECOUPE_INTERIEURE, extérieur antihoraire, "
               "intérieurs horaires, trait non compensé", "fichiers joints", "Convention de l’application", today)
    elif key == "quantities" and quantities:
        row = (" + ".join(f"{q} × panneau {i}" for i, q in enumerate(quantities, 1)), "ce projet",
               f"Quantités du dossier au {_day(today)}", today)
    else:
        row = None
    return _value("assumed", *row) if row else None


def build(name, settings, profile, rules, scope, *, quantities=None, reference=None, bound=(), today=None):
    """Rows by group, from the profile as stored and the rules the analysis applies."""
    today = today or date.today().isoformat()
    groups = {key: [] for key, _ in GROUPS}
    for key, group, label, question in QUESTIONS:
        held = _from_profile(key, profile, scope)
        values = [held] if held else []
        if key == "sheet_formats":
            values += _stock(rules, reference, bound)
        if not held:
            values.append(_assumed(key, settings, rules, scope, quantities, today))
        elif key == "thicknesses" and held["status"] != "confirmed":
            values.append(_assumed(key, settings, rules, scope, quantities, today))
        values.append(_published(key, profile["name"]))
        values = [v for v in values if v]
        status = next((s for s in ORDER if any(v["status"] == s for v in values)), "missing")
        groups[group].append({"key": key, "label": label, "question": question, "status": status,
                              "status_label": STATUS_LABELS[status], "values": values})
    rows = [row for items in groups.values() for row in items]
    sheet = {
        "schema_version": 1,
        "kind": "SupplierQuestions",
        "prepared": today,
        "supplier": profile["name"] or "Oxymax",
        "project_name": name,
        "panel": {"width_mm": settings.panel_width_mm, "height_mm": settings.panel_height_mm,
                  "thickness_mm": settings.thickness_mm, "count": settings.panels},
        "scope": scope,
        "scope_text": scope_text(scope),
        "groups": [{"id": key, "label": label, "rows": groups[key]} for key, label in GROUPS],
        "counts": {status: sum(row["status"] == status for row in rows) for status in STATUS_LABELS},
        "authorizes_order": False,
    }
    return {**sheet, "text": message(sheet)}


def message(sheet):
    """The questions still open, ready to paste into a message the user writes and sends."""
    panel = sheet["panel"]
    lines = [
        "Bonjour,",
        "",
        f"Projet « {sheet['project_name']} » : {panel['count']} panneau{'x' if panel['count'] > 1 else ''} de "
        f"{_fr(panel['width_mm'])} × {_mm(panel['height_mm'])}, {sheet['scope_text']}.",
        "Pour préparer le dessin, pourriez-vous préciser les points suivants ? Chaque réponse vaudra pour cette "
        "nuance, cette épaisseur et ce procédé, sauf indication contraire.",
    ]
    number = 0
    for group in sheet["groups"]:
        rows = [row for row in group["rows"] if row["status"] != "confirmed"]
        if rows:
            lines += ["", group["label"]]
        for row in rows:
            number += 1
            lines.append(f"{number}. {row['question']}")
            for value in row["values"]:
                if value["status"] == "published":
                    lines.append(f"   Votre site indique : {value['text']} (relevé du {_day(value['date'])}).")
                elif value["status"] == "assumed":
                    lines.append(f"   Hypothèse actuelle : {value['text']}.")
                elif value["status"] == "reconfirm":
                    lines.append(f"   Déjà indiqué : {value['text']}. {value['reason']}")
    if not number:
        lines[-1] = "Toutes les règles demandées sont confirmées pour cette tôle."
    lines += [
        "",
        "Merci de dater votre réponse et d’indiquer qui la confirme.",
        "Ce message est une demande de renseignements ; il ne vaut pas commande.",
    ]
    return "\n".join(lines)


def describe(root):
    """Question sheet of a saved project; read only."""
    from .cutting_workflow import prepare_project_analysis

    prepared = prepare_project_analysis(root)
    project, brief = prepared.project, prepared.brief
    profile = workshop_profile.load(prepared.root)["profile"]
    declared = dossier_inputs.describe(prepared.root, project)
    quantities = declared["inputs"]["quantities"]["values"] if declared["quantity_state"] == "current" else None
    bindings = workshop_profile.stock_bindings(project)
    bound = ()
    if bindings and not project["dirty"]:
        shapes = workshop_profile.active_shapes(prepared.root, project)
        bound = tuple(reference for reference, held in bindings.items() if shapes and all(s in held for s in shapes))
    return build(
        project["name"], prepared.settings, profile, prepared.rules,
        workshop_profile.project_scope(profile, project, brief),
        quantities=quantities, reference=prepared.rules.get("stock_reference"), bound=bound,
    )
