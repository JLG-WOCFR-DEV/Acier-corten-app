"""Prices a supplier returned, each tied to the exact lot it was given for.

An amount the quote does not state stays unknown: no price is rebuilt from the others. Two quotes are compared only on
what both of them price, in the same currency and with the same tax basis. A quote stops being current as soon as the
revision, the material or one quantity differs, and remains readable with the lot it priced.
"""

import re
from uuid import uuid4

from . import projects, sheet_lot
from .coupon_record import _day, _text
from .cutting_workflow import prepare_project_analysis
from .mechanical_case import number
from .model import InputError

FIELD = "supplier_quotes"
MAX_QUOTES = 32
LINES = {"fixed": "Frais fixes", "material": "Matière", "cutting": "Découpe", "finish": "Finition", "transport": "Transport"}
STATES = ("included", "excluded", "unknown")
CURRENCIES = ("EUR", "CHF", "GBP", "USD")
TAXES = ("excluded", "included", "unknown")
QUOTE_KEYS = {"supplier", "reference", "received_on", "currency", "tax", "lines", "total", "sheets", "note"}
RECORD_KEYS = QUOTE_KEYS | {"id", "recorded_utc", "lot_sha256", "revision_id", "scope", "coupon_id", "pieces", "estimate"}


def _amount(value, label):
    return None if value is None else number(value, label, 0, 10_000_000)


def read_quote(value):
    if not isinstance(value, dict) or set(value) != QUOTE_KEYS:
        raise InputError("Devis : champs manquants ou inconnus.")
    if value["currency"] not in CURRENCIES or value["tax"] not in TAXES:
        raise InputError("Devis : monnaie ou taxe inconnue.")
    if not isinstance(value["lines"], dict) or set(value["lines"]) != set(LINES):
        raise InputError("Devis : chaque poste doit être compris, exclu ou inconnu.")
    lines = {}
    for key, label in LINES.items():
        row = value["lines"][key]
        if not isinstance(row, dict) or set(row) != {"state", "amount"} or row["state"] not in STATES:
            raise InputError(f"{label} : compris, exclu ou inconnu attendu.")
        amount = _amount(row["amount"], label)
        if amount is not None and row["state"] != "included":
            raise InputError(f"{label} : un montant suppose que le poste est compris.")
        lines[key] = {"state": row["state"], "amount": amount}
    total = _amount(value["total"], "Total")
    known = [row["amount"] for row in lines.values() if row["amount"] is not None]
    if total is None and not known:
        raise InputError("Devis : indiquez au moins le total ou le montant d’un poste.")
    if total is not None and sum(known) > total + 0.01:
        raise InputError("Devis : les postes dépassent le total. Relisez les montants.")
    sheets = value["sheets"]
    if sheets is not None and (type(sheets) is not int or not 1 <= sheets <= 100_000):
        raise InputError("Devis : nombre de tôles entier attendu, ou vide.")
    return {
        "supplier": _text(value["supplier"], "Fournisseur", 120),
        "reference": _text(value["reference"], "Référence du devis", 120),
        "received_on": _day(value["received_on"], "Date du devis"),
        "currency": value["currency"], "tax": value["tax"], "lines": lines, "total": total, "sheets": sheets,
        "note": _text(value["note"], "Remarque", 1000, required=False),
    }


def record(root, coupon_id, expected_lot, quote):
    """Keep one quote with the lot it prices and the estimate held that day."""
    with projects.project_writer(root) as root:
        prepared = prepare_project_analysis(root)
        found = sheet_lot.estimate(prepared, coupon_id)
        if found["sha256"] != expected_lot:
            raise InputError("Le lot a changé. Actualisez-le avant d’enregistrer ce devis.", code="review_context_conflict")
        if not found["quantities_known"]:
            raise InputError("Enregistrez d’abord les quantités du dossier : un prix vaut pour des quantités.")
        root, project = projects.load(root)
        records = project.setdefault(FIELD, [])
        if len(records) >= MAX_QUOTES:
            raise InputError(f"Ce projet garde déjà {MAX_QUOTES} devis.")
        records.append({
            "id": "quote-" + uuid4().hex, "recorded_utc": projects.stamp(), "lot_sha256": found["sha256"],
            "revision_id": found["revision"], "scope": found["scope"], "coupon_id": coupon_id,
            "pieces": [{k: p[k] for k in ("id", "label", "quantity", "width_mm", "height_mm")} for p in found["pieces"]],
            "estimate": {"nominal_sheets": found["nominal"]["sheets"],
                         "mixed_sheets": found["mixed"]["sheets"] if found["mixed"] and found["mixed"]["complete"] else None},
            **read_quote(quote),
        })
        projects.save(root, project)
    return {"quote_id": records[-1]["id"], "project_snapshot": projects.snapshot(root)}


