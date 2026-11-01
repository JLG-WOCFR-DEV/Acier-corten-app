"""Indicative price estimate from measured quantities and rates declared by the workshop.

Never an offer: no default rate, no CAM strategy, no real nesting. Without a declared
rate, a line stays « à préciser » and the estimate lists what the workshop must give.
"""

from copy import deepcopy

NOTICE = "Indicatif, hors FAO, hors imbrication réelle, à confirmer par l’atelier. Ce n’est pas une offre."
PIERCING_NOTE = "Amorçages minimum : un par contour fermé. La stratégie FAO réelle peut en ajouter."
MATERIAL_NOTE = (
    "Matière : bas de fourchette sur les rectangles nominaux des panneaux, "
    "haut sur les tôles de la répartition provisoire en grille."
)
COMPARISON_NOTE = (
    "Comparaison de prix à géométrie identique : la découpe et la tenue ne sont pas recontrôlées à cette épaisseur."
)
SETUP_NOTE = "Forfait de préparation compté une fois pour la demande."
LABELS = {
    "material": "Matière",
    "cut": "Coupe",
    "piercing": "Amorçages (minimum)",
    "setup": "Forfait de préparation",
}
UNITS = {"kg": "€/kg", "m2": "€/m²"}


def _round(value):
    return None if value is None else round(value, 2)


def measures(panels, allocation, thickness_mm, density_kg_m3):
    """Measured quantities of the whole request; allocated sheets are None without a grid allocation."""
    nominal = sum(p["width_mm"] * p["height_mm"] * p["quantity"] for p in panels) * 1e-6
    rows = allocation["by_format"] if allocation else []
    complete = bool(allocation) and all(isinstance(r["sheet_format"], dict) for r in allocation["panels"])
    sheets = (
        sum(r["sheet_count"] * r["sheet_format"]["width_mm"] * r["sheet_format"]["height_mm"] for r in rows) * 1e-6
        if complete
        else None
    )
    return {
        "quantity": sum(p["quantity"] for p in panels),
        "cut_length_m": sum(p["total_cut_length_mm"] for p in panels) / 1000,
        "closed_contours": sum(p["total_closed_contours"] for p in panels),
        "minimum_piercings": sum(p["total_closed_contours"] for p in panels),
        "net_mass_kg": sum(p["total_mass_kg"] for p in panels),
        "nominal_area_m2": nominal,
        "sheet_area_m2": sheets,
        "sheet_count": sum(r["sheet_count"] for r in rows) if complete else None,
        "thickness_mm": thickness_mm,
        "density_kg_m3": density_kg_m3,
    }


def _rate(measurement, thickness_mm):
    rates = (measurement or {}).get("rates", [])
    return next((r for r in rates if abs(r["thickness_mm"] - thickness_mm) < 1e-6), None)


def _lines(measured, measurement, thickness_mm):
    """Priced lines at one thickness; mass scales with the thickness, cut and contours do not."""
    rate = _rate(measurement, thickness_mm) or {}
    thick = f"{thickness_mm:g}".replace(".", ",")
    lines, missing = [], []

    def line(key, quantity, unit, price, price_unit, high_quantity=..., note=None, lack=None):
        if price is None:
            missing.append(lack)
        row = {
            "key": key,
            "label": LABELS[key],
            "quantity": quantity,
            "high_quantity": quantity if high_quantity is ... else high_quantity,
            "unit": unit,
            "rate": price,
            "rate_unit": price_unit,
            "low": _round(None if price is None else quantity * price),
            "high": None,
            "status": "missing" if price is None else "priced",
        }
        if price is not None and row["high_quantity"] is not None:
            row["high"] = _round(row["high_quantity"] * price)
        if note:
            row["note"] = note
        lines.append(row)

    basis = rate.get("material_basis")
    sheet = measured["sheet_area_m2"]
    kg = thickness_mm / 1000 * measured["density_kg_m3"]
    low, high = measured["nominal_area_m2"], sheet
    if basis == "kg":
        low, high = low * kg, None if sheet is None else sheet * kg
    line(
        "material",
        low,
        "kg" if basis == "kg" else "m²",
        rate.get("material_price"),
        UNITS.get(basis, "€/kg ou €/m²"),
        high_quantity=high,
        note=MATERIAL_NOTE,
        lack=f"Prix matière (€/kg ou €/m²) à {thick} mm",
    )
    if sheet is None and rate.get("material_price") is not None:
        lines[-1]["status"] = "partial"
        missing.append("Format de tôle compatible déclaré (haut de fourchette matière)")
    line(
        "cut", measured["cut_length_m"], "m", rate.get("cut_per_m"), "€/m", lack=f"Prix au mètre de coupe à {thick} mm"
    )
    line(
        "piercing",
        measured["minimum_piercings"],
        "amorçage(s)",
        rate.get("piercing"),
        "€/amorçage",
        note=PIERCING_NOTE,
        lack=f"Prix par amorçage à {thick} mm",
    )
    line(
        "setup",
        1,
        "forfait",
        (measurement or {}).get("setup_fee"),
        "€",
        note=SETUP_NOTE,
        lack="Forfait de préparation",
    )
    return lines, missing


