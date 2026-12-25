"""Repair one cutting finding without a mechanical calculation.

The candidates are the reinforcement search's own repairs (bridges across necks,
local fillets and thickening, contour offsets, fills of small openings), aimed at the
single finding the user picked. Each one is judged by the cutting analysis alone: it
must remove no metal, leave every other finding where it was and lift the target, or
at least reduce how far it exceeds its threshold. The best one becomes an ordinary
``reinforcement_set`` proposal; nothing is applied here and no deflection is claimed.
"""

import time
from collections import Counter

import shapely
from shapely import wkt
from shapely.geometry import Point

from . import reinforcement_search as rs
from .geometry import metal_signature
from .mechanical_case import strict
from .model import InputError, Settings

NOTICE = (
    "Correction jugée par l’analyse de découpe seule, sans calcul mécanique : "
    "la flèche du panneau n’est pas vérifiée. Règles Oxymax non confirmées."
)
# Islands have their own action (a bridge to the nearest metal).
UNSUPPORTED = {"DISCONNECTED_METAL"}
# Refusals carry this code so the app shows their reason, not a generic interruption (recette 2.4).
CODE = "finding_repair"
# Same titles as desktop/src/journeyMessages.ts, for the refusal message shown as is.
TITLES = {
    "CLOSE_CUTS": "découpes trop proches",
    "CLOSE_CUTS_MORE": "autres découpes proches",
    "SMALL_CUTOUT": "ouverture étroite",
    "CUTOUT_NECK": "col d’ouverture étroit",
    "CUTOUT_TIP": "pointe d’ouverture fine",
    "THIN_METAL": "métal fin",
    "EROSION_DISCONNECTION": "pont à vérifier",
    "EROSION_COLLAPSE": "métal trop fin",
    "CUT_DENSITY": "découpes très denses",
    "LONG_BRIDGE": "pont long à élargir",
    "OPEN_AREA": "panneau très ajouré",
    "CANTILEVER": "porte-à-faux fragile",
    "DISCONNECTED_METAL": "métal détaché",
}
# Named in the dossier, but lifted by a new trace of the image rather than by a repair.
OTHER_TITLES = {"STEPPED_CONTOUR": "contour en marches d’escalier"}


def title(code):
    return TITLES.get(code) or OTHER_TITLES.get(code, code)


def pick_finding(analysis, code, position_mm=None):
    """The analysed finding the user pointed at: same code, nearest reported position."""
    same = [f for f in rs._findings(analysis) if f["code"] == code]
    if not same or position_mm is None:
        return same[0] if same else None
    point = Point(position_mm)

    def distance(item):
        position = item.get("position_mm")
        return Point(position).distance(point) if position is not None else float("inf")

    return min(same, key=distance)


