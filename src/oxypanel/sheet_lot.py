"""How many sheets a lot consumes: what the workshop declared, and what is still unknown.

The quotation keeps its historical grid, one piece type at a time, without margin nor cut. This module sets the lot
beside it: the same pieces placed together with the edges, spacing and rotations the workshop declared. Without those
figures there is no mixed placement, only the nominal estimate and the list of what is missing.

A placement is an illustration for a consultation. It holds rectangles only, fills no opening, turns no face over and
gives neither a cutting order nor a contour change. Nothing says it is the smallest number of sheets.
"""

import math
from itertools import product

from . import dossier_inputs, projects, workshop_profile
from .cutting_workflow import prepare_project_analysis
from .flatness import DEFAULTS
from .mechanical_case import digest, file_digest
from .model import InputError
from .quotation import _allocation

MAX_COPIES = 400
MAX_SHEETS = MAX_COPIES
TOLERANCE = 1e-6
PLACEMENT_NOTE = (
    "Rectangles placés avec les distances déclarées, sans remplir les ajours. C’est une illustration pour la "
    "consultation : ni ordre de coupe, ni minimum démontré, ni accord de l’atelier."
)


def footprint(piece):
    return piece["width_mm"], piece["height_mm"]


def _turns(piece, rotations):
    """Sizes allowed on the sheet. A half turn keeps the rectangle, so it changes nothing here."""
    w, h = footprint(piece)
    return [(w, h, False)] + ([(h, w, True)] if rotations in ("quarter_turns", "free") and w != h else [])


def _copies(pieces):
    return [(piece, copy) for piece in pieces for copy in range(1, piece["quantity"] + 1)]


def _fill(copies, sheet, rule, order, policy):
    """Free rectangles, best short side first. Each piece reserves its spacing on its right and lower sides.

    `policy` holds every piece upright or turned when that fits an empty sheet, or lets each choose.
    """
    gap, edge = rule["gap_mm"], rule["edge_mm"]
    width, height = sheet["width_mm"] - 2 * edge + gap, sheet["height_mm"] - 2 * edge + gap
    free, placed, missing = [], [], []

    def turns(piece):
        fits = [t for t in _turns(piece, rule["rotations"]) if t[0] + gap <= width + TOLERANCE and t[1] + gap <= height + TOLERANCE]
        return [t for t in fits if policy is None or t[2] is policy] or fits

    for piece, copy in sorted(copies, key=lambda c: (order(c[0]), str(c[0]["id"]), c[1])):
        best, options = None, turns(piece)
        for number, spaces in enumerate(free):
            for x, y, w, h in spaces:
                for a, b, turned in options:
                    if a + gap <= w + TOLERANCE and b + gap <= h + TOLERANCE:
                        score = (number, min(w - a - gap, h - b - gap), x, y, turned)
                        if best is None or score < best[0]:
                            best = score, (x, y, w, h), a, b, turned
            if best:
                break
        if best is None:
            if not options or len(free) >= MAX_SHEETS:
                missing.append({"id": piece["id"], "copy": copy})
                continue
            free.append([(0.0, 0.0, width, height)])
            a, b, turned = options[0]
            best = (len(free) - 1, 0, 0, 0, turned), (0.0, 0.0, width, height), a, b, turned
        number, (x, y, w, h), a, b, turned = best[0][0], *best[1:]
        spaces = free[number]
        spaces.remove((x, y, w, h))
        # Guillotine split along the shorter remainder: two disjoint free rectangles.
        right, below = w - a - gap, h - b - gap
        if right < below:
            split = [(x + a + gap, y, right, b + gap), (x, y + b + gap, w, below)]
        else:
            split = [(x + a + gap, y, right, h), (x, y + b + gap, a + gap, below)]
        spaces += [s for s in split if s[2] > TOLERANCE and s[3] > TOLERANCE]
        placed.append({"id": piece["id"], "copy": copy, "sheet": number + 1, "x_mm": x + edge, "y_mm": y + edge,
                       "width_mm": a, "height_mm": b, "turned": turned})
    return {"sheets": len(free), "placed": placed, "missing": missing}


