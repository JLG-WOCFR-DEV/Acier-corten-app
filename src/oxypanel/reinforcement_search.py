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
from dataclasses import replace
from pathlib import Path

import numpy as np
import shapely
import shapely.ops
from scipy.spatial import cKDTree
from shapely import wkt
from shapely.geometry import LineString, Point, box

from .conformance import _clean
from .geometry import metal_signature, polygons
from .mechanical_case import file_digest, number, read_json, strict, write_json
from . import reinforcement_solutions as solutions
from .model import InputError, Settings
from .search_capacity import Capacity, Runner, RunResourceError, run_memory_mb
from .svg import write_svg
from .search_resume import FOLDER as RESUME_FOLDER, ResumeStore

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


def _apply_step(shape, step, bounds, preserved=None):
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
        if preserved is not None and found[0].intersection(preserved).area > 1e-6:
            raise InputError("L’ouverture à combler touche une zone de dessin protégée.")
        if found[0].area > MAX_FILL_FRACTION * bounds.area:
            raise InputError(f"Comblement limité aux ouvertures de moins de {MAX_FILL_FRACTION * 100:g} % du panneau.")
        return shape.union(found[0])
    if kind == "bridge":
        link = LineString(step["points"]).buffer(step["width_mm"] / 2, quad_segs=8).intersection(bounds)
        if preserved is not None and link.difference(shape).intersection(preserved).area > 1e-6:
            # A bridge cut in two by a protected zone would link nothing.
            raise InputError("Le pont traverse une zone de dessin protégée.")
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


def apply_steps(geometry, steps, settings, preserved=None):
    """Deterministic geometry for validated steps. Near-duplicate vertices are removed
    once at the end: they made meshing time out on the manual 02-ramures variant.

    Metal a step would add inside ``preserved`` is cut away, so an offset or a fillet
    goes around protected zones instead of being refused; an opening that touches one
    is never filled and a bridge never crosses one."""
    bounds = box(0, 0, settings.panel_width_mm, settings.panel_height_mm)
    shape = geometry
    for step in steps:
        changed = _apply_step(shape, step, bounds, preserved)
        if preserved is not None:
            changed = shape.union(changed.difference(preserved))
        shape = _clean(changed)
    return _clean(shape.intersection(bounds)).simplify(1e-6)


def _voids(geometry, settings):
    return polygons(box(0, 0, settings.panel_width_mm, settings.panel_height_mm).difference(geometry))


def _min_void_area(settings):
    return max(settings.ligament_alert_mm**2, 25.0)


def _void_counts(geometry, settings):
    smallest = _min_void_area(settings)
    voids = _voids(geometry, settings)
    small_count = sum(1 for v in voids if v.area < smallest or v.buffer(-settings.hole_alert_mm / 2).is_empty)
    return small_count, len(voids) - small_count


def check_change(original, changed, settings, preserved=None, *, allowed_fills=0, _before_counts=None):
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
    before_small, before_large = _before_counts if _before_counts is not None else _void_counts(original, settings)
    after_small, after_large = _void_counts(changed, settings)
    lost = before_large - after_large
    if after_small > before_small:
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


def _bridge_candidates(shape, field, settings, *, width, fillet, limit, peak, max_length=60.0):
    """Bridges from mobile metal to a stiffer edge across one opening."""
    tree, values = field["tree"], field["u"]
    hot = field["nodes"][values >= 0.6 * peak]
    if not len(hot):
        return []
    hot_cloud = shapely.multipoints(hot)
    min_length = max(2 * settings.hole_alert_mm, 4.0)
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


def generate_candidates(shape, field, settings, *, limit=18, max_bridge_length_mm=None):
    """Serialisable candidate steps, best first within each kind, interleaved.

    ``max_bridge_length_mm`` is searched for, not only filtered: shorter bridges take the place of
    the long ones, which come first so that the record says why they were left out."""
    peak = float(field["u"].max())
    width = round(max(1.5 * settings.ligament_alert_mm, 10.0), 3)
    options = dict(width=width, fillet=5.0, limit=limit, peak=peak)
    bridges = _bridge_candidates(shape, field, settings, **options)
    too_long = []
    if max_bridge_length_mm is not None:
        too_long = [step for step in bridges if solutions.over_long(step, max_bridge_length_mm)][:3]
        shortened = min(60.0, max_bridge_length_mm)
        bridges = _bridge_candidates(shape, field, settings, **options, max_length=shortened)
    centers = _hot_centers(field, peak, 4)
    fillets = [{"kind": "fillet", "center": c, "radius_mm": 30.0, "fillet_radius_mm": 6.0} for c in centers]
    amount = round(max(settings.ligament_alert_mm / 4, 1.0), 3)
    thickens = [{"kind": "thicken", "center": c, "radius_mm": 30.0, "amount_mm": amount} for c in centers]
    ordered = bridges[:3] + fillets[:2] + thickens[:1] + bridges[3:] + fillets[2:] + thickens[1:]
    return too_long + ordered[:limit]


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


