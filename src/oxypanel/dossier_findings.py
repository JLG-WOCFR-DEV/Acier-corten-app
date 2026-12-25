"""What the cutting analysis found on a panel, in the words of the dossier a workshop receives.

A verdict that only quotes the required widths reads as if they were met. The quotation request and the
first page of the dossier state how many findings remain and the narrowest value measured for each limit.
"""

from collections import Counter

from .finding_names import CONTEXT_TITLES, title
from .workshop_profile import upgrade

# Wording of the documents a workshop receives. A published archive is checked by rebuilding it byte for
# byte, so each change of wording is an edition and the former ones stay readable:
# 1, before 24 December 2026: no findings; 2, 24 December: findings on the first page and in the request;
# 3: plain words, format, thickness and grade on the first page, steel grades compared;
# 4, 25 December: every kind of finding has a French name.
EDITION = 4

# Evidence that holds a width measured on the drawing, with the limit it is held against.
MEASURES = (
    ("Écart entre découpes", ("CLOSE_CUTS",), "measured_gap_mm"),
    ("Métal", ("THIN_METAL",), "measured_width_mm"),
    ("Ouverture", ("SMALL_CUTOUT",), "inscribed_width_mm"),
)
UNCONFIRMED = {
    "bridges": "ponts minimaux",
    "holes": "ouvertures minimales",
    "borders": "bords minimaux",
    "material": "nuance",
    "thicknesses": "épaisseurs disponibles",
    "tolerance": "tolérance de coupe",
    "finish": "finition",
    "sheet_formats": "formats de tôle",
    "dxf": "convention DXF",
}


def _mm(value):
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def summary(panel, edition=EDITION):
    """Counts by kind, most frequent first, and the narrowest measure of each limit that is not met."""
    findings = panel.get("findings", [])
    counts = Counter(f["code"] for f in findings if not f["code"].endswith("_MORE"))
    narrowest = []
    for label, codes, key in MEASURES:
        rows = [f["evidence"] for f in findings if f["code"] in codes and key in f.get("evidence", {})]
        if rows:
            row = min(rows, key=lambda e: e[key])
            narrowest.append({"label": label, "measured_mm": row[key], "required_mm": row["threshold_mm"]})
    return {
        "total": sum(counts.values()),
        # The analysis lists a bounded number of close cuts and sums up the others.
        "at_least": any(f["code"].endswith("_MORE") for f in findings),
        "kinds": [
            {"code": code, "label": code if edition < 4 and code in CONTEXT_TITLES else title(code), "count": n}
            for code, n in sorted(counts.items(), key=lambda r: (-r[1], r[0]))
        ],
        "narrowest": narrowest,
    }


def sentences(value, edition=EDITION):
    if not value["total"]:
        return ["Aucun constat de découpe ou de tenue relevé par l'analyse."]
    count = value["total"]
    plural = "s" if count > 1 else ""
    start = f"{'Au moins ' if value['at_least'] else ''}{count} constat{plural}"
    if edition < 3:
        kinds = ", ".join(f"{row['label']} {row['count']}" for row in value["kinds"])
        lines = [f"{start} non levé{plural} par le dessin : {kinds}."]
    else:
        kinds = ", ".join(f"{row['label']} ({row['count']})" for row in value["kinds"])
        lines = [f"{start} sur ce dessin : {kinds}."]
    lines += [
        f"{row['label']} : {_mm(row['measured_mm'])} mm au plus étroit, pour {_mm(row['required_mm'])} mm demandés."
        for row in value["narrowest"]
    ]
    return lines


def to_confirm(profile):
    """Workshop rules without a value, then those with a value nobody confirmed."""
    rules = upgrade(profile)["rules"]
    rows = {key: rules[key] for key in UNCONFIRMED if key in rules}
    missing = [UNCONFIRMED[key] for key, row in rows.items() if row["value"] in (None, "")]
    provisional = [
        UNCONFIRMED[key] for key, row in rows.items() if row["value"] not in (None, "") and row["status"] != "confirmed"
    ]
    return missing, provisional
