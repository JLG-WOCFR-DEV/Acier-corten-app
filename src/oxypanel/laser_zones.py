"""Laser inspection by zone: what is measured, against which threshold, and where.

The analysis lists what crosses a threshold. This reading starts from the drawing instead: the
narrowest metal really measured, how far it runs, the cuts around it, the local cut length and the
room each opening leaves to pierce it. A missing rule gives « dégagement inconnu », never a pass.
Local cut length is an estimate of the heat risk; it is not a temperature nor a computed warp.
"""

import math

import numpy as np
import shapely
from shapely import STRtree
from shapely.geometry import LinearRing, Point, Polygon

from .flatness import DEFAULTS, _grid, cut_lengths, window_sums
from .geometry import Openings, _steady, _thin_metal, inscribed_circles, polygons
from .model import InputError

MAX_SPOTS = 24
MAX_OPENINGS = 24
# A bridge runs as long as its two edges stay within this ratio of its narrowest width.
FREE_RATIO = 1.25
# From this share of a threshold, a zone is shown before it crosses it.
NEAR = 0.8
RISK_NOTE = (
    "Estimation du risque de voile par la longueur de coupe locale. Ce n’est ni une température, ni une "
    "déformation calculée ; l’ordre de coupe et les amorçages restent à l’atelier."
)
ORIGINS = {
    "workshop_profile": "profil atelier",
    "workshop_conflict": "règle la plus prudente, conflit avec l’atelier à résoudre",
    "cutting_brief": "brief de découpe",
    "thickness_factor": "facteur d’épaisseur de l’application",
    "long_bridge_factor": "repère des ponts longs de l’application",
    "default": "repère de l’application",
}


def _rule(source, status, reference="", dated=""):
    """Origin of a threshold: only a workshop rule can be confirmed."""
    confirmed = source == "workshop_profile" and status == "confirmed"
    return {
        "source": source,
        "status": "confirmed" if confirmed else "provisional",
        "label": ORIGINS.get(source, ORIGINS["default"]) + (", confirmé" if confirmed else ", provisoire"),
        "reference": reference,
        "date": dated,
    }


def _cited(rule):
    return _rule(rule["source"], rule["status"], rule.get("rule_reference", ""), rule.get("rule_date", ""))


def _rings(parts):
    """Every cut contour once, numbered in the order of the drawing: the outside of a piece, then its openings."""
    out = []
    for piece, part in enumerate(parts, 1):
        out.append((LinearRing(part.exterior), "outside", piece))
        out += [(LinearRing(ring), "opening", piece) for ring in part.interiors]
    return out


def _free_length(first, second, width, middle):
    """Length over which both edges stay about as close as at the narrowest point."""
    near = first.intersection(second.buffer(FREE_RATIO * width))
    runs = [g for g in getattr(near, "geoms", [near]) if g.length > 0]
    if len(runs) > 1:
        merged = shapely.line_merge(shapely.MultiLineString(runs))
        runs = list(getattr(merged, "geoms", [merged]))
    return min(runs, key=lambda run: run.distance(middle)).length if runs else 0.0


def _bridges(parts, rings, reach):
    """Metal between two contours, narrowest first."""
    lines = [ring for ring, _, _ in rings]
    i, j = STRtree(lines).query(lines, predicate="dwithin", distance=reach)
    kept = [(int(a), int(b)) for a, b in zip(i, j) if a < b and rings[a][2] == rings[b][2]]
    if not kept:
        return []
    first = np.array([lines[a] for a, _ in kept], dtype=object)
    second = np.array([lines[b] for _, b in kept], dtype=object)
    links = shapely.shortest_line(first, second)
    widths = shapely.length(links)
    out = []
    for k in np.argsort(widths, kind="stable"):
        a, b = kept[k]
        width, link = float(widths[k]), links[k]
        # A third contour between two others: the metal there is measured with each of them.
        if width <= 1e-9 or not parts[rings[a][2] - 1].covers(link):
            continue
        middle = link.interpolate(0.5, normalized=True)
        out.append({"width_mm": width, "position_mm": [middle.x, middle.y], "contours": [a + 1, b + 1],
                    "between": "edge" if "outside" in (rings[a][1], rings[b][1]) else "cuts",
                    "free_length_mm": _free_length(lines[a], lines[b], width, middle)})
        if len(out) == MAX_SPOTS:
            break
    return out


