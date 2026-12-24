"""Steel grades named in several places of one project, and whether they contradict each other.

Read each time a project opens: this module loads no geometry library.
"""

import re

from .workshop_profile import upgrade


def selected_stock(report, profile):
    """The sheet chosen for the panels when they all share one grade, source and date, and all their rows."""
    if profile["schema_version"] < 5:
        return None, []
    rows = [
        option
        for panel in report["panels"]
        for option in panel["rules"].get("stock_options", [])
        if option["reference"] == panel["rules"].get("stock_reference")
    ]
    same = len({(row["grade"], row["source"], row["date"]) for row in rows}) == 1
    return (rows[0], rows) if same else (None, [])


def requested(report, profile):
    """The steel asked for: the sheet chosen in the stock, or what the workshop profile says."""
    profile = upgrade(profile)
    stock, _ = selected_stock(report, profile)
    return (stock["grade"] if stock else profile["rules"]["material"]["value"]) or ""


def _designations(value):
    """Standard designations named in a free text. S355JOWP, with the letter O, is how Oxymax writes S355J0WP."""
    found = re.findall(r"\bS\d{3}\s?(?:J[0O2R]|K2)[A-Z]{0,2}\b", str(value or "").upper())
    return {re.sub(r"\s", "", name).replace("JO", "J0") for name in found}


def grade_notice(report, inputs, brief=None):
    """What to settle when the steel asked for is not the one assumed elsewhere in the project, or None.

    The request follows the workshop profile. The stiffness calculation, the drawing brief and the bending
    sheets each carry their own grade, typed or proposed by default: nothing keeps them equal.
    """
    named = requested(report, inputs["workshop"]["profile"])
    if not named.strip():
        return None
    asked = _designations(named)
    places = [
        ("le calcul de tenue", inputs["mechanical"]["material"].get("name")),
        ("le brief du dessin", ((brief or {}).get("spec") or {}).get("material")),
        *(
            (f"la fiche de pliage P{row['panel']:02d}", row["study"].get("grade"))
            for row in inputs["dossier"]["inputs"]["bending"]
        ),
    ]
    differing = {}
    for place, value in places:
        names = _designations(value)
        if names and names.isdisjoint(asked):
            differing.setdefault(" et ".join(sorted(names)), []).append(place)
    if not differing:
        return None
    elsewhere = ", ".join(f"{names} dans {' et '.join(where)}" for names, where in differing.items())
    if not asked:
        return f"Nuance exacte à préciser : aucune dans le devis, {elsewhere}."
    return f"Nuances différentes : {' et '.join(sorted(asked))} dans le devis, {elsewhere}. Confirmez celle à découper."
