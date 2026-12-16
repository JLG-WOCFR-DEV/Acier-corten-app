"""Automated search for local reinforcements that lower the peak normal deflection.

Candidates come from the current displacement field: bridges from the most mobile
metal to a stiffer edge of the same opening, local fillets, and local thickening.
Each round screens a few candidates with the mechanical solver on a coarse mesh and
keeps the best one. A second phase then targets the remaining cutting warnings
(thin necks, dense cuts, open area): repairs are ranked by the cutting analysis and
kept only if the deflection stays within bounds. The final geometry is checked on
finer meshes. The result is an ordinary correction proposal (``reinforcement_set``);
nothing is applied here.
"""

import math
import shutil
import tempfile
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import numpy as np
import shapely
import shapely.ops
from scipy.spatial import cKDTree
from shapely import wkt
from shapely.geometry import LineString, Point, box

from .conformance import _clean
from .geometry import polygons
from .mechanical_case import file_digest, number, read_json, strict, write_json
from .model import InputError, Settings

STEP_KINDS = ("bridge", "fillet", "thicken", "offset", "fill")
MAX_STEPS = 16
MAX_FILL_FRACTION = 0.005
IGNORED_FINDINGS = {"BRIEF_SETTINGS_CHANGED"}
REMOVED_TOLERANCE_MM2 = 0.01
PROVISIONAL_NOTICE = (
    "Recherche automatique sous le cas mécanique du projet (appuis idéaux, charges saisies). "
    "Flèches comparatives seulement : ni vent réel, ni fixations, ni voile de découpe. "
    "Règles Oxymax non confirmées."
)


# --------------------------------------------------------------------------- steps


def _closing(geometry, radius):
    return geometry.buffer(radius, quad_segs=8).buffer(-radius, quad_segs=8)


def validate_steps(steps, settings):
    """Strictly normalise serialisable steps. Raises InputError on any unknown field."""
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise InputError(f"Un ensemble de renforts contient de 1 à {MAX_STEPS} étapes.")
    side = min(settings.panel_width_mm, settings.panel_height_mm)
    diagonal = math.hypot(settings.panel_width_mm, settings.panel_height_mm) / 2
    normalised = []
    for step in steps:
        if not isinstance(step, dict):
            raise InputError("Étape de renfort invalide.")
        kind = step.get("kind")
        if kind == "bridge":
            if set(step) != {"kind", "points", "width_mm", "fillet_radius_mm"}:
                raise InputError("Pont de renfort : champs inconnus ou manquants.")
            points = step["points"]
            if not isinstance(points, list) or not 2 <= len(points) <= 8:
                raise InputError("Pont de renfort : 2 à 8 points requis.")
            points = [_position(p, settings) for p in points]
            if LineString(points).length <= 0:
                raise InputError("Pont de renfort : points confondus.")
            normalised.append(
                {
                    "kind": kind,
                    "points": points,
                    "width_mm": number(step["width_mm"], "largeur de pont", 1.0, side / 4),
                    "fillet_radius_mm": number(step["fillet_radius_mm"], "rayon de congé", 0.0, 25.0),
                }
            )
        elif kind == "fillet":
            if set(step) != {"kind", "center", "radius_mm", "fillet_radius_mm"}:
                raise InputError("Congé de renfort : champs inconnus ou manquants.")
            normalised.append(
                {
                    "kind": kind,
                    "center": _position(step["center"], settings),
                    # Up to the whole panel: a global fillet rounds every re-entrant corner.
                    "radius_mm": number(step["radius_mm"], "rayon de zone", 1.0, diagonal),
                    "fillet_radius_mm": number(step["fillet_radius_mm"], "rayon de congé", 0.5, 25.0),
                }
            )
        elif kind == "thicken":
            if set(step) != {"kind", "center", "radius_mm", "amount_mm"}:
                raise InputError("Épaississement de renfort : champs inconnus ou manquants.")
            radius = number(step["radius_mm"], "rayon de zone", 1.0, side / 4)
            normalised.append(
                {
                    "kind": kind,
                    "center": _position(step["center"], settings),
                    "radius_mm": radius,
                    "amount_mm": number(step["amount_mm"], "épaississement", 0.1, min(radius / 2, 10.0)),
                }
            )
        elif kind == "offset":
            if set(step) != {"kind", "amount_mm"}:
                raise InputError("Décalage du contour : champs inconnus ou manquants.")
            normalised.append({"kind": kind, "amount_mm": number(step["amount_mm"], "décalage du contour", 0.05, 3.0)})
        elif kind == "fill":
            if set(step) != {"kind", "point"}:
                raise InputError("Comblement d’ouverture : champs inconnus ou manquants.")
            normalised.append({"kind": kind, "point": _position(step["point"], settings)})
        else:
            raise InputError("Type d’étape de renfort inconnu.")
    return normalised