def _necks(parts, geometry, rings, threshold):
    """Necks along one contour, measured by the same section as the analysis."""
    rule = {"threshold_mm": threshold, "source": "default", "status": "provisional"}
    steady, openings = _steady(parts, Openings(geometry), threshold / 2)
    tree = STRtree([ring for ring, _, _ in rings])
    out = []
    for found in _thin_metal(steady, openings, rule, geometry.is_valid):
        width = found["evidence"].get("measured_width_mm")
        if width is None:
            continue
        at = Point(found["position_mm"])
        length = found["evidence"].get("length_mm")
        out.append({"width_mm": width, "position_mm": [at.x, at.y], "contours": [int(tree.nearest(at)) + 1],
                    "between": "neck", "free_length_mm": length if length is not None else 0.0})
    return out


def _spots(parts, geometry, rings, threshold):
    """Narrowest metal of the panel: bridges between contours, then necks narrower than the widest kept."""
    reach, bridges = threshold * 1.5, []
    limit = math.hypot(*np.subtract(geometry.bounds[2:], geometry.bounds[:2]))
    while not bridges and reach < 2 * limit:
        bridges = _bridges(parts, rings, reach)
        reach *= 4
    # A neck matters here when it is narrower than the threshold, or than every bridge.
    narrowest = bridges[0]["width_mm"] if bridges else limit / 4
    scan = max(threshold, min(narrowest, 4 * threshold)) * (1 + 1e-6)
    spots = sorted(bridges + _necks(parts, geometry, rings, scan), key=lambda s: s["width_mm"])
    return spots[:MAX_SPOTS]


def _clearances(rings, lead_in):
    """Largest circle that fits in each opening: its radius is the room left to pierce away from the cut."""
    openings = [(k + 1, Polygon(ring)) for k, (ring, kind, _) in enumerate(rings) if kind == "opening"]
    if not openings:
        return []
    shapes = np.array([shape for _, shape in openings], dtype=object)
    starts, lengths, tolerance = inscribed_circles(shapes)
    order = np.argsort(lengths, kind="stable")
    return [
        {
            "contour": openings[k][0],
            "position_mm": starts[k].tolist(),
            "clearance_mm": float(lengths[k]),
            "area_mm2": shapes[k].area,
            "status": "unknown" if lead_in is None else "short" if lengths[k] < lead_in - tolerance else "enough",
        }
        for k in order
    ]


def _density(geometry, width, height, window):
    dx, dy, nx, ny = _grid(width, height, DEFAULTS["window_mm"])
    size = max(1, round(window / max(dx, dy)))
    cuts, sx, sy = window_sums(cut_lengths(geometry, dx, dy, nx, ny), size)
    values = cuts / (sx * sy * dx * dy) * 1000
    centres_x = (np.arange(values.shape[1]) + sx / 2) * dx
    centres_y = (np.arange(values.shape[0]) + sy / 2) * dy
    return values, centres_x, centres_y, size * max(dx, dy)


def _level(value, limit, *, over):
    """`over`: crossing means exceeding (density); otherwise falling below (width)."""
    if value is None:
        return "clear"
    ratio = value / limit if over else limit / value
    return "crossed" if ratio > 1 + 1e-9 else "near" if ratio >= NEAR else "clear"


