"""Candidate generation and cutting-finding repair proposals for reinforcement search.

Extracted from ``reinforcement_search.py`` (Roadmap L2 / R3) with zero behaviour change.
"""

import math

import numpy as np
import shapely
import shapely.ops
from shapely.geometry import LineString, Point, box

from . import reinforcement_solutions as solutions
from .geometry import polygons
from .reinforcement_sensitivity import local_sensitivity_score, rank_sensitivity_regions
from .reinforcement_steps import IGNORED_FINDINGS, MAX_FILL_FRACTION, _voids


def _ring_samples(polygon, spacing):
    points = []
    for ring in (polygon.exterior, *polygon.interiors):
        count = max(int(ring.length // spacing), 4)
        distances = np.linspace(0, ring.length, count, endpoint=False)
        points.append(shapely.get_coordinates(shapely.line_interpolate_point(ring, distances)))
    return np.vstack(points)


def _bridge_candidates(
    shape, field, settings, *, width, fillet, limit, peak, max_length=60.0, sensitivity_weight=0.0
):
    """Bridges from mobile metal to a stiffer edge across one opening."""
    tree, values = field["tree"], field["u"]
    sens_tree = field.get("sens_tree") if sensitivity_weight > 0.0 else None
    sens_energy = field.get("sens_energy")
    sens_peak = field.get("sens_peak", 0.0)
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
                weighted = float(value)
                if sens_tree is not None and sens_peak > 0.0:
                    boost = max(
                        local_sensitivity_score(sens_tree, sens_energy, sens_peak, start),
                        local_sensitivity_score(sens_tree, sens_energy, sens_peak, end),
                    )
                    weighted *= 1.0 + sensitivity_weight * boost
                found.append((weighted, start, end))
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


def _sensitivity_centers(field, peak, limit, spacing=35.0):
    """Rank regions by elastic strain-energy density when available; fallback to displacement peaks."""
    sens_points, sens_energy = field.get("sens_points"), field.get("sens_energy")
    if sens_points is not None and sens_energy is not None and len(sens_energy):
        ranked = rank_sensitivity_regions(sens_points, sens_energy, limit=limit, spacing=spacing)
        if ranked:
            return [row["position_mm"] for row in ranked]
    return _hot_centers(field, peak, limit)


def generate_candidates(
    shape,
    field,
    settings,
    *,
    limit=18,
    max_bridge_length_mm=None,
    sensitivity_guided=True,
    bridge_sensitivity_weight=0.0,
):
    """Serialisable candidate steps, best first within each kind, interleaved.

    ``max_bridge_length_mm`` is searched for, not only filtered: shorter bridges take the place of
    the long ones, which come first so that the record says why they were left out.
    When ``sensitivity_guided`` is True and strain-energy sensitivity is available on ``field``,
    local fillets and thickenings target the highest strain-energy regions (bending roots and
    stressed necks) instead of unstressed displacement tips."""
    peak = float(field["u"].max())
    width = round(max(1.5 * settings.ligament_alert_mm, 10.0), 3)
    weight = bridge_sensitivity_weight if sensitivity_guided else 0.0
    options = dict(width=width, fillet=5.0, limit=limit, peak=peak, sensitivity_weight=weight)
    bridges = _bridge_candidates(shape, field, settings, **options)
    too_long = []
    if max_bridge_length_mm is not None:
        too_long = [step for step in bridges if solutions.over_long(step, max_bridge_length_mm)][:3]
        shortened = min(60.0, max_bridge_length_mm)
        bridges = _bridge_candidates(shape, field, settings, **options, max_length=shortened)
    centers = _sensitivity_centers(field, peak, 4) if sensitivity_guided else _hot_centers(field, peak, 4)
    fillets = [{"kind": "fillet", "center": c, "radius_mm": 30.0, "fillet_radius_mm": 6.0} for c in centers]
    amount = round(max(settings.ligament_alert_mm / 4, 1.0), 3)
    thickens = [{"kind": "thicken", "center": c, "radius_mm": 30.0, "amount_mm": amount} for c in centers]
    ordered = bridges[:3] + fillets[:2] + thickens[:1] + bridges[3:] + fillets[2:] + thickens[1:]
    return too_long + ordered[:limit]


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
