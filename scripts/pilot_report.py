#!/usr/bin/env python3
"""H2 and H4: read the records people brought back, and say no more than they allow.

python scripts/pilot_report.py parcours RECORDS.csv...
python scripts/pilot_report.py pieces MEASURES.csv CRITERIA.json
"""

from __future__ import annotations

import argparse
import csv
from datetime import date
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
PIECES = ROOT / "benchmarks/claustras-oxymax/pieces.json"
FAMILIES = ("feuillage", "bambou", "vagues", "treillis", "ramures")
METHODS = ("actuel", "nouveau")
RESULTS = ("dossier_relu", "abandon")
REPEATS = 3
TARGET_PERCENT = -25.0
STAGES = ("dxf_s", "dossier_s")
WORK = ("generation_s", "saisie_s", "correction_s", "controle_s", "attente_s")
COUNTS = ("appels", "retouches", "erreurs", "blocages_contournes")


class RecordError(ValueError):
    """The file cannot be read without guessing."""


def _number(row, name, line, *, needed=False):
    text = (row.get(name) or "").strip().replace(",", ".")
    if not text:
        if needed:
            raise RecordError(f"Ligne {line} : « {name} » est vide.")
        return None
    try:
        value = float(text)
    except ValueError as error:
        raise RecordError(f"Ligne {line} : « {name} » n’est pas un nombre.") from error
    if not 0 <= value < 1e9:
        raise RecordError(f"Ligne {line} : « {name} » hors limites.")
    return value


def _rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(enumerate(csv.DictReader(stream), start=2))


def read_journeys(paths):
    found, seen = [], set()
    for path in paths:
        for line, row in _rows(path):
            if row.get("famille") not in FAMILIES or row.get("methode") not in METHODS:
                raise RecordError(f"Ligne {line} : famille ou version inconnue.")
            if row.get("resultat") not in RESULTS:
                raise RecordError(f"Ligne {line} : résultat inconnu.")
            done = row["resultat"] == "dossier_relu"
            if not done and not (row.get("motif") or "").strip():
                raise RecordError(f"Ligne {line} : un abandon sans raison ne se compte pas.")
            identity = (row.get("date"), row.get("operateur"), row["famille"], row["methode"])
            if identity in seen:
                raise RecordError(f"Ligne {line} : parcours déjà lu, compté deux fois sinon.")
            seen.add(identity)
            value = {k: row.get(k) for k in ("famille", "methode", "version", "operateur", "experience", "motif")}
            value["reussi"] = done
            value["total_s"] = _number(row, "total_s", line, needed=True)
            value["dxf_s"] = _number(row, "dxf_s", line, needed=done)
            value["dossier_s"] = _number(row, "dossier_s", line, needed=done)
            for name in (*WORK, *COUNTS):
                value[name] = _number(row, name, line) or 0.0
            value["cout"] = _number(row, "cout", line)
            value["devise"] = (row.get("devise") or "").strip().upper() or None
            if value["cout"] is not None and not value["devise"]:
                raise RecordError(f"Ligne {line} : coût sans monnaie.")
            found.append(value)
    return found


def _middle(values):
    values = [v for v in values if v is not None]
    return round(median(values), 1) if values else None


def _costs(rows, finished):
    """Spent on every attempt, abandoned ones included, for one finished file. One unknown cost leaves it unknown."""
    known = {row["devise"] for row in rows if row["cout"] is not None}
    if not finished or any(row["cout"] is None for row in rows) or len(known) != 1:
        return None
    return {"par_dossier": round(sum(row["cout"] for row in rows) / finished, 4), "devise": known.pop()}


def summary(rows):
    done = [row for row in rows if row["reussi"]]
    return {
        "parcours": len(rows),
        "reussis": len(done),
        "abandons": len(rows) - len(done),
        "reussite_pct": round(100 * len(done) / len(rows), 1) if rows else None,
        # Two different finish lines, never merged.
        "mediane_jusqu_au_dxf_s": _middle([row["dxf_s"] for row in done]),
        "mediane_jusqu_au_dossier_s": _middle([row["dossier_s"] for row in done]),
        "mediane_des_abandons_s": _middle([row["total_s"] for row in rows if not row["reussi"]]),
        "medianes_par_activite_s": {name[:-2]: _middle([row[name] for row in done]) for name in WORK},
        "comptes": {name: int(sum(row[name] for row in rows)) for name in COUNTS},
        "cout": _costs(rows, len(done)),
        "motifs_d_abandon": [row["motif"] for row in rows if not row["reussi"]],
    }