def _total(lines, quantity):
    if any(row["status"] != "priced" for row in lines):
        return None
    low, high = (_round(sum(row[k] for row in lines)) for k in ("low", "high"))
    return {
        "low": low,
        "high": high,
        "per_panel_low": _round(low / quantity),
        "per_panel_high": _round(high / quantity),
    }


def _status(lines, total):
    if total is not None:
        return "estimated"
    return "partial" if any(row["status"] != "missing" for row in lines) else "unpriced"


def build(panels, allocation, rule, thickness_mm, density_kg_m3):
    """Estimate for the project thickness, plus a price comparison for each other declared thickness.

    ``rule`` is the schema 5 ``pricing`` rule of the workshop profile."""
    measurement = deepcopy(rule["measurement"])
    measured = measures(panels, allocation, thickness_mm, density_kg_m3)
    lines, missing = _lines(measured, measurement, thickness_mm)
    if measurement is None:
        missing.insert(0, "Devise et base HT ou TTC des tarifs")
    total = _total(lines, measured["quantity"])
    comparisons = []
    for rate in (measurement or {}).get("rates", []):
        if abs(rate["thickness_mm"] - thickness_mm) < 1e-6:
            continue
        other, lack = _lines(measured, measurement, rate["thickness_mm"])
        subtotal = _total(other, measured["quantity"])
        comparisons.append(
            {
                "thickness_mm": rate["thickness_mm"],
                "status": _status(other, subtotal),
                "total": subtotal,
                "lines": other,
                "missing": lack,
            }
        )
    return {
        "schema_version": 1,
        "kind": "IndicativePriceEstimate",
        "is_offer": False,
        "notice": NOTICE,
        "status": _status(lines, total),
        "currency": (measurement or {}).get("currency"),
        "taxes": (measurement or {}).get("taxes"),
        "rates_status": rule["status"],
        "rates_source": rule["source"],
        "rates_date": rule["date"],
        "measures": measured,
        "lines": lines,
        "total": total,
        "missing": missing,
        "assumptions": [NOTICE, PIERCING_NOTE, MATERIAL_NOTE, SETUP_NOTE],
        "comparisons": comparisons,
        "comparison_note": COMPARISON_NOTE,
    }


def describe(root, project, report, inputs):
    """Estimate shown in the Dossier view, from the analysis, saved quantities and profile."""
    from . import quotation, workshop_profile
    from .model import InputError

    quantities = inputs["inputs"]["quantities"]
    if inputs["quantity_state"] != "current" or len(quantities["values"]) != len(report["panels"]):
        return {"status": "no_quantities", "notice": NOTICE, "missing": ["Quantités du dossier à enregistrer"]}
    settings = report["settings"]
    pieces = [
        {
            "panel": panel["index"],
            "width_mm": settings["panel_width_mm"],
            "height_mm": settings["panel_height_mm"],
            "thickness_mm": settings["thickness_mm"],
            "quantity": quantity,
        }
        for panel, quantity in zip(report["panels"], quantities["values"])
    ]
    try:
        return quotation.estimate(report, workshop_profile.load(root)["profile"], pieces)
    except InputError as exc:
        return {"status": "unavailable", "notice": NOTICE, "missing": [], "reason": str(exc)}
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        # An older analysis without these metrics: the Dossier view still opens.
        reason = "Analyse sans les grandeurs de coupe : recontrôler le projet."
        return {"status": "unavailable", "notice": NOTICE, "missing": [], "reason": reason}