def check(pieces, sheet, rule, result):
    """Independent reading of a placement: copies, sizes, turns, edges and distances. Returns the faults found."""
    faults, expected = [], {(p["id"], copy): p for p, copy in _copies(pieces)}
    seen, by_sheet = set(), {}
    for row in result["placed"]:
        key = (row["id"], row["copy"])
        if key not in expected or key in seen:
            faults.append(f"{row['id']} n° {row['copy']} : exemplaire inconnu ou placé deux fois")
            continue
        seen.add(key)
        size = (row["width_mm"], row["height_mm"], row["turned"])
        if not any(size[2] == t[2] and math.isclose(size[0], t[0]) and math.isclose(size[1], t[1])
                   for t in _turns(expected[key], rule["rotations"])):
            faults.append(f"{row['id']} n° {row['copy']} : taille ou rotation non permise")
        if (min(row["x_mm"], row["y_mm"]) < rule["edge_mm"] - TOLERANCE
                or row["x_mm"] + row["width_mm"] > sheet["width_mm"] - rule["edge_mm"] + TOLERANCE
                or row["y_mm"] + row["height_mm"] > sheet["height_mm"] - rule["edge_mm"] + TOLERANCE):
            faults.append(f"{row['id']} n° {row['copy']} : trop près de la rive")
        by_sheet.setdefault(row["sheet"], []).append(row)
    left = {(row["id"], row["copy"]) for row in result["missing"]}
    if seen & left or seen | left != set(expected) or len(left) != len(result["missing"]):
        faults.append("exemplaire ni placé ni annoncé manquant, ou compté deux fois")
    if set(by_sheet) != set(range(1, result["sheets"] + 1)):
        faults.append("nombre de tôles différent des tôles occupées")
    closest = None
    for rows in by_sheet.values():
        for i, a in enumerate(rows):
            for b in rows[i + 1:]:
                dx = max(b["x_mm"] - a["x_mm"] - a["width_mm"], a["x_mm"] - b["x_mm"] - b["width_mm"])
                dy = max(b["y_mm"] - a["y_mm"] - a["height_mm"], a["y_mm"] - b["y_mm"] - b["height_mm"])
                distance = math.hypot(max(dx, 0), max(dy, 0)) if max(dx, dy) >= 0 else max(dx, dy)
                closest = distance if closest is None else min(closest, distance)
                if distance < rule["gap_mm"] - TOLERANCE:
                    faults.append(f"{a['id']} et {b['id']} : écart insuffisant, tôle {a['sheet']}")
    return faults, closest


ORDERS = (
    lambda p: -p["width_mm"] * p["height_mm"],
    lambda p: -max(footprint(p)),
    lambda p: -p["height_mm"],
    lambda p: -p["width_mm"],
)


def mixed_grid(pieces, sheets, rule):
    """The whole lot on one sheet format: the least gross area among a few fill orders and formats."""
    copies = _copies(pieces)
    if len(copies) > MAX_COPIES:
        raise InputError(f"Placement : au plus {MAX_COPIES} pièces à la fois.")
    best = None
    for sheet in sheets:
        for order, policy in product(ORDERS, (None, False, True)):
            result = _fill(copies, sheet, rule, order, policy)
            area = result["sheets"] * sheet["width_mm"] * sheet["height_mm"]
            score = (len(result["missing"]), area, result["sheets"])
            if best is None or score < best[0]:
                best = score, sheet, result, area
    if best is None:
        raise InputError("Placement : aucun format de tôle.")
    _, sheet, result, area = best
    faults, closest = check(pieces, sheet, rule, result)
    if faults:
        raise InputError("Placement refusé par son contrôle : " + " ; ".join(faults[:3]) + ".")
    complete = not result["missing"]
    used = sum(row["width_mm"] * row["height_mm"] for row in result["placed"])
    return {
        "sheet": sheet, **result, "complete": complete, "closest_mm": closest,
        # A partial placement never enters a total.
        "gross_area_mm2": area if complete else None,
        "outside_percent": round(100 * (1 - used / area), 2) if complete else None,
    }