def _position(value, settings):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise InputError("Position X,Y requise")
    return [number(value[0], "X", 0, settings.panel_width_mm), number(value[1], "Y", 0, settings.panel_height_mm)]


def _apply_step(shape, step, bounds):
    kind = step["kind"]
    if kind == "offset":
        # Outward offset of every contour; simplified less than the offset, so it still covers the metal.
        amount = step["amount_mm"]
        return shape.union(shape.buffer(amount, quad_segs=8).simplify(min(0.02, amount / 4)).intersection(bounds))
    if kind == "fill":
        point = Point(step["point"])
        found = [v for v in polygons(bounds.difference(shape)) if v.covers(point)]
        if len(found) != 1:
            raise InputError("Le point de comblement doit être dans une seule ouverture.")
        if found[0].area > MAX_FILL_FRACTION * bounds.area:
            raise InputError(f"Comblement limité aux ouvertures de moins de {MAX_FILL_FRACTION * 100:g} % du panneau.")
        return shape.union(found[0])
    if kind == "bridge":
        link = LineString(step["points"]).buffer(step["width_mm"] / 2, quad_segs=8).intersection(bounds)
        joined = shape.union(link)
        fillet = step["fillet_radius_mm"]
        if fillet > 0:
            # The closing inside link+2f only depends on metal within link+4f.
            window = link.buffer(4 * fillet, quad_segs=8)
            rounded = _closing(joined.intersection(window), fillet).intersection(link.buffer(2 * fillet, quad_segs=8))
            joined = joined.union(rounded.simplify(0.05))
        return joined
    disk = Point(step["center"]).buffer(step["radius_mm"], quad_segs=16)
    if kind == "fillet":
        fillet = step["fillet_radius_mm"]
        rounded = _closing(shape.intersection(disk.buffer(2 * fillet, quad_segs=8)), fillet).intersection(disk)
        return shape.union(rounded.simplify(0.05))
    amount = step["amount_mm"]
    grown = shape.intersection(disk.buffer(amount, quad_segs=8)).buffer(amount, quad_segs=8).intersection(disk)
    return shape.union(grown.simplify(0.05))


def apply_steps(geometry, steps, settings):
    """Deterministic geometry for validated steps. Near-duplicate vertices are removed
    once at the end: they made meshing time out on the manual 02-ramures variant."""
    bounds = box(0, 0, settings.panel_width_mm, settings.panel_height_mm)
    shape = geometry
    for step in steps:
        shape = _clean(_apply_step(shape, step, bounds))
    return _clean(shape.intersection(bounds)).simplify(1e-6)


def _voids(geometry, settings):
    return polygons(box(0, 0, settings.panel_width_mm, settings.panel_height_mm).difference(geometry))


def _min_void_area(settings):
    return max(settings.ligament_alert_mm**2, 25.0)


def check_change(original, changed, settings, preserved=None, *, allowed_fills=0):
    """Return a refusal reason, or None when the reinforcement is acceptable."""
    if changed.is_empty or not changed.is_valid:
        return "Géométrie renforcée invalide."
    if original.difference(changed).area > REMOVED_TOLERANCE_MM2:
        return "Le renfort retirerait du métal existant."
    added = changed.difference(original)
    if added.area <= 1.0:
        return "Le renfort n’ajoute presque aucun métal."
    if preserved is not None and added.intersection(preserved).area > 1e-6:
        return "Le renfort modifierait une zone de dessin protégée."
    smallest = _min_void_area(settings)

    def small(void):
        # Too little area, or too thin for the smallest cut hole.
        return void.area < smallest or void.buffer(-settings.hole_alert_mm / 2).is_empty

    before, after = _voids(original, settings), _voids(changed, settings)
    lost = sum(1 for v in before if not small(v)) - sum(1 for v in after if not small(v))
    if sum(1 for v in after if small(v)) > sum(1 for v in before if small(v)):
        return "Le renfort laisserait un évidement trop petit pour la découpe."
    if lost > allowed_fills:
        return "Le renfort comblerait un évidement du dessin."
    return None


def _density(analysis):
    return ((analysis.get("metrics") or {}).get("flatness") or {}).get("max_local_cut_density_m_per_m2")


def aggravation(before, after):
    """Refusal reason when the cutting analysis gets worse: a new finding, or a denser cut
    where the original already exceeds the cut-density threshold."""
    base = Counter(f["code"] for f in before["findings"])
    codes = Counter(f["code"] for f in after["findings"])
    worse = sorted(code for code, count in codes.items() if count > base[code])
    if worse:
        return "Nouveaux constats de découpe : " + ", ".join(worse)
    old, new = _density(before), _density(after)
    if codes["CUT_DENSITY"] and old is not None and new is not None and new > old + 0.01:
        return f"Densité de découpe aggravée : {old:.2f} → {new:.2f} m/m²."
    return None


# --------------------------------------------------------------------- candidates