def repair(geometry, settings, analyze, code, *, position_mm=None, preserved=None, limit=24):
    """Rank the repairs of one finding by the cutting analysis. Raises InputError with the
    reason of every refusal when none fits."""
    started = time.perf_counter()
    if code in UNSUPPORTED:
        raise InputError("Un îlot se relie avec « Relier l’îlot » : un pont vers le métal le plus proche.", code=CODE)
    if code not in TITLES:
        # Stock, profile or brief findings: no change of the drawing lifts them.
        raise InputError("Ce constat ne se corrige pas en modifiant le dessin.", code=CODE)
    analysis = analyze(geometry)
    target = pick_finding(analysis, code, position_mm)
    if target is None:
        raise InputError("Ce constat n’apparaît plus dans l’analyse du panneau : réanalysez le projet.", code=CODE)
    before = Counter(rs.finding_codes(analysis))
    score = rs.badness(analysis)
    candidates = rs.repair_candidates(geometry, {**analysis, "findings": [target]}, settings, limit=limit)
    records, best = [], None
    before_counts = rs._void_counts(geometry, settings)
    analyzed_by_sig = {}
    for n, step in enumerate(candidates, 1):
        entry = {"description": rs.describe(step), "step": step, "reason": None, "findings_after": None}
        records.append(entry)
        try:
            changed = rs.apply_steps(geometry, rs.validate_steps([step], settings), settings, preserved)
        except (InputError, ValueError, shapely.errors.GEOSException) as exc:
            entry["reason"] = f"Géométrie impossible : {exc}"
            continue
        added = changed.difference(geometry).area
        entry["added_area_mm2"] = round(added, 3)
        reason = rs.check_change(
            geometry,
            changed,
            settings,
            preserved,
            allowed_fills=int(step["kind"] == "fill"),
            _before_counts=before_counts,
        )
        if reason:
            entry["reason"] = reason
            continue
        sig = metal_signature(changed)
        after = analyzed_by_sig.get(sig)
        if after is None:
            after = analyze(changed)
            analyzed_by_sig[sig] = after
        entry["findings_after"] = rs.finding_codes(after)
        counts = Counter(entry["findings_after"])
        new = sorted(c for c in counts if counts[c] > before[c])
        if new:
            entry["reason"] = "Nouveaux constats de découpe : " + ", ".join(title(c) for c in new)
            continue
        lifted = counts[code] < before[code]
        if not lifted and rs.badness(after) >= score:
            entry["reason"] = "Ne réduit pas ce constat."
            continue
        entry["lifted"] = lifted
        key = (not lifted, rs.badness(after), added, n)
        if best is None or key < best[0]:
            best = (key, step, entry)
    report = {
        "schema_version": 1,
        "code": code,
        "position_mm": target.get("position_mm"),
        "findings_before": rs.finding_codes(analysis),
        "candidates": records,
        "elapsed_seconds": round(time.perf_counter() - started, 1),
        "notice": NOTICE,
    }
    if best is None:
        reasons = Counter(entry["reason"].rstrip(".") for entry in records)
        detail = "; ".join(f"{reason} ({count})" for reason, count in reasons.most_common(3))
        raise InputError(
            f"Aucune correction automatique ne convient pour ce constat ({len(records)} essayée"
            f"{'s' if len(records) > 1 else ''}"
            + (f" : {detail})." if detail else ").")
            + " Corrigez-le à la main ou lancez la recherche de renforts.",
            code=CODE,
        )
    _, step, entry = best
    report.update(
        chosen=entry["description"],
        lifted=entry["lifted"],
        findings_after=entry["findings_after"],
    )
    return {"steps": [step], "report": report}


def repair_project(root, panel, code, *, position_mm=None, preserved_zones=None):
    """Write one proposal (not applied) that repairs one finding of an analysed panel."""
    from . import corrections, projects
    from .cutting_workflow import prepare_project_analysis

    if not isinstance(code, str) or not code:
        raise InputError("Code de constat requis.")
    with projects.project_writer(root):
        root, project = projects.load(root)
        _, folder, report = projects.active(root, project)
        if type(panel) is not int or not 1 <= panel <= len(report["panels"]):
            raise InputError("Panneau inconnu")
        settings = strict(Settings, project["settings"])
        if position_mm is not None:
            position_mm = rs._position(position_mm, settings)
        geometry = wkt.loads((folder / f"panel-{panel:02d}.wkt").read_text())
        coords, preserved = corrections._preserved_rects(preserved_zones, settings)
        prepared = prepare_project_analysis(root, settings, project=project)
        brief = prepared.brief
        corrections.check_zone_conflicts(geometry, preserved, brief["spec"].get("protected_zones") if brief else None)
        found = repair(
            geometry,
            settings,
            prepared.analyze,
            code,
            position_mm=position_mm,
            preserved=preserved,
        )
        parameters = {"steps": found["steps"], **({"preserved_zones": coords} if coords else {})}
        return corrections._propose(root, panel, "reinforcement_set", parameters, extra={"finding_repair": found["report"]})