def historical(pieces, sheets):
    """The quotation's own grid, one type at a time, kept as the reference: no edge, no spacing, free turns."""
    rows = [{"panel": p["id"], "width_mm": p["width_mm"], "height_mm": p["height_mm"], "quantity": p["quantity"]} for p in pieces]
    found = _allocation(rows, sheets)
    lost = [row["panel"] for row in found["panels"] if "sheet_count" not in row]
    area = sum(g["sheet_count"] * g["sheet_format"]["width_mm"] * g["sheet_format"]["height_mm"] for g in found["by_format"])
    return {"sheets": sum(g["sheet_count"] for g in found["by_format"]) if not lost else None,
            "gross_area_mm2": area if not lost else None, "missing": lost, "complete": not lost,
            "by_format": [{"sheet": g["sheet_format"], "sheets": g["sheet_count"]} for g in found["by_format"]]}


def sheets_of(rules):
    """The sheets to fill and what is known of them: a confirmed reference, one to confirm, or an assumed format."""
    reference = rules.get("stock_reference")
    options = [row for row in rules.get("stock_options", []) if reference and row["reference"] == reference]
    if options:
        confirmed = all(row["availability"] == "confirmed" for row in options)
        state = {"status": "confirmed" if confirmed else "to_confirm", "reference": reference,
                 "source": options[0]["source"], "date": options[0]["date"]}
    else:
        formats = rules["sheet_formats"]
        options = formats["formats"]
        declared = formats["source"] == "workshop_profile"
        state = {"status": "to_confirm" if declared else "assumed", "reference": None,
                 "source": "Formats du profil atelier" if declared else "Formats usuels, hypothèse de l’application", "date": ""}
    sizes = sorted({(float(row["width_mm"]), float(row["height_mm"])) for row in options}, key=lambda s: s[0] * s[1])
    return [{"width_mm": w, "height_mm": h} for w, h in sizes], state


def placement_rule(profile):
    """Edges and spacing between contours, or the list of what the workshop has not given yet."""
    row = profile["rules"].get("placement") or {}
    declared = row.get("measurement")
    if declared is None:
        return None, ["Marges, espacement et rotations de l’atelier"], None
    origin = {"status": row["status"], "source": row.get("source", ""), "date": row.get("date", "")}
    around, unknown = 0.0, []
    if not declared["spacing_covers_cut"]:
        # The declared spacing is between cuts: each side also needs its kerf and its entry.
        for key, label in (("kerf", "Largeur du trait de coupe"), ("lead_in", "Dégagement d’amorçage")):
            measured = (profile["rules"].get(key) or {}).get("measurement")
            if measured is None:
                unknown.append(label)
            else:
                around += float(measured["value"])
    if unknown:
        return None, unknown, origin
    return {
        "gap_mm": float(declared["spacing_mm"]) + 2 * around,
        "edge_mm": (0.0 if declared["edges_deducted"] else float(declared["edge_mm"])) + around,
        "edges_deducted": declared["edges_deducted"],
        "spacing_mm": float(declared["spacing_mm"]),
        "around_cut_mm": around,
        "rotations": declared["rotations"],
        "face": declared["face"],
    }, [], origin


def _coupon_pieces(project, coupon_id, scope):
    record = next((r for r in project.get("coupons", []) if r["id"] == coupon_id), None)
    if record is None:
        raise InputError("Ce coupon n’est pas celui du projet.")
    differing = [label for key, label in (("grade", "nuance"), ("thickness_mm", "épaisseur"), ("process", "procédé"))
                 if record["scope"][key] != scope[key]]
    if differing:
        raise InputError(f"Coupon et panneaux ne vont pas sur la même tôle : {', '.join(differing)} différente(s).")
    return [{"id": f"K{i}", "label": f"Coupon · {p['title']}", "quantity": 1, "width_mm": p["width_mm"],
             "height_mm": p["height_mm"], "sha256": p["dxf_sha256"]} for i, p in enumerate(record["pieces"], 1)]