def journeys(rows):
    """The objective is only judged once every family has its repeats, on both sides, by the same people."""
    if not rows:
        return {
            "schema_version": 1,
            "kind": "JourneyReport",
            "conclusion": "non mesuré",
            "raisons": ["Aucun parcours."],
        }
    sides = {method: [row for row in rows if row["methode"] == method] for method in METHODS}
    table = {method: summary(side) for method, side in sides.items()}
    reasons = []
    for family in FAMILIES:
        for method in METHODS:
            count = sum(row["famille"] == family for row in sides[method])
            if count < REPEATS:
                reasons.append(f"{family}, version {method} : {count} parcours sur {REPEATS}.")
    people = {method: {(row["operateur"], row["experience"]) for row in sides[method]} for method in METHODS}
    if people["actuel"] != people["nouveau"]:
        reasons.append("Les deux versions n’ont pas été essayées par les mêmes personnes, au même niveau.")
    report = {
        "schema_version": 1,
        "kind": "JourneyReport",
        "versions": {method: sorted({row["version"] or "inconnue" for row in sides[method]}) for method in METHODS},
        "ensemble": table,
        "familles": {
            family: {method: summary([r for r in sides[method] if r["famille"] == family]) for method in METHODS}
            for family in FAMILIES
        },
    }
    old, new = (table[method]["mediane_jusqu_au_dossier_s"] for method in METHODS)
    change = round(100 * (new - old) / old, 1) if old and new is not None else None
    report["ecart_delai_dossier_pct"] = change
    if reasons:
        return {**report, "conclusion": "effectif insuffisant", "raisons": reasons}
    if change is None:
        reasons.append("Pas de dossier terminé des deux côtés.")
    elif change > TARGET_PERCENT:
        reasons.append(f"Délai médian : {change:+.1f} % pour un objectif de {TARGET_PERCENT:.0f} %.")
    if table["nouveau"]["reussite_pct"] < table["actuel"]["reussite_pct"]:
        reasons.append("Taux de réussite plus faible qu’avant.")
    if bypassed := table["nouveau"]["comptes"]["blocages_contournes"]:
        reasons.append(f"{bypassed} blocage(s) contourné(s).")
    if table["nouveau"]["cout"] is None:
        reasons.append("Coût par dossier inconnu.")
    return {**report, "conclusion": "objectif non atteint" if reasons else "objectif atteint", "raisons": reasons}


def _day(value):
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def pieces(path, criteria):
    """Tie each measure to its cutting file, its batch and its piece. Nothing here changes a workshop rule."""
    known = {row["dxf_sha256"]: row["dxf"] for row in json.loads(PIECES.read_text(encoding="utf-8"))}
    limits = {name: criteria.get(name) for name in ("repetabilite_max_mm", "incertitude_max_mm", "ecart_min_mm")}
    share = criteria.get("ecart_max_pct")
    agreed = _day(criteria.get("accord_atelier", {}).get("date"))
    contact = (criteria.get("accord_atelier", {}).get("interlocuteur") or "").strip()
    blocked = []
    if not agreed or not contact:
        blocked.append("Accord de l’atelier absent : les critères restent une proposition.")
    if share is None or any(not isinstance(value, (int, float)) for value in limits.values()):
        blocked.append("Critères incomplets.")
    rows = []
    for line, row in _rows(path):
        for name in ("lot", "piece", "point", "montage", "remise_en_position"):
            if not (row.get(name) or "").strip():
                raise RecordError(f"Ligne {line} : « {name} » est vide.")
        measured, planned = _number(row, "mesure_mm", line), _number(row, "calcul_mm", line)
        spread, day = _number(row, "incertitude_mm", line), _day(row.get("date"))
        refusal = (row.get("refus") or "").strip()
        reasons = []
        if row.get("dxf_sha256") not in known:
            reasons.append("fichier de coupe inconnu")
        if refusal:
            reasons.append(f"refus : {refusal}")
        if day is None:
            reasons.append("mesure sans date")
        elif agreed and day < agreed:
            reasons.append("mesure antérieure aux critères convenus")
        for value, label in ((measured, "mesure"), (planned, "calcul"), (spread, "incertitude")):
            if value is None:
                reasons.append(f"{label} non renseigné{'e' if label != 'calcul' else ''}")
        gap = round(measured - planned, 4) if measured is not None and planned is not None else None
        state = "non évaluable" if reasons or blocked else None
        if state is None:
            allowed = max(limits["ecart_min_mm"], share / 100 * measured)
            if spread > limits["incertitude_max_mm"]:
                state = "non évaluable"
                reasons.append("incertitude au-dessus du critère")
            else:
                state = "dans le critère" if abs(gap) <= allowed else "écart non expliqué"
        rows.append(
            {
                "fichier": known.get(row.get("dxf_sha256")),
                **{name: row[name].strip() for name in ("lot", "piece", "point", "montage", "remise_en_position")},
                "mesure_mm": measured,
                "calcul_mm": planned,
                "ecart_mm": gap,
                "etat": state,
                "raisons": reasons,
            }
        )
    groups = {}
    for row in rows:
        if row["mesure_mm"] is not None and not any(reason.startswith("refus") for reason in row["raisons"]):
            groups.setdefault((row["lot"], row["piece"], row["point"], row["montage"]), []).append(row["mesure_mm"])
    repeats = [
        {"lot": lot, "piece": piece, "point": point, "montage": rig, "mesures": len(values)}
        | {"etendue_mm": round(max(values) - min(values), 4) if len(values) > 1 else None}
        for (lot, piece, point, rig), values in groups.items()
    ]
    limit = limits["repetabilite_max_mm"]
    for group in repeats:
        group["dans_le_critere"] = None if blocked or group["etendue_mm"] is None else group["etendue_mm"] <= limit
    states = [row["etat"] for row in rows]
    return {
        "schema_version": 1,
        "kind": "PieceReport",
        "conclusion": "non mesuré" if not rows else "en attente" if blocked else "mesuré",
        "raisons": blocked if rows else ["Aucune mesure.", *blocked],
        "comptes": {state: states.count(state) for state in ("dans le critère", "écart non expliqué", "non évaluable")},
        "repetabilite": repeats,
        "mesures": rows,
        "portee": "Vaut pour ce lot, ces pièces et ce montage. Aucune règle d’atelier n’est modifiée ni confirmée.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("parcours").add_argument("records", type=Path, nargs="+")
    parts = commands.add_parser("pieces")
    parts.add_argument("measures", type=Path)
    parts.add_argument("criteria", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "parcours":
            value = journeys(read_journeys(args.records))
        else:
            value = pieces(args.measures, json.loads(args.criteria.read_text(encoding="utf-8")))
    except RecordError as error:
        raise SystemExit(str(error)) from error
    print(json.dumps(value, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