def inspect(geometry, settings, rules):
    """Reading of one panel against the thresholds its analysis applies."""
    parts = polygons(geometry)
    if not parts:
        raise InputError("Aucun métal dans ce panneau : rien à inspecter.")
    width, height = settings.panel_width_mm, settings.panel_height_mm
    rings = _rings(parts)
    bridge, density_rule = rules["bridges"], rules["cut_density"]
    spots = _spots(parts, geometry, rings, bridge["threshold_mm"])
    long_rule = rules.get("long_bridges")
    for spot in spots:
        # A long bridge asks for more metal than a short one.
        asked = bridge
        if long_rule and spot["between"] != "neck" and spot["free_length_mm"] > long_rule["length_mm"]:
            asked = long_rule
        if spot["between"] == "edge" and rules["borders"]["threshold_mm"] > asked["threshold_mm"]:
            asked = rules["borders"]
        spot["threshold_mm"] = asked["threshold_mm"]
        spot["rule"] = _cited(asked)
        spot["level"] = _level(spot["width_mm"], asked["threshold_mm"], over=False)

    declared = density_rule.get("value") is not None
    limit = density_rule["value"] if declared else DEFAULTS["cut_density_m_per_m2_per_mm"] * settings.thickness_mm
    values, xs, ys, window = _density(geometry, width, height, density_rule.get("window_mm") or DEFAULTS["window_mm"])
    row, column = np.unravel_index(int(np.argmax(values)), values.shape)
    peak = float(values.max())

    lead_in = rules.get("lead_in")
    required = lead_in["threshold_mm"] if lead_in else None
    openings = _clearances(rings, required)

    # Zones the size of the density window: each keeps its own narrowest metal and cut length.
    step = max(window, DEFAULTS["window_mm"])
    columns, lines = max(1, round(width / step)), max(1, round(height / step))
    spots_in, openings_in = {}, {}
    for items, cells in ((spots, spots_in), (openings, openings_in)):
        for item in items:
            x, y = item["position_mm"]
            cell = min(columns - 1, max(0, int(x * columns / width))), min(lines - 1, max(0, int(y * lines / height)))
            cells.setdefault(cell, []).append(item)
    zones = []
    for j in range(lines):
        for i in range(columns):
            x0, x1 = i * width / columns, (i + 1) * width / columns
            y0, y1 = j * height / lines, (j + 1) * height / lines
            # Windows near an edge are centred half a window inside it: the edge zones take the nearest ones.
            across = _inside(xs, x0, x1)
            down = _inside(ys, y0, y1)
            local = float(values[np.ix_(down, across)].max())
            here = spots_in.get((i, j), [])
            pierced = openings_in.get((i, j), [])
            narrow = min((s["width_mm"] for s in here), default=None)
            levels = [_level(local, limit, over=True), *(s["level"] for s in here)]
            zones.append({
                "id": f"{_letters(i)}{j + 1}",
                "bounds_mm": [x0, y0, x1, y1],
                "density_m_per_m2": local,
                "density_level": levels[0],
                "narrowest_mm": narrow,
                "openings": len(pierced),
                "openings_to_check": sum(o["status"] != "enough" for o in pierced),
                "level": "crossed" if "crossed" in levels else "near" if "near" in levels else "clear",
            })
    return {
        "narrowest": spots[0] if spots else None,
        "spots": spots,
        "density": {
            "value_m_per_m2": peak,
            "limit_m_per_m2": limit,
            "position_mm": [float(xs[column]), float(ys[row])],
            "window_mm": window,
            "level": _level(peak, limit, over=True),
            "rule": _cited(density_rule) if declared else _rule("default", "provisional"),
            "note": RISK_NOTE,
        },
        "piercing": {
            "closed_contours": len(rings),
            "openings": len(openings),
            "required_mm": required,
            "rule": _cited(lead_in) if lead_in else None,
            "counts": {s: sum(o["status"] == s for o in openings) for s in ("enough", "short", "unknown")},
            "smallest": openings[:MAX_OPENINGS],
        },
        "zones": zones,
    }


def _inside(centres, low, high):
    """Indexes of the window centres in a zone; the nearest one when the zone holds none."""
    mask = (centres >= low) & (centres <= high)
    return np.flatnonzero(mask) if mask.any() else np.array([int(np.argmin(np.abs(centres - (low + high) / 2)))])


def _letters(index):
    text = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        text = chr(65 + rest) + text
    return text


def inspect_project(root, panel, expected_revision=None):
    """Inspection of one analyzed panel; read only."""
    from shapely import wkt

    from . import projects
    from .cutting_workflow import prepare_project_analysis

    prepared = prepare_project_analysis(root)
    project = prepared.project
    if project["dirty"]:
        raise InputError("Analysez le motif avant de l’inspecter : ses réglages ont changé.")
    revision, folder, report = projects.active(prepared.root, project)
    if expected_revision is not None and expected_revision != revision["id"]:
        raise InputError("Le motif a changé. Relancez l’inspection.", code="review_context_conflict")
    if type(panel) is not int or not 1 <= panel <= len(report["panels"]):
        raise InputError("Panneau inconnu.")
    geometry = wkt.loads((folder / f"panel-{panel:02d}.wkt").read_text())
    return {
        "schema_version": 1,
        "kind": "LaserInspection",
        "revision": revision["id"],
        "panel": panel,
        "panel_mm": [prepared.settings.panel_width_mm, prepared.settings.panel_height_mm],
        **inspect(geometry, prepared.settings, prepared.rules),
        "authorizes_export": False,
    }