def identity(revision, scope, pieces):
    """What a price was given for. Changing the revision, the material or one quantity makes another lot."""
    return digest({"revision": revision, "scope": scope,
                   "pieces": [{k: p[k] for k in ("id", "sha256", "width_mm", "height_mm", "quantity")} for p in pieces]})


def lot(prepared, coupon_id=None):
    """The analysed panels, with their quantities, and the coupon when it is cut in the same sheet."""
    project = prepared.project
    if project["dirty"] or not project["active_revision"]:
        raise InputError("Analysez le panneau avant de compter les tôles : ses réglages ont changé.")
    revision, folder, report = projects.active(prepared.root, project)
    profile = workshop_profile.load(prepared.root)["profile"]
    scope = workshop_profile.project_scope(profile, project, prepared.brief)
    declared = dossier_inputs.describe(prepared.root, project)
    known = declared["quantity_state"] == "current"
    values = declared["inputs"]["quantities"]["values"] if known else [1] * len(report["panels"])
    settings = prepared.settings
    pieces = [
        {"id": f"P{panel['index']}", "label": f"Panneau {panel['index']}", "quantity": quantity,
         "width_mm": settings.panel_width_mm, "height_mm": settings.panel_height_mm,
         "sha256": file_digest(folder / f"panel-{panel['index']:02d}.wkt"),
         "mass_kg": panel["metrics"]["mass_kg"], "cut_length_mm": panel["metrics"]["cut_length_mm"],
         "piercings": panel["metrics"]["closed_cut_contours"]}
        for panel, quantity in zip(report["panels"], values, strict=True)
    ]
    if coupon_id is not None:
        pieces += _coupon_pieces(project, coupon_id, scope)
    return {"revision": revision["id"], "scope": scope, "pieces": pieces, "quantities_known": known,
            "sha256": identity(revision["id"], scope, pieces), "profile": workshop_profile.scoped(profile, scope)}


def describe(root, coupon_id=None):
    """The lot, the historical grid and, when the workshop gave its distances, the mixed placement. Read only."""
    from .supplier_quotes import standing

    prepared = prepare_project_analysis(root)
    return {**estimate(prepared, coupon_id), "quotes": standing(prepared)}


def estimate(prepared, coupon_id=None):
    found = lot(prepared, coupon_id)
    pieces, profile = found["pieces"], found["profile"]
    sheets, stock = sheets_of(prepared.rules)
    rule, unknown, origin = placement_rule(profile)
    if not found["quantities_known"]:
        unknown = ["Quantités du dossier : un exemplaire de chaque panneau est compté"] + unknown
    if stock["status"] != "confirmed":
        unknown = unknown + ["Format et disponibilité de la tôle"]
    panels = [p for p in pieces if "mass_kg" in p]
    handling = prepared.rules.get("handling") or {}
    count = sum(p["quantity"] for p in pieces)
    if count > MAX_COPIES:
        unknown = unknown + [f"Placement non calculé au-delà de {MAX_COPIES} pièces"]
    mixed = mixed_grid(pieces, sheets, rule) if rule and count <= MAX_COPIES else None
    return {
        "schema_version": 1, "kind": "SheetLot", "revision": found["revision"], "scope": found["scope"],
        "sha256": found["sha256"], "coupon_id": coupon_id, "quantities_known": found["quantities_known"],
        "pieces": pieces,
        "stock": {**stock, "sheets": sheets},
        "rule": {**rule, **origin} if rule else None,
        "nominal": historical(pieces, sheets), "mixed": mixed, "unknown": unknown,
        # The coupon is left out: these are the figures the quotation gives for the panels.
        "totals": {"mass_kg": sum(p["mass_kg"] * p["quantity"] for p in panels),
                   "cut_length_mm": sum(p["cut_length_mm"] * p["quantity"] for p in panels),
                   "piercings": sum(p["piercings"] * p["quantity"] for p in panels),
                   "heaviest_kg": max(p["mass_kg"] for p in panels),
                   "handling_limit_kg": float(handling.get("value") or DEFAULTS["handling_kg"]),
                   "handling_status": handling.get("status", "provisional")},
        "note": PLACEMENT_NOTE, "authorizes_export": False,
    }