def _changes(quote, now):
    """What differs between the lot priced and the lot of today, in the order a person would look."""
    out = []
    if quote["revision_id"] != now["revision"]:
        out.append("révision")
    if quote["scope"] != now["scope"]:
        out.append("matière ou procédé")
    if [(p["id"], p["quantity"]) for p in quote["pieces"]] != [(p["id"], p["quantity"]) for p in now["pieces"]]:
        out.append("quantités")
    return out or ["pièces"]


def standing(prepared):
    """Which quotes still price the lot of today, and what they can be compared on."""
    rows, current = [], []
    for quote in prepared.project.get(FIELD, []):
        try:
            now = sheet_lot.lot(prepared, quote["coupon_id"])
            changed = [] if now["sha256"] == quote["lot_sha256"] else _changes(quote, now)
        except InputError:
            changed = ["coupon"]
        rows.append({"id": quote["id"], "current": not changed, "changed": changed})
        if not changed:
            current.append(quote)
    return {"entries": rows, "comparison": compare(current)}


def compare(quotes):
    """Totals side by side only at the same perimeter; otherwise only the lines that every quote prices."""
    if len(quotes) < 2:
        return None
    # The coupon changes what is priced as much as a quantity does.
    if len({(q["currency"], q["tax"], q["lot_sha256"]) for q in quotes}) > 1 or quotes[0]["tax"] == "unknown":
        return {"basis": None, "lines": [], "amounts": [],
                "reason": "Lots, monnaies ou taxes différentes ou inconnues : aucun montant comparable."}
    states = [{key: row["state"] for key, row in q["lines"].items()} for q in quotes]
    known = all("unknown" not in s.values() for s in states)
    if known and all(s == states[0] for s in states) and all(q["total"] is not None for q in quotes):
        return {"basis": "total", "lines": [key for key in LINES if states[0][key] == "included"], "reason": "",
                "amounts": [{"id": q["id"], "amount": q["total"]} for q in quotes]}
    common = [key for key in LINES if all(q["lines"][key]["amount"] is not None for q in quotes)]
    if not common:
        return {"basis": None, "lines": [], "amounts": [], "reason": "Aucun poste chiffré dans tous les devis."}
    return {"basis": "lines", "lines": common, "reason": "Périmètres différents ou inconnus : seuls les postes communs sont comparés.",
            "amounts": [{"id": q["id"], "amount": round(sum(q["lines"][key]["amount"] for key in common), 2)} for q in quotes]}


def validate(project):
    error = InputError("Devis enregistré illisible.", code="schema")
    records = project.get(FIELD, [])
    if not isinstance(records, list) or len(records) > MAX_QUOTES:
        raise error
    seen = set()
    for row in records:
        if (not isinstance(row, dict) or set(row) != RECORD_KEYS or not isinstance(row["id"], str)
                or not re.fullmatch("quote-[a-f0-9]{32}", row["id"]) or row["id"] in seen
                or not isinstance(row["lot_sha256"], str) or not re.fullmatch("[a-f0-9]{64}", row["lot_sha256"])
                or not isinstance(row["pieces"], list) or not row["pieces"]
                or any(not isinstance(p, dict) or not {"id", "quantity"} <= set(p) for p in row["pieces"])):
            raise error
        seen.add(row["id"])
        read_quote({key: row[key] for key in QUOTE_KEYS})