def _neck_chord(shape, point, reach=40.0, directions=36):
    """Shortest straight crossing of the opening through ``point``, or None.

    A neck reported in an opening is closed by metal laid across it: the chord ends on
    the metal at both sides, so the opening splits into two cuttable lobes."""
    center = Point(point)
    if shape.covers(center):
        return None
    best = None
    for k in range(directions):
        angle = math.pi * k / directions
        dx, dy = math.cos(angle) * reach, math.sin(angle) * reach
        line = LineString([(center.x - dx, center.y - dy), (center.x + dx, center.y + dy)])
        gap = line.difference(shape)
        for piece in getattr(gap, "geoms", [gap]):
            if piece.length > 0 and piece.distance(center) < 1e-6 and piece.length < 2 * reach - 1e-6:
                if best is None or piece.length < best.length:
                    best = piece
    if best is None:
        return None
    (x1, y1), (x2, y2) = best.coords[0], best.coords[-1]
    return [_round_point((x1, y1)), _round_point((x2, y2))]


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
        elif code == "CUTOUT_NECK" and center is not None and (chord := _neck_chord(shape, center)) is not None:
            # Close the neck with a short bridge across it (a fillet or a local offset narrows
            # the opening further and brings the cuts too close together).
            for width in (1.25 * bridge, 1.5 * bridge):
                for fillet in (0.6 * hole, hole):
                    found.append(
                        {
                            "kind": "bridge",
                            "points": chord,
                            "width_mm": round(width, 3),
                            "fillet_radius_mm": round(fillet, 3),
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


# Repairs whose deflection is checked in each round. A constant: tied to the number of simultaneous
# runs, it made the retained repair depend on the machine.
REPAIR_CHECKS = 2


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
    capacity=None,
    repair=True,
    max_repair_rounds=10,
    max_bridge_length_mm=None,
    alternatives=True,
    progress=lambda message: None,
    show=lambda best: None,
):
    """Greedy screened search. ``solve(geometry, mesh_mm, label)`` returns
    ``{'max_displacement_mm', 'nodes' (SVG y-down mm), 'uz', 'summary'}`` or raises.

    ``parallel`` and ``capacity(mesh_mm, wanted)`` bound the simultaneous runs; neither changes
    the steps retained. ``show`` receives the best screened geometry so far, never a verified one,
    or None when the search goes back to the original. With ``alternatives``, up to two other
    screened geometries are calculated on the same verification meshes (reinforcement_solutions)."""
    started = time.perf_counter()
    runner = Runner(solve, parallel, capacity, progress)
    with runner.phase("generation"):
        base_analysis = analyze(original)
    kg_per_mm2 = settings.thickness_mm * settings.density_kg_m3 * 1e-9
    progress(f"Calcul de référence (maille {screen_mesh_mm:g} mm)")
    base = runner.one(original, screen_mesh_mm, "reference", "reference")
    current_field = _field(base)
    steps, rounds, stop = [], [], "max_rounds"
    screened = []
    geometry = original

    for index in range(1, max_rounds + 1):
        start_peak = current_field["peak"]
        if target_mm is not None and start_peak <= target_mm:
            stop = "target_reached"
            break
        if len(steps) >= MAX_STEPS:
            break
        progress(f"Tour {index} : recherche de candidats autour de la flèche de {start_peak:.4f} mm")
        records, queue = [], []
        with runner.phase("generation"):
            for n, step in enumerate(
                generate_candidates(geometry, current_field, settings, max_bridge_length_mm=max_bridge_length_mm), 1
            ):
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
                if entry_reason := solutions.over_long(step, max_bridge_length_mm):
                    entry["reason"] = entry_reason
                    continue
                try:
                    changed = apply_steps(original, validate_steps(steps + [step], settings), settings, preserved)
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
        outcomes = runner.batch([(changed, label) for label, _step, changed in queue], screen_mesh_mm, "screening")
        by_label = {entry["label"]: entry for entry in records}
        best = None
        for (label, step, changed), (result, error) in zip(queue, outcomes):
            entry = by_label[label]
            if error is not None:
                entry.update(status="failed", reason=str(error))
                continue
            entry.update(status="screened", max_displacement_mm=result["max_displacement_mm"])
            screened.append(
                {"steps": steps + [step], "geometry": changed, "screen_mm": result["max_displacement_mm"]}
            )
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
        show(_best(geometry, steps, current_field["peak"], base))
    else:
        if target_mm is not None and current_field["peak"] <= target_mm:
            stop = "target_reached"
    # The stiffest path itself, before its cutting repairs, is not another answer.
    pool = [item for item in screened if item["steps"] != steps]
    repair_report = None
    if repair:
        stiff_peak = current_field["peak"]
        allowed = stiff_peak * (1 + min_gain) if target_mm is None else max(target_mm, stiff_peak * (1 + min_gain))
        context = {
            "original": original,
            "settings": settings,
            "analyze": analyze,
            "preserved": preserved,
            "budget_g": max_added_mass_g,
            "max_bridge_length_mm": max_bridge_length_mm,
            "kg_per_mm2": kg_per_mm2,
            "screen_mesh_mm": screen_mesh_mm,
            "runner": runner,
            "progress": progress,
            "stiff_peak": stiff_peak,
            "show": lambda geometry, steps, peak: show(_best(geometry, steps, peak, base) if steps else None),
        }
        repair_report, geometry, steps, result = _repair(
            context, geometry, steps, allowed, max_repair_rounds, base_analysis
        )
        if result is not None:
            current_field = _field(result)
    if not steps:
        # Read in French: decimal comma (recette 2.4).
        gain_text = f"{min_gain * 100:g}".replace(".", ",")
        start_text = f"{base['max_displacement_mm']:.4f}".replace(".", ",")
        raise InputError(
            f"Aucun renfort candidat ne réduit la flèche d’au moins {gain_text} % ({start_text} mm au départ)"
            + (" et aucun constat de découpe n’est corrigeable." if repair else ".")
        )
    others, admitted = [], None
    if alternatives and verify_meshes_mm:
        others, admitted = solutions.pick(
            original,
            {"steps": steps, "geometry": geometry, "screen_mm": current_field["peak"]},
            pool,
            baseline_mm=base["max_displacement_mm"],
            target_mm=target_mm,
        )
        if repair:
            others = _repair_others(context, geometry, others, admitted, min_gain, max_repair_rounds, base_analysis)
    answers = [{"steps": steps, "geometry": geometry}, *others]
    for answer in answers:
        answer.update(verification=[], error=None)
    for mesh in verify_meshes_mm:
        count = f", {len(others)} autre{'s' if len(others) > 1 else ''} solution{'s' if len(others) > 1 else ''}"
        progress(f"Vérification sur maille {mesh:g} mm (référence et renforcé{count if others else ''})")
        running = [answer for answer in answers if answer["error"] is None]
        labels = ["renforce" if answer is answers[0] else f"solution-{answers.index(answer) + 1}" for answer in running]
        (reference, reference_error), *outcomes = runner.batch(
            [
                (original, f"verification-{mesh:g}-reference"),
                *((answer["geometry"], f"verification-{mesh:g}-{label}") for answer, label in zip(running, labels)),
            ],
            mesh,
            "verification",
        )
        if reference_error or outcomes[0][1]:
            raise reference_error or outcomes[0][1]
        for answer, (final, error) in zip(running, outcomes):
            if error is not None:
                # Another answer that fails takes nothing away from the main one: it stays to be calculated.
                answer["error"] = str(error)
                continue
            answer["verification"].append(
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
    verification = answers[0]["verification"]
    finest = min(verification, key=lambda item: item["mesh_mm"]) if verification else None
    added = geometry.difference(original).area
    return {
        "steps": steps,
        "geometry": geometry,
        "others": others,
        "report": {
            "schema_version": 1,
            "screen_mesh_mm": screen_mesh_mm,
            "verify_meshes_mm": list(verify_meshes_mm),
            "target_mm": target_mm,
            "max_bridge_length_mm": max_bridge_length_mm,
            "alternatives_admitted_mm": admitted,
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
            **runner.report(),
            "elapsed_seconds": round(time.perf_counter() - started, 1),
            "notice": PROVISIONAL_NOTICE,
        },
    }


def _best(geometry, steps, peak_mm, base):
    return {
        "geometry": geometry,
        "steps": len(steps),
        "description": describe(steps[-1]),
        "start_mm": base["max_displacement_mm"],
        "max_displacement_mm": peak_mm,
    }


def _repair_others(context, main, others, admitted_mm, min_gain, max_rounds, base_analysis):
    """The same cutting repairs for each other answer, so that the cards compare finished drawings.

    An answer whose repairs would draw one already kept stays as it was screened: it was picked for its difference."""
    original, kept = context["original"], [main]
    for index, item in enumerate(others, 2):
        allowed = max(admitted_mm, item["screen_mm"] * (1 + min_gain))
        # The live preview follows the main path only.
        own = {
            **context,
            "stiff_peak": item["screen_mm"],
            "show": lambda *_: None,
            "label": f"solution-{index}-",
            "progress": lambda message, index=index: context["progress"](
                f"Solution {index}, {message[0].lower()}{message[1:]}"
            ),
        }
        report, geometry, steps, result = _repair(
            own, item["geometry"], item["steps"], allowed, max_rounds, base_analysis
        )
        if result is not None and not any(solutions.same_metal(geometry, other, original) for other in kept):
            item.update(geometry=geometry, steps=steps, screen_mm=result["max_displacement_mm"], repair=report)
        kept.append(item["geometry"])
    return others


def _repair(context, geometry, steps, allowed_mm, max_rounds, base_analysis):
    """Greedy repair of cutting findings. Each round ranks repairs by the cutting analysis
    alone, then screens the best ones and keeps the first whose deflection stays allowed."""
    original, settings, analyze = context["original"], context["settings"], context["analyze"]
    progress, runner, mesh = context["progress"], context["runner"], context["screen_mesh_mm"]
    with runner.phase("generation"):
        analysis = analyze(geometry)
    start_codes, score = finding_codes(analysis), badness(analysis)
    rounds, stop, result = [], "max_rounds", None
    # Last state that cleared a finding: later rounds that only shrink a threshold excess
    # are dropped at the end, so the drawing never changes without a finding lifted.
    kept = {"steps": steps, "geometry": geometry, "analysis": analysis, "result": None, "round": 0}
    for index in range(1, max_rounds + 1):
        if score[:2] == (0, 0):
            stop = "resolved"
            break
        if len(steps) >= MAX_STEPS:
            break
        before_codes = finding_codes(analysis)
        progress(f"Correction {index} : {', '.join(before_codes)}")
        records, ranked = [], []
        with runner.phase("generation"):
            before_counts = _void_counts(geometry, settings)
            analyzed_by_sig = {}
            for n, step in enumerate(repair_candidates(geometry, analysis, settings), 1):
                label = f"{context.get('label', '')}correction-{index}-candidat-{n}"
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
                if step in steps:
                    # Closings and offsets are nearly idempotent: a repeat only adds rounding noise.
                    entry["reason"] = "Correction déjà appliquée."
                    continue
                if too_long := solutions.over_long(step, context["max_bridge_length_mm"]):
                    entry["reason"] = too_long
                    continue
                try:
                    changed = apply_steps(
                        original, validate_steps(steps + [step], settings), settings, context["preserved"]
                    )
                except (InputError, ValueError, shapely.errors.GEOSException) as exc:
                    entry["reason"] = f"Géométrie impossible : {exc}"
                    continue
                entry["added_area_mm2"] = round(changed.difference(geometry).area, 3)
                reason = check_change(
                    geometry,
                    changed,
                    settings,
                    context["preserved"],
                    allowed_fills=int(step["kind"] == "fill"),
                    _before_counts=before_counts,
                )
                budget = context["budget_g"]
                if reason is None and budget is not None:
                    if changed.difference(original).area * context["kg_per_mm2"] * 1000 > budget:
                        reason = f"Ajout de métal au-delà de {budget:g} g."
                if reason is None:
                    sig = metal_signature(changed)
                    after = analyzed_by_sig.get(sig)
                    if after is None:
                        after = analyze(changed)
                        analyzed_by_sig[sig] = after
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
        batch = ranked[:REPAIR_CHECKS]
        if batch:
            progress(f"Correction {index} : vérification de la flèche pour {len(batch)} candidat(s)")
            outcomes = runner.batch([(item[4], item[6]["label"]) for item in batch], mesh, "repair_screening")
            for item, (outcome, error) in zip(batch, outcomes):
                entry = item[6]
                if error is not None:
                    entry.update(status="failed", reason=str(error))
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
                    context["show"](geometry, steps, outcome["max_displacement_mm"])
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
        if len(_findings(analysis)) < len(_findings(kept["analysis"])):
            kept = {"steps": steps, "geometry": geometry, "analysis": analysis, "result": result, "round": index}
    else:
        if score[:2] == (0, 0):
            stop = "resolved"
    trimmed = [r["round"] for r in rounds if r["accepted"] and r["round"] > kept["round"]]
    if trimmed:
        steps, geometry, analysis, result = kept["steps"], kept["geometry"], kept["analysis"], kept["result"]
        progress(
            "Corrections annulées, aucun constat levé : "
            + ", ".join(str(n) for n in trimmed)
            + " (le dessin n’est pas modifié sans bénéfice)"
        )
        context["show"](geometry, steps, result["max_displacement_mm"] if result else context["stiff_peak"])
    report = {
        "allowed_mm": allowed_mm,
        "findings_source": finding_codes(base_analysis),
        "findings_before": start_codes,
        "findings_after": finding_codes(analysis),
        "rounds": rounds,
        "stop_reason": stop,
        "trimmed_rounds": trimmed,
    }
    return report, geometry, steps, result


# --------------------------------------------------------------- solver adapter


def mechanical_solver(case, work, solver="calculix", store=None):
    """Solve a geometry with the project's mechanical case on a given uniform mesh.

    The solver sees ``model_geometry(geometry)``. Screening runs live in a temporary folder
    inside ``work`` (not the system temporary folder, often small); only their run.json is
    kept. Verification runs (labels starting with ``verification``) keep their record,
    report, samples and geometry under ``work``; their decks, mesh and full field, which a
    rerun of ``case.json`` regenerates, are removed and listed in ``pruned.json``.
    ``store`` gives back the complete screening runs of an interrupted search."""
    from .mechanical import run_case

    work = Path(work)

    def solve(geometry, mesh_mm, label):
        started = time.perf_counter()
        keep = label.startswith("verification")
        holder = None if keep else tempfile.TemporaryDirectory(prefix="criblage-", dir=work)
        directory = (work / label) if keep else Path(holder.name) / label
        try:
            if keep and directory.exists():
                # The same run, stopped for lack of resources and repeated alone.
                shutil.rmtree(directory)
            directory.mkdir(parents=True)
            source = directory / "source.wkt"
            model = model_geometry(geometry)
            source.write_text(model.wkt)
            mesh = search_mesh(case.mesh, mesh_mm)
            run_of = replace(
                case,
                name=f"{case.name} — {label}",
                source="source.wkt",
                source_sha256=file_digest(source),
                mesh=mesh,
            )
            key = None if keep or store is None else store.key(run_of)
            previous = store.load(key) if key else None
            if previous:
                result, run_record = previous
                (work / "criblage").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(run_record, work / "criblage" / f"{label}.run.json")
                area = float(model.symmetric_difference(geometry).area)
                summary = {**result["summary"], "label": label, "model_area_change_mm2": area, "reused": True}
                return {**result, "summary": summary}
            write_json(directory / "case.json", run_of.to_dict())
            record = run_case(directory / "case.json", solver, directory / "run")
            if not keep:
                (work / "criblage").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(directory / "run" / "run.json", work / "criblage" / f"{label}.run.json")
            if record["execution_status"] != "completed":
                message = f"Calcul {label} : {record.get('reason', record['execution_status'])}"
                resource = _missing_resource(record)
                raise RunResourceError(message, resource) if resource else InputError(message)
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
                "model_simplify_mm": MODEL_SIMPLIFY_MM,
                "model_area_change_mm2": float(model.symmetric_difference(geometry).area),
                "triangles": (record.get("mesh") or {}).get("triangles"),
            }
            if keep:
                summary["pruned_bytes"] = _prune(directory / "run")
            result = {
                "max_displacement_mm": float(results["max_displacement_mm"]),
                "nodes": nodes,
                "uz": uz,
                "summary": summary,
                "timings": _run_timings(record, time.perf_counter() - started),
            }
            if key and record.get("engine_files_match_loaded"):
                store.save(key, result, directory / "run" / "run.json")
            return result
        finally:
            if holder is not None:
                holder.cleanup()

    return solve


def _missing_resource(record):
    """"memory" or "time" when the machine stopped the run, None when its result is at fault."""
    run = record.get("solver_execution") or {}
    if run.get("container_return_code") == 137 or run.get("resource_failure"):
        return "memory"
    return "time" if record["execution_status"] == "timed_out" else None


def _run_timings(record, total):
    """Seconds of one run by step; ``files`` is the rest: decks, controls, records and copies."""
    known = record.get("timings") or {}
    steps = {name: float(known.get(f"{key}_seconds") or 0) for name, key in RUN_STEPS.items()}
    return {**steps, "files": max(0.0, total - sum(steps.values()))}


RUN_STEPS = {"meshing": "mesh", "solving": "solver", "reading": "extraction"}


def mesh_counter(case, geometry, work):
    """Triangles of the solver's own mesh of ``geometry`` at a given size, without solving."""
    from .mechanical import make_mesh

    model = model_geometry(geometry)

    def count(size_mm):
        with tempfile.TemporaryDirectory(prefix="maillage-", dir=work) as folder:
            source = Path(folder) / "source.wkt"
            source.write_text(model.wkt)
            probe = replace(case, mesh=search_mesh(case.mesh, size_mm))
            try:
                mesh, _ = make_mesh(probe, source, Path(folder))
            except InputError:
                # Over the triangle limit or no acceptable mesh at this size: try coarser.
                return case.mesh.max_triangles + 1
            return int(mesh["quality"]["triangles"])

    return count


PRUNED = ("decks", "fields.json", "mesh-attempt-*")


def _prune(run):
    """Remove the regenerable solver files of a kept run; return the bytes freed."""
    removed = []
    for pattern in PRUNED:
        for path in sorted(run.glob(pattern)):
            files = [path] if path.is_file() else [f for f in path.rglob("*") if f.is_file()]
            size = sum(f.stat().st_size for f in files)
            removed.append({"path": path.name, "bytes": size})
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
    write_json(
        run / "pruned.json",
        {
            "removed": removed,
            "reason": "Fichiers du solveur régénérables en relançant case.json ; run.json et manifest.json gardent leurs empreintes.",
        },
    )
    return sum(item["bytes"] for item in removed)


# ----------------------------------------------------------------- mesh plan

# The mechanical model drops boundary vertices within this distance of the drawn contour.
# Catalogue drawings carry thousands of sub-0.1 mm, nearly collinear segments: Gmsh turns
# them into slivers (minimum angle near 1e-6°) and the refinement fallback then exceeds the
# triangle limit (818 565 triangles on the 900 x 1800 mm `atelier-ramures`). The cut
# geometry, the proposal and the analysis keep the exact contour.
MODEL_SIMPLIFY_MM = 0.01
# Search runs size their mesh from the requested size alone, as the bench cases do. The
# project's "legacy" policy also follows the short contour segments inward: on
# `atelier-ramures` it gives 53 083 triangles at 9.5 mm against 21 475 here.
SIZE_SOURCE_POLICY = "background_field"

# Triangles per run: about k x metal area / h², a first guess only. k ranged from 2.6 to 4.7
# on the bench and reached 7.5 at 9.5 mm on `atelier-ramures`, so a real search counts the
# triangles of each planned mesh with Gmsh before any calculation (``mesh_counter``).
TRIANGLES_PER_AREA = 4.0
# Lowest k observed: the first size probed, so measuring never starts finer than needed.
TRIANGLES_PER_AREA_MIN = 2.5
# On the bench, 35 000 triangles took 43 s and 70 000 took 126 s with CalculiX 2.20 on 2 CPUs.
MESH_BUDGETS = {"screen": 30000, "verify": 60000, "confirm": 120000}
# CalculiX held about 2.9 GiB for 53 083 triangles on `atelier-ramures`: the case memory caps
# the triangles of every run (3 072 MB by default in a project, 5 000 MB on the bench).
MB_PER_THOUSAND_TRIANGLES = 60.0
MAX_PROBES = 4
MESH_LIMITS = {"screen": (2.0, 20.0), "verify": (1.0, 20.0), "confirm": (1.0, 20.0)}
MESH_LABELS = {"screen": "criblage", "verify": "vérification", "confirm": "confirmation"}


def search_mesh(mesh, size_mm):
    """Mesh settings of every search run at ``size_mm``."""
    return replace(mesh, size_mm=float(size_mm), local_size_mm=float(size_mm), size_source_policy=SIZE_SOURCE_POLICY)


def model_geometry(geometry):
    """Geometry handed to the mesher: the contour within ``MODEL_SIMPLIFY_MM``."""
    simple = geometry.simplify(MODEL_SIMPLIFY_MM, preserve_topology=True)
    if simple.is_empty or not simple.is_valid or simple.geom_type != geometry.geom_type:
        return geometry
    return simple


def _half_up(value):
    return math.ceil(2 * value - 1e-9) / 2


def triangle_budget(stage, max_triangles, memory_mb):
    return int(min(MESH_BUDGETS[stage], 0.9 * max_triangles, 1000 * 0.9 * memory_mb / MB_PER_THOUSAND_TRIANGLES))


def mesh_plan(metal_area_mm2, requested, max_triangles, memory_mb=3072, count=None):
    """Mesh sizes no finer than the triangle budget of each stage allows.

    ``requested`` maps "screen", "verify" and optionally "confirm" to a size in mm. A size
    is only ever made coarser, never finer, and every change is reported. ``count(size)``,
    when given, meshes the panel and returns its triangles: a size is then kept only once
    its real mesh fits. Raises before any calculation if a stage cannot fit within its
    size limits."""
    sizes, adjustments, measured = {}, [], {}
    for stage, size in requested.items():
        budget = triangle_budget(stage, max_triangles, memory_mb)
        low, high = MESH_LIMITS[stage]
        k = TRIANGLES_PER_AREA_MIN if count else TRIANGLES_PER_AREA
        needed = max(size, _half_up(math.sqrt(k * metal_area_mm2 / budget)))
        if count:
            for _ in range(MAX_PROBES):
                if needed > high:
                    break
                if needed not in measured:
                    measured[needed] = count(needed)
                if measured[needed] <= budget:
                    break
                needed = _half_up(needed * math.sqrt(measured[needed] / budget) * 1.02)
            else:
                needed = high + 1  # still over budget after every probe
        if needed > high:
            raise InputError(
                f"Panneau trop grand pour la recherche : la maille de {MESH_LABELS[stage]} devrait dépasser "
                f"{high:g} mm pour rester sous {budget} triangles ({metal_area_mm2 / 1e6:.2f} m² de métal). "
                "Augmentez la mémoire du calcul ou réduisez le panneau."
            )
        sizes[stage] = needed
        if needed > size:
            adjustments.append(
                {
                    "stage": stage,
                    "requested_mm": size,
                    "used_mm": needed,
                    "triangle_budget": budget,
                    "triangles": measured.get(needed),
                    "message": f"Maille de {MESH_LABELS[stage]} portée de {size:g} à {needed:g} mm "
                    f"({budget} triangles au plus pour {metal_area_mm2 / 1e6:.2f} m² de métal).",
                }
            )
    if "confirm" in sizes and sizes["confirm"] >= sizes["verify"]:
        adjustments = [item for item in adjustments if item["stage"] != "confirm"]
        adjustments.append(
            {
                "stage": "confirm",
                "requested_mm": requested["confirm"],
                "used_mm": None,
                "triangle_budget": triangle_budget("confirm", max_triangles, memory_mb),
                "triangles": None,
                "message": "Confirmation sur maille plus fine abandonnée : elle ne serait pas plus fine que la vérification.",
            }
        )
        del sizes["confirm"]
    return {
        "metal_area_mm2": metal_area_mm2,
        "triangles_per_area": TRIANGLES_PER_AREA,
        "memory_mb": memory_mb,
        "measured_triangles": {f"{size:g}": n for size, n in measured.items()},
        "model_simplify_mm": MODEL_SIMPLIFY_MM,
        "size_source_policy": SIZE_SOURCE_POLICY,
        "requested_mm": dict(requested),
        "used_mm": sizes,
        "adjustments": adjustments,
    }


# ----------------------------------------------------------------- project entry


def _parameters(steps, coords):
    return {"steps": steps, **({"preserved_zones": coords} if coords else {})}


def _propose_others(context, found, report):
    """One ordinary proposal for each other answer calculated; a failed one keeps its reason instead."""
    from . import corrections

    kg_per_mm2 = context["settings"].thickness_mm * context["settings"].density_kg_m3 * 1e-9
    for item in found["others"]:
        item["proposal"] = None
        if item["error"] is not None:
            continue
        added = solutions.measure(context["original"], item["geometry"], item["steps"], kg_per_mm2)
        finest = min(item["verification"], key=lambda check: check["mesh_mm"])
        own = {
            **{key: value for key, value in report.items() if key != "repair"},
            "rounds": [],
            "final_screen_mm": item["screen_mm"],
            "verification": item["verification"],
            "meets_target": None if report["target_mm"] is None else finest["final_mm"] <= report["target_mm"],
            "added_area_mm2": added["added_area_mm2"],
            "added_mass_g": added["added_mass_g"],
            **({"repair": item["repair"]} if item.get("repair") else {}),
        }
        try:
            item["proposal"] = corrections._propose(
                context["root"],
                context["panel"],
                "reinforcement_set",
                _parameters(item["steps"], context["coords"]),
                extra={"reinforcement_search": own},
            )
        except InputError as error:
            item["error"] = str(error)
        else:
            context["written"].append(item["proposal"]["id"])
    return found["others"]


def _solutions(context, found, others, target_mm, max_bridge_length_mm):
    """What each answer costs and brings, the names it earns, and why one would be set aside."""
    settings, original = context["settings"], context["original"]
    kg_per_mm2 = settings.thickness_mm * settings.density_kg_m3 * 1e-9
    before = context["analyze"](original)
    base = Counter(finding_codes(before))
    main = {"steps": found["steps"], "geometry": found["geometry"], "error": None, "proposal": None}
    main["verification"] = found["report"]["verification"]
    records = []
    for index, item in enumerate([main, *others], 1):
        calculated = item["error"] is None
        finest = min(item["verification"], key=lambda check: check["mesh_mm"]) if calculated else None
        after = item["proposal"]["after"] if item["proposal"] else context["analyze"](item["geometry"])
        codes = Counter(finding_codes(after))
        records.append(
            {
                "name": f"solution-{index}",
                "status": "calculated" if calculated else "to_calculate",
                "reason": item["error"],
                # The first is this very proposal, whose identifier is not known yet.
                "proposal_id": item["proposal"]["id"] if item["proposal"] else None,
                "steps": item["steps"],
                "descriptions": [describe(step) for step in item["steps"]],
                "deflection_mm": finest["final_mm"] if finest else None,
                "improvement_percent": finest["improvement_percent"] if finest else None,
                "mesh_mm": finest["mesh_mm"] if finest else None,
                "checked_meshes": len(item["verification"]),
                **solutions.measure(original, item["geometry"], item["steps"], kg_per_mm2),
                "mass_kg": round(item["geometry"].area * kg_per_mm2, 4),
                "findings": sorted(codes.elements()),
                "new_findings": sorted(code for code in codes if codes[code] > base[code]),
            }
        )
    handling = ((before.get("metrics") or {}).get("flatness") or {}).get("handling_limit_kg")
    return solutions.rank(
        solutions.name_roles(records),
        target_mm=target_mm,
        max_bridge_length_mm=max_bridge_length_mm,
        handling_limit_kg=handling,
        base_mass_kg=original.area * kg_per_mm2,
    )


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
    max_bridge_length_mm=None,
    solver="calculix",
    parallel=3,
    repair_findings=True,
    emit=lambda data: None,
    solver_factory=None,
):
    """Search reinforcements for one analysed panel and write one proposal (not applied)."""
    from . import corrections, projects
    from .cutting_workflow import prepare_project_analysis
    from .review_journal import _safe

    if solver not in ("calculix", "aster"):
        raise InputError("Solveur inconnu")
    if type(repair_findings) is not bool:
        raise InputError("repair_findings : booléen requis.")
    if type(max_rounds) is not int or not 1 <= max_rounds <= 6:
        raise InputError("Nombre de tours : entier de 1 à 6.")
    if type(candidates_per_round) is not int or not 1 <= candidates_per_round <= 12:
        raise InputError("Candidats par tour : entier de 1 à 12.")
    requested = {
        "screen": number(screen_mesh_mm, "maille de criblage", 2.0, 20.0),
        "verify": number(verify_mesh_mm, "maille de vérification", 1.0, 20.0),
    }
    if confirm_mesh_mm is not None:
        confirm = number(confirm_mesh_mm, "maille de confirmation", 1.0, 20.0)
        if confirm != requested["verify"]:
            requested["confirm"] = confirm
    target = None if target_mm is None else number(target_mm, "flèche visée", 1e-6, 1e4)
    budget = None if max_added_mass_g is None else number(max_added_mass_g, "masse ajoutée maximale", 0.1, 1e5)
    longest = solutions.check_limit(max_bridge_length_mm)

    with projects.project_writer(root):
        built = projects.build_case(root, panel)
        root = built["root"]
        settings = strict(Settings, built["settings"])
        geometry = wkt.loads(Path(built["source"]).read_text())
        coords, preserved = corrections._preserved_rects(preserved_zones, settings)
        prepared = prepare_project_analysis(root, settings)
        brief = prepared.brief
        corrections.check_zone_conflicts(geometry, preserved, brief["spec"].get("protected_zones") if brief else None)
        identifier = "reinforcement-search-" + uuid.uuid4().hex[:12]
        work = _safe(root, "calculations/" + identifier)
        work.mkdir(parents=True)
        written = []
        try:
            store = None if solver_factory else ResumeStore(root / "calculations" / RESUME_FOLDER, solver)
            # Coarser meshes on a large panel, measured and announced before any calculation.
            case = built["case"]
            started = time.perf_counter()
            emit({"stage": "search_reinforcements", "message": "Choix des mailles d’après le format et la mémoire du calcul"})
            try:
                plan = mesh_plan(
                    float(geometry.area),
                    requested,
                    case.mesh.max_triangles,
                    case.resources.memory_mb,
                    count=None if solver_factory else mesh_counter(case, geometry, work),
                )
                planning = time.perf_counter() - started
            except InputError:
                shutil.rmtree(work, ignore_errors=True)
                raise
            for item in plan["adjustments"]:
                emit({"stage": "search_reinforcements", "message": item["message"]})
            meshes = [plan["used_mm"]["verify"]] + ([plan["used_mm"]["confirm"]] if "confirm" in plan["used_mm"] else [])
            solve = solver_factory(case, work, solver) if solver_factory else mechanical_solver(case, work, solver, store)
            limit = case.resources.memory_mb

            def run_mb(mesh_mm):
                triangles = plan["measured_triangles"].get(f"{mesh_mm:g}")
                return run_memory_mb(triangles, limit, MB_PER_THOUSAND_TRIANGLES)

            def show(best):
                """The best screened geometry so far. It has no proposal: nothing can apply it."""
                preview = None
                if best is not None:
                    changed = best.pop("geometry")
                    with tempfile.TemporaryDirectory() as folder:
                        size = settings.panel_width_mm, settings.panel_height_mm
                        svg = write_svg(Path(folder) / "preview.svg", changed, *size)
                    preview = {
                        **best,
                        "purpose": "screening_not_verified",
                        "panel": panel,
                        "base_revision": built["revision"]["id"],
                        "mesh_mm": plan["used_mm"]["screen"],
                        "after": prepared.analyze(changed),
                        "preview_svg": svg,
                        **corrections.difference_layers(geometry, changed, settings),
                    }
                message = "Meilleure piste provisoire affichée" if preview else "Aucune piste retenue : dessin d’origine affiché"
                emit({"stage": "search_reinforcements", "message": message, "search_preview": preview})

            try:
                found = search(
                    geometry,
                    settings,
                    solve,
                    analyze=prepared.analyze,
                    target_mm=target,
                    max_rounds=max_rounds,
                    candidates_per_round=candidates_per_round,
                    screen_mesh_mm=plan["used_mm"]["screen"],
                    verify_meshes_mm=meshes,
                    preserved=preserved,
                    max_added_mass_g=budget,
                    max_bridge_length_mm=longest,
                    parallel=parallel,
                    capacity=None if solver_factory else Capacity(run_mb, case.resources.cpus),
                    repair=repair_findings,
                    progress=lambda message: emit({"stage": "search_reinforcements", "message": message}),
                    show=show,
                )
            except InputError as error:
                if error.code == "search_memory" and not any(work.iterdir()):
                    shutil.rmtree(work, ignore_errors=True)
                if store and error.code != "search_memory" and not isinstance(error, RunResourceError):
                    store.clear()  # The search has given its answer: nothing is left to resume.
                raise
            report = {
                **found["report"],
                "mesh_plan": plan,
                "solver": solver,
                "reused_runs": store.reused if store else 0,
                "work_directory": str(work.relative_to(root)),
            }
            report["timings"]["wall_seconds"]["mesh_planning"] = round(planning, 3)
            writing = time.perf_counter()
            context = {
                "root": root,
                "panel": panel,
                "coords": coords,
                "original": geometry,
                "settings": settings,
                "analyze": prepared.analyze,
                "written": written,
            }
            others = _propose_others(context, found, report)
            report["solutions"] = _solutions(context, found, others, target, longest)
            write_json(work / "search.json", {**report, "steps": found["steps"]})
            proposal = corrections._propose(
                root,
                panel,
                "reinforcement_set",
                _parameters(found["steps"], coords),
                extra={"reinforcement_search": report},
            )
            written.append(proposal["id"])
            # The proposal cannot hold the time taken to write itself.
            write_json(
                work / "timings.json",
                {
                    "schema_version": 1,
                    **report["timings"],
                    "writing_seconds": round(time.perf_counter() - writing, 3),
                    "total_seconds": round(time.perf_counter() - started, 3),
                },
            )
            if store:
                store.clear()
            kept = [item["proposal"] for item in others if item["proposal"]]
            return {**proposal, **({"alternatives": kept} if kept else {})}
        except BaseException as error:
            # The answers of one search stand or fall together: no proposal of an unfinished one.
            for identifier in written:
                shutil.rmtree(_safe(root, "proposals/" + identifier), ignore_errors=True)
            if not isinstance(error, KeyboardInterrupt):
                raise
            # Abandoned: only the resume folder keeps the complete runs. Neither a partial record
            # nor a proposal nobody has seen stays behind.
            shutil.rmtree(work, ignore_errors=True)
            raise