def _ring_samples(polygon, spacing):
    points = []
    for ring in (polygon.exterior, *polygon.interiors):
        count = max(int(ring.length // spacing), 4)
        distances = np.linspace(0, ring.length, count, endpoint=False)
        points.append(shapely.get_coordinates(shapely.line_interpolate_point(ring, distances)))
    return np.vstack(points)


def _bridge_candidates(shape, field, settings, *, width, fillet, limit, peak):
    """Bridges from mobile metal to a stiffer edge across one opening."""
    tree, values = field["tree"], field["u"]
    hot = field["nodes"][values >= 0.6 * peak]
    if not len(hot):
        return []
    hot_cloud = shapely.multipoints(hot)
    min_length = max(2 * settings.hole_alert_mm, 4.0)
    max_length = 60.0
    found = []
    for void in _voids(shape, settings):
        if void.distance(hot_cloud) > width:
            continue
        samples = _ring_samples(void, 3.0)
        u = values[tree.query(samples)[1]]
        anchors = np.flatnonzero(u >= 0.6 * peak)
        if not len(anchors):
            continue
        anchors = anchors[np.argsort(-u[anchors])][:60]
        targets = np.arange(len(samples))
        if len(targets) > 400:
            targets = targets[:: math.ceil(len(targets) / 400)]
        a, t = samples[anchors], samples[targets]
        length = np.linalg.norm(a[:, None, :] - t[None, :, :], axis=2)
        ua, ut = u[anchors][:, None], u[targets][None, :]
        ok = (length >= min_length) & (length <= max_length) & (ut <= 0.7 * ua)
        if not ok.any():
            continue
        score = np.where(ok, (ua - ut) / (length + width), -np.inf)
        order = np.argsort(score, axis=None)[::-1][:300]
        rows, cols = np.unravel_index(order, score.shape)
        rows, cols = rows[np.isfinite(score[rows, cols])], cols[np.isfinite(score[rows, cols])]
        starts, ends = a[rows], t[cols]
        direction = (ends - starts) / length[rows, cols][:, None]
        inner = shapely.linestrings(np.stack([starts + 0.5 * direction, ends - 0.5 * direction], axis=1))
        shapely.prepare(void)
        inside = shapely.contains(void, inner)
        for start, end, value, flag in zip(starts, ends, score[rows, cols], inside):
            if flag:
                found.append((float(value), start, end))
    found.sort(key=lambda item: -item[0])
    chosen = []
    for value, start, end in found:
        middle = (start + end) / 2
        if any(
            np.linalg.norm(start - s) < 15 or np.linalg.norm(end - e) < 15 or np.linalg.norm(middle - (s + e) / 2) < 20
            for _, s, e in chosen
        ):
            continue
        chosen.append((value, start, end))
        if len(chosen) >= limit:
            break
    return [
        {
            "kind": "bridge",
            "points": [[round(float(s[0]), 3), round(float(s[1]), 3)], [round(float(e[0]), 3), round(float(e[1]), 3)]],
            "width_mm": width,
            "fillet_radius_mm": fillet,
        }
        for _, s, e in chosen
    ]


def _hot_centers(field, peak, limit, spacing=40.0):
    values, nodes = field["u"], field["nodes"]
    order = np.argsort(-values)
    centers = []
    for index in order:
        if values[index] < 0.6 * peak:
            break
        point = nodes[index]
        if all(np.linalg.norm(point - c) >= spacing for c in centers):
            centers.append(point)
            if len(centers) >= limit:
                break
    return [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in centers]


def generate_candidates(shape, field, settings, *, limit=18):
    """Serialisable candidate steps, best first within each kind, interleaved."""
    peak = float(field["u"].max())
    width = round(max(1.5 * settings.ligament_alert_mm, 10.0), 3)
    bridges = _bridge_candidates(shape, field, settings, width=width, fillet=5.0, limit=limit, peak=peak)
    centers = _hot_centers(field, peak, 4)
    fillets = [{"kind": "fillet", "center": c, "radius_mm": 30.0, "fillet_radius_mm": 6.0} for c in centers]
    amount = round(max(settings.ligament_alert_mm / 4, 1.0), 3)
    thickens = [{"kind": "thicken", "center": c, "radius_mm": 30.0, "amount_mm": amount} for c in centers]
    ordered = bridges[:3] + fillets[:2] + thickens[:1] + bridges[3:] + fillets[2:] + thickens[1:]
    return ordered[:limit]


def describe(step):
    if step["kind"] == "bridge":
        (x1, y1), (x2, y2) = step["points"][0], step["points"][-1]
        return f"Pont {step['width_mm']:g} mm ({x1:.0f}, {y1:.0f}) → ({x2:.0f}, {y2:.0f})"
    if step["kind"] == "offset":
        return f"Décalage du contour de {step['amount_mm']:g} mm"
    if step["kind"] == "fill":
        x, y = step["point"]
        return f"Comblement de l’ouverture en ({x:.0f}, {y:.0f})"
    x, y = step["center"]
    if step["kind"] == "fillet":
        return f"Congés R {step['fillet_radius_mm']:g} mm autour de ({x:.0f}, {y:.0f})"
    return f"Épaississement {step['amount_mm']:g} mm autour de ({x:.0f}, {y:.0f})"


# ------------------------------------------------------------------- repairs


def _findings(analysis):
    return [
        f for f in analysis["findings"] if f["code"] not in IGNORED_FINDINGS and f["severity"] in ("error", "warning")
    ]


def badness(analysis):
    """Lexicographic cutting score: errors, warnings, then how far measured values exceed their thresholds."""
    findings = _findings(analysis)
    errors = sum(1 for f in findings if f["severity"] == "error")
    excess = 0.0
    for f in findings:
        evidence = f.get("evidence") or {}
        if f["code"] == "CUT_DENSITY" and evidence.get("threshold_m_per_m2"):
            excess += max(0.0, evidence["cut_density_m_per_m2"] / evidence["threshold_m_per_m2"] - 1)
        elif f["code"] == "OPEN_AREA" and evidence.get("threshold_percent"):
            excess += max(0.0, evidence["open_area_percent"] / evidence["threshold_percent"] - 1)
        elif "measured_width_mm" in evidence and evidence.get("threshold_mm"):
            excess += max(0.0, 1 - evidence["measured_width_mm"] / evidence["threshold_mm"])
    return (errors, len(findings) - errors, round(excess, 6))


def finding_codes(analysis):
    return sorted(f["code"] for f in _findings(analysis))


def _necks(shape, radius, limit=3):
    """Midpoints between metal cores that an erosion of ``radius`` separates."""
    cores = sorted(polygons(shape.buffer(-radius, quad_segs=8)), key=lambda c: -c.area)
    necks = []
    for core in cores[1 : limit + 1]:
        others = shapely.union_all([c for c in cores if c is not core])
        a, b = shapely.ops.nearest_points(core, others)
        necks.append(([(a.x + b.x) / 2, (a.y + b.y) / 2], a.distance(b)))
    return necks


def _round_point(point):
    return [round(float(point[0]), 3), round(float(point[1]), 3)]


def repair_candidates(shape, analysis, settings, *, limit=24):
    """Serialisable repairs aimed at the reported cutting findings, most specific first."""
    bridge = settings.ligament_alert_mm
    hole = settings.hole_alert_mm
    panel = settings.panel_width_mm * settings.panel_height_mm
    found = []
    for f in _findings(analysis):
        code, evidence, position = f["code"], f.get("evidence") or {}, f.get("position_mm")
        center = _round_point(position) if position is not None else None
        if code == "OPEN_AREA" and evidence.get("threshold_percent"):
            missing = panel * (evidence["open_area_percent"] - evidence["threshold_percent"]) / 100
            inner = max(1.0, sum(r.length for p in polygons(shape) for r in p.interiors))
            for factor in (1.05, 1.3):
                amount = min(bridge / 4, max(0.05, missing * factor / inner + 0.02))
                found.append({"kind": "offset", "amount_mm": round(amount, 3)})
            whole = math.hypot(settings.panel_width_mm, settings.panel_height_mm) / 2
            middle = [settings.panel_width_mm / 2, settings.panel_height_mm / 2]
            for fillet in (hole, 1.6 * hole, 2.4 * hole):
                found.append(
                    {
                        "kind": "fillet",
                        "center": middle,
                        "radius_mm": math.floor(whole * 1000) / 1000,
                        "fillet_radius_mm": round(fillet, 3),
                    }
                )
        elif code == "CUT_DENSITY" and center is not None:
            half = (evidence.get("window_mm") or 150.0) / 2
            window = box(center[0] - half, center[1] - half, center[0] + half, center[1] + half)
            # Rounding re-entrant corners shortens the cut; small radii and the window core keep cuts apart.
            for zone in (min(half, 100.0), min(half, 100.0) / 2):
                for fillet in (0.6 * hole, hole, 1.6 * hole):
                    found.append(
                        {
                            "kind": "fillet",
                            "center": center,
                            "radius_mm": round(zone, 3),
                            "fillet_radius_mm": round(max(0.5, fillet), 3),
                        }
                    )
            # Small openings that carry the most cut length inside the window per mm² of opening lost.
            holes = [
                v
                for v in _voids(shape, settings)
                if v.area <= MAX_FILL_FRACTION * panel and window.contains(v.representative_point())
            ]
            ranked = sorted(holes, key=lambda v: -v.boundary.intersection(window).length / v.area)
            for void in ranked[:2]:
                found.append({"kind": "fill", "point": _round_point(void.representative_point().coords[0])})
        elif code == "EROSION_DISCONNECTION":
            radius = evidence.get("radius_mm") or bridge / 2
            for point, gap in _necks(shape, radius):
                for amount in (0.5, 1.0):
                    found.append(
                        {
                            "kind": "thicken",
                            "center": _round_point(point),
                            "radius_mm": round(max(10.0, gap / 2 + 2 * radius), 3),
                            "amount_mm": amount,
                        }
                    )
        elif center is not None and "measured_width_mm" in evidence and evidence.get("threshold_mm"):
            shortfall = max(0.0, evidence["threshold_mm"] - evidence["measured_width_mm"])
            for amount in (shortfall / 2 + 0.2, shortfall + 0.4):
                found.append(
                    {
                        "kind": "thicken",
                        "center": center,
                        "radius_mm": 12.0,
                        "amount_mm": round(max(0.1, min(amount, 5.0)), 3),
                    }
                )
        elif center is not None:
            # Tips, necks and small cutouts: round the opening; widen close cuts.
            found.append({"kind": "fillet", "center": center, "radius_mm": 15.0, "fillet_radius_mm": round(hole, 3)})
            found.append({"kind": "thicken", "center": center, "radius_mm": 12.0, "amount_mm": 0.5})
            if code == "SMALL_CUTOUT":
                found.append({"kind": "fill", "point": center})
    unique = []
    for step in found:
        if step not in unique:
            unique.append(step)
    return unique[:limit]


# ------------------------------------------------------------------------ search


def _field(result):
    nodes = np.asarray(result["nodes"], dtype=float)
    u = np.abs(np.asarray(result["uz"], dtype=float))
    return {"nodes": nodes, "u": u, "tree": cKDTree(nodes), "peak": float(result["max_displacement_mm"])}


def _peak_position(result):
    u = np.abs(np.asarray(result["uz"], dtype=float))
    x, y = np.asarray(result["nodes"], dtype=float)[int(u.argmax())]
    return [round(float(x), 2), round(float(y), 2)]


@contextmanager
def _pool(parallel):
    """On cancellation, queued screening runs are dropped; running ones finish."""
    pool = ThreadPoolExecutor(max_workers=max(1, parallel))
    try:
        yield pool
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def search(
    original,
    settings,
    solve,
    *,
    analyze,
    target_mm=None,
    max_rounds=3,
    candidates_per_round=6,
    screen_mesh_mm=6.0,
    verify_meshes_mm=(3.0,),
    preserved=None,
    max_added_mass_g=None,
    min_gain=0.02,
    parallel=3,
    repair=True,
    max_repair_rounds=6,
    progress=lambda message: None,
):
    """Greedy screened search. ``solve(geometry, mesh_mm, label)`` returns
    ``{'max_displacement_mm', 'nodes' (SVG y-down mm), 'uz', 'summary'}`` or raises."""
    started = time.perf_counter()
    base_analysis = analyze(original)
    kg_per_mm2 = settings.thickness_mm * settings.density_kg_m3 * 1e-9
    progress(f"Calcul de référence (maille {screen_mesh_mm:g} mm)")
    base = solve(original, screen_mesh_mm, "reference")
    current_field = _field(base)
    steps, rounds, stop = [], [], "max_rounds"
    geometry = original

    def screened(label_step):
        label, step, changed = label_step
        try:
            return label, step, changed, solve(changed, screen_mesh_mm, label), None
        except (InputError, OSError, ValueError, TimeoutError) as exc:
            return label, step, changed, None, str(exc)

    with _pool(parallel) as pool:
        for index in range(1, max_rounds + 1):
            start_peak = current_field["peak"]
            if target_mm is not None and start_peak <= target_mm:
                stop = "target_reached"
                break
            if len(steps) >= MAX_STEPS:
                break
            progress(f"Tour {index} : recherche de candidats autour de la flèche de {start_peak:.4f} mm")
            records, queue = [], []
            for n, step in enumerate(generate_candidates(geometry, current_field, settings), 1):
                if len(queue) >= candidates_per_round:
                    break
                label = f"tour-{index}-candidat-{n}"
                entry = {
                    "label": label,
                    "description": describe(step),
                    "step": step,
                    "status": "rejected",
                    "reason": None,
                    "max_displacement_mm": None,
                    "added_area_mm2": None,
                }
                records.append(entry)
                try:
                    changed = apply_steps(original, validate_steps(steps + [step], settings), settings)
                except (InputError, ValueError, shapely.errors.GEOSException) as exc:
                    entry["reason"] = f"Géométrie impossible : {exc}"
                    continue
                entry["added_area_mm2"] = round(changed.difference(geometry).area, 3)
                reason = check_change(geometry, changed, settings, preserved)
                if reason is None and max_added_mass_g is not None:
                    if changed.difference(original).area * kg_per_mm2 * 1000 > max_added_mass_g:
                        reason = f"Ajout de métal au-delà de {max_added_mass_g:g} g."
                if reason is None:
                    reason = aggravation(base_analysis, analyze(changed))
                if reason:
                    entry["reason"] = reason
                    continue
                queue.append((label, step, changed))
            if not queue:
                rounds.append({"round": index, "start_mm": start_peak, "candidates": records, "accepted": None})
                stop = "no_candidate"
                break
            progress(f"Tour {index} : criblage de {len(queue)} candidats (maille {screen_mesh_mm:g} mm)")
            outcomes = list(pool.map(screened, queue))
            by_label = {entry["label"]: entry for entry in records}
            best = None
            for label, step, changed, result, error in outcomes:
                entry = by_label[label]
                if error:
                    entry.update(status="failed", reason=error)
                    continue
                entry.update(status="screened", max_displacement_mm=result["max_displacement_mm"])
                if best is None or result["max_displacement_mm"] < best[3]["max_displacement_mm"]:
                    best = (label, step, changed, result)
            accepted = None
            if best is not None and best[3]["max_displacement_mm"] <= start_peak * (1 - min_gain):
                accepted = best[0]
                steps.append(best[1])
                geometry = best[2]
                current_field = _field(best[3])
            rounds.append({"round": index, "start_mm": start_peak, "candidates": records, "accepted": accepted})
            if accepted is None:
                stop = "no_gain"
                break
            progress(f"Tour {index} : {by_label[accepted]['description']} → {current_field['peak']:.4f} mm")
        else:
            if target_mm is not None and current_field["peak"] <= target_mm:
                stop = "target_reached"
        repair_report = None
        if repair:
            stiff_peak = current_field["peak"]
            allowed = stiff_peak * (1 + min_gain) if target_mm is None else max(target_mm, stiff_peak * (1 + min_gain))
            context = {
                "original": original,
                "settings": settings,
                "solve": solve,
                "analyze": analyze,
                "preserved": preserved,
                "budget_g": max_added_mass_g,
                "kg_per_mm2": kg_per_mm2,
                "screen_mesh_mm": screen_mesh_mm,
                "pool": pool,
                "parallel": parallel,
                "progress": progress,
            }
            repair_report, geometry, steps, result = _repair(
                context, geometry, steps, allowed, max_repair_rounds, base_analysis
            )
            if result is not None:
                current_field = _field(result)
        if not steps:
            raise InputError(
                f"Aucun renfort candidat ne réduit la flèche d’au moins {min_gain * 100:g} % "
                f"({base['max_displacement_mm']:.4f} mm au départ)"
                + (" et aucun constat de découpe n’est corrigeable." if repair else ".")
            )
        verification = []
        for mesh in verify_meshes_mm:
            progress(f"Vérification sur maille {mesh:g} mm (référence et renforcé)")
            pair = list(
                pool.map(
                    lambda item: solve(item[0], mesh, item[1]),
                    [(original, f"verification-{mesh:g}-reference"), (geometry, f"verification-{mesh:g}-renforce")],
                )
            )
            reference, final = pair
            verification.append(
                {
                    "mesh_mm": mesh,
                    "baseline_mm": reference["max_displacement_mm"],
                    "final_mm": final["max_displacement_mm"],
                    "improvement_percent": 100 * (1 - final["max_displacement_mm"] / reference["max_displacement_mm"]),
                    "baseline_peak_svg_mm": _peak_position(reference),
                    "final_peak_svg_mm": _peak_position(final),
                    "baseline_run": reference.get("summary"),
                    "final_run": final.get("summary"),
                }
            )
    finest = min(verification, key=lambda item: item["mesh_mm"]) if verification else None
    added = geometry.difference(original).area
    return {
        "steps": steps,
        "geometry": geometry,
        "report": {
            "schema_version": 1,
            "screen_mesh_mm": screen_mesh_mm,
            "verify_meshes_mm": list(verify_meshes_mm),
            "target_mm": target_mm,
            "baseline_screen_mm": base["max_displacement_mm"],
            "baseline_peak_svg_mm": _peak_position(base),
            "final_screen_mm": current_field["peak"],
            "rounds": rounds,
            "verification": verification,
            "meets_target": None if target_mm is None or finest is None else finest["final_mm"] <= target_mm,
            "stop_reason": stop,
            **({"repair": repair_report} if repair_report is not None else {}),
            "added_area_mm2": round(added, 3),
            "added_mass_g": round(added * kg_per_mm2 * 1000, 3),
            "elapsed_seconds": round(time.perf_counter() - started, 1),
            "notice": PROVISIONAL_NOTICE,
        },
    }


def _repair(context, geometry, steps, allowed_mm, max_rounds, base_analysis):
    """Greedy repair of cutting findings. Each round ranks repairs by the cutting analysis
    alone, then screens the best ones and keeps the first whose deflection stays allowed."""
    original, settings, analyze = context["original"], context["settings"], context["analyze"]
    progress, solve, mesh = context["progress"], context["solve"], context["screen_mesh_mm"]
    analysis = analyze(geometry)
    start_codes, score = finding_codes(analysis), badness(analysis)
    rounds, stop, result = [], "max_rounds", None
    for index in range(1, max_rounds + 1):
        if score[:2] == (0, 0):
            stop = "resolved"
            break
        if len(steps) >= MAX_STEPS:
            break
        before_codes = finding_codes(analysis)
        progress(f"Correction {index} : {', '.join(before_codes)}")
        records, ranked = [], []
        for n, step in enumerate(repair_candidates(geometry, analysis, settings), 1):
            label = f"correction-{index}-candidat-{n}"
            entry = {
                "label": label,
                "description": describe(step),
                "step": step,
                "status": "rejected",
                "reason": None,
                "findings_after": None,
                "max_displacement_mm": None,
                "added_area_mm2": None,
            }
            records.append(entry)
            try:
                changed = apply_steps(original, validate_steps(steps + [step], settings), settings)
            except (InputError, ValueError, shapely.errors.GEOSException) as exc:
                entry["reason"] = f"Géométrie impossible : {exc}"
                continue
            entry["added_area_mm2"] = round(changed.difference(geometry).area, 3)
            reason = check_change(
                geometry, changed, settings, context["preserved"], allowed_fills=int(step["kind"] == "fill")
            )
            budget = context["budget_g"]
            if reason is None and budget is not None:
                if changed.difference(original).area * context["kg_per_mm2"] * 1000 > budget:
                    reason = f"Ajout de métal au-delà de {budget:g} g."
            if reason is None:
                after = analyze(changed)
                entry["findings_after"] = finding_codes(after)
                counts, before = Counter(entry["findings_after"]), Counter(before_codes)
                new = sorted(code for code in counts if counts[code] > before[code])
                if new:
                    reason = "Nouveaux constats de découpe : " + ", ".join(new)
                elif badness(after) >= score:
                    reason = "N’améliore pas les constats de découpe."
                else:
                    ranked.append((badness(after), entry["added_area_mm2"], n, step, changed, after, entry))
            if reason:
                entry["reason"] = reason
        ranked.sort(key=lambda item: item[:3])
        accepted = None
        batch = ranked[: max(1, min(2, context["parallel"]))]
        if batch:
            progress(f"Correction {index} : vérification de la flèche pour {len(batch)} candidat(s)")

            def screened(item):
                try:
                    return solve(item[4], mesh, item[6]["label"]), None
                except (InputError, OSError, ValueError, TimeoutError) as exc:
                    return None, str(exc)

            for item, (outcome, error) in zip(batch, context["pool"].map(screened, batch)):
                entry = item[6]
                if error:
                    entry.update(status="failed", reason=error)
                    continue
                entry.update(status="screened", max_displacement_mm=outcome["max_displacement_mm"])
                if outcome["max_displacement_mm"] > allowed_mm:
                    entry["reason"] = f"Flèche {outcome['max_displacement_mm']:.4f} mm au-delà de {allowed_mm:.4f} mm."
                elif accepted is None:
                    accepted, steps, geometry, analysis, result = (
                        entry["label"],
                        steps + [item[3]],
                        item[4],
                        item[5],
                        outcome,
                    )
                    score = badness(analysis)
        for item in ranked[len(batch) :]:
            item[6].update(status="checked", reason="Moins de constats corrigés que les candidats vérifiés.")
        rounds.append(
            {
                "round": index,
                "findings_before": before_codes,
                "findings_after": finding_codes(analysis),
                "candidates": records,
                "accepted": accepted,
            }
        )
        if accepted is None:
            stop = "no_improvement"
            break
        progress(
            f"Correction {index} : {describe(steps[-1])} → {', '.join(finding_codes(analysis)) or 'aucun constat'}"
        )
    else:
        if score[:2] == (0, 0):
            stop = "resolved"
    report = {
        "allowed_mm": allowed_mm,
        "findings_source": finding_codes(base_analysis),
        "findings_before": start_codes,
        "findings_after": finding_codes(analysis),
        "rounds": rounds,
        "stop_reason": stop,
    }
    return report, geometry, steps, result


# --------------------------------------------------------------- solver adapter


def mechanical_solver(case, work, solver="calculix"):
    """Solve a geometry with the project's mechanical case on a given uniform mesh.

    Screening runs live in a temporary folder; only their run.json is kept. Verification
    runs (labels starting with ``verification``) are kept whole under ``work``."""
    from .mechanical import run_case

    work = Path(work)

    def solve(geometry, mesh_mm, label):
        keep = label.startswith("verification")
        holder = None if keep else tempfile.TemporaryDirectory(prefix="renfort-")
        directory = (work / label) if keep else Path(holder.name) / label
        try:
            directory.mkdir(parents=True)
            source = directory / "source.wkt"
            source.write_text(geometry.wkt)
            mesh = replace(case.mesh, size_mm=float(mesh_mm), local_size_mm=float(mesh_mm))
            write_json(
                directory / "case.json",
                replace(
                    case,
                    name=f"{case.name} — {label}",
                    source="source.wkt",
                    source_sha256=file_digest(source),
                    mesh=mesh,
                ).to_dict(),
            )
            record = run_case(directory / "case.json", solver, directory / "run")
            if not keep:
                (work / "criblage").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(directory / "run" / "run.json", work / "criblage" / f"{label}.run.json")
            if record["execution_status"] != "completed":
                raise InputError(f"Calcul {label} : {record.get('reason', record['execution_status'])}")
            results = record.get("results") or {}
            if record["numerical_status"] != "satisfactory" or not results.get("balance", {}).get("passed"):
                raise InputError(f"Calcul {label} : vérification numérique insuffisante.")
            fields = read_json(directory / "run" / "fields.json")
            keys = list(fields["displacements_mm"])
            nodes = np.array([fields["nodes_mm"][k][:2] for k in keys], dtype=float)
            nodes[:, 1] = case.height_mm - nodes[:, 1]
            uz = np.array([fields["displacements_mm"][k][2] for k in keys], dtype=float)
            summary = {
                "label": label,
                "mesh_mm": float(mesh_mm),
                "max_displacement_mm": results["max_displacement_mm"],
                "mass_kg": results.get("mass_kg"),
                "run_sha256": file_digest(directory / "run" / "run.json"),
                "directory": str(directory.relative_to(work.parent.parent)) if keep else None,
            }
            return {
                "max_displacement_mm": float(results["max_displacement_mm"]),
                "nodes": nodes,
                "uz": uz,
                "summary": summary,
            }
        finally:
            if holder is not None:
                holder.cleanup()

    return solve


# ----------------------------------------------------------------- project entry


def search_project(
    root,
    panel,
    *,
    target_mm=None,
    max_rounds=3,
    candidates_per_round=6,
    screen_mesh_mm=6.0,
    verify_mesh_mm=3.0,
    confirm_mesh_mm=None,
    preserved_zones=None,
    max_added_mass_g=None,
    solver="calculix",
    parallel=3,
    repair_findings=True,
    emit=lambda data: None,
    solver_factory=None,
):
    """Search reinforcements for one analysed panel and write one proposal (not applied)."""
    from . import corrections, projects
    from .cutting_workflow import analyze_project_geometry, load_project_brief
    from .review_journal import _safe

    if solver not in ("calculix", "aster"):
        raise InputError("Solveur inconnu")
    if type(repair_findings) is not bool:
        raise InputError("repair_findings : booléen requis.")
    if type(max_rounds) is not int or not 1 <= max_rounds <= 6:
        raise InputError("Nombre de tours : entier de 1 à 6.")
    if type(candidates_per_round) is not int or not 1 <= candidates_per_round <= 12:
        raise InputError("Candidats par tour : entier de 1 à 12.")
    screen = number(screen_mesh_mm, "maille de criblage", 2.0, 20.0)
    verify = number(verify_mesh_mm, "maille de vérification", 1.0, 20.0)
    meshes = [verify]
    if confirm_mesh_mm is not None:
        confirm = number(confirm_mesh_mm, "maille de confirmation", 1.0, 20.0)
        if confirm != verify:
            meshes.append(confirm)
    target = None if target_mm is None else number(target_mm, "flèche visée", 1e-6, 1e4)
    budget = None if max_added_mass_g is None else number(max_added_mass_g, "masse ajoutée maximale", 0.1, 1e5)

    with projects.project_writer(root):
        built = projects.build_case(root, panel)
        root = built["root"]
        settings = strict(Settings, built["settings"])
        geometry = wkt.loads(Path(built["source"]).read_text())
        coords, preserved = corrections._preserved_rects(preserved_zones, settings)
        brief = load_project_brief(root)
        corrections.check_zone_conflicts(geometry, preserved, brief["spec"].get("protected_zones") if brief else None)
        identifier = "reinforcement-search-" + uuid.uuid4().hex[:12]
        work = _safe(root, "calculations/" + identifier)
        work.mkdir(parents=True)
        factory = solver_factory or mechanical_solver
        found = search(
            geometry,
            settings,
            factory(built["case"], work, solver),
            analyze=lambda g: analyze_project_geometry(root, g, settings),
            target_mm=target,
            max_rounds=max_rounds,
            candidates_per_round=candidates_per_round,
            screen_mesh_mm=screen,
            verify_meshes_mm=meshes,
            preserved=preserved,
            max_added_mass_g=budget,
            parallel=parallel,
            repair=repair_findings,
            progress=lambda message: emit({"stage": "search_reinforcements", "message": message}),
        )
        report = {**found["report"], "solver": solver, "work_directory": str(work.relative_to(root))}
        write_json(work / "search.json", {**report, "steps": found["steps"]})
        parameters = {"steps": found["steps"], **({"preserved_zones": coords} if coords else {})}
        return corrections._propose(
            root, panel, "reinforcement_set", parameters, extra={"reinforcement_search": report}
        )
