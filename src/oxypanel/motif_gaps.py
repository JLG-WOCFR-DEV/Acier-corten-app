"""Écarts d'un motif vectoriel, mesurés une fois dans les unités de sa source.

Le cadrage applique une échelle uniforme et une translation (`import_framing.mapping`) :
sur la plaque, l'écart entre deux découpes vaut l'écart source multiplié par l'échelle,
et l'écart d'une découpe au bord de la plaque se lit sur sa boîte englobante. L'interface
peut donc reclasser les ponts pendant le placement sans recalculer de distance.

`table` mesure ; `estimate` applique un cadrage à la table. C'est une estimation des
constats CLOSE_CUTS et SMALL_CUTOUT seulement : languettes, ponts longs, planéité et
morceaux détachés restent à `geometry.analyze`, qui garde le verdict.
"""

import math

import numpy as np
import shapely
from shapely import STRtree
from shapely.geometry import Polygon

from .geometry import polygons
from .model import InputError

MAX_PAIRS = 200_000
MOTIFS = ("metal", "cut")


def _cutouts(geometry, motif):
    """Découpes du motif, la pièce de métal qui porte chacune, son contour extérieur, le
    nombre d'îlots et le nombre de morceaux de métal du motif entier sur sa plaque.

    Motif « cut » : chaque forme est une découpe dans la plaque pleine ; le bord est la
    plaque, connue seulement au cadrage. Motif « metal » : les découpes sont les
    évidements de chaque pièce, dont le contour extérieur fait partie du bord."""
    parts = polygons(geometry)
    if motif == "cut":
        islands = sum(len(p.interiors) for p in parts)
        return [Polygon(p.exterior) for p in parts], [0] * len(parts), None, islands, 1 + islands
    shapes, part, outlines = [], [], []
    for index, piece in enumerate(parts):
        for ring in piece.interiors:
            shapes.append(Polygon(ring))
            part.append(index)
            outlines.append(piece.exterior)
    return shapes, part, outlines, 0, len(parts)


def _bounded_reach(reach, bounds, count, max_pairs):
    """Portée réduite quand la densité annonce bien plus de paires que le plafond.

    Sans cela, une portée de l'ordre du motif énumère toutes les paires (22 millions
    pour 6 669 découpes) avant de pouvoir en garder max_pairs."""
    if count < 2:
        return reach
    area = bounds[:, 2].max() - bounds[:, 0].min(), bounds[:, 3].max() - bounds[:, 1].min()
    size = float(np.mean(np.maximum(bounds[:, 2] - bounds[:, 0], bounds[:, 3] - bounds[:, 1])))
    surface = max(area[0] * area[1], size * size, 1e-300)
    # Paires attendues à densité uniforme : n² · π · (portée + taille)² / (2 · surface).
    limit = math.sqrt(4 * max_pairs * 2 * surface / (math.pi * count * count)) - size
    return reach if limit >= reach else max(limit, 0.0)


def table(geometry, motif, reach, max_pairs=MAX_PAIRS):
    """Table des écarts d'un motif lu dans la boîte de sa source.

    `reach` (unités de la source) borne les paires gardées ; la portée effective, rendue
    dans `reach`, est plus courte si le plafond `max_pairs` est atteint : toute paire
    plus serrée que `reach` est dans la table."""
    if motif not in MOTIFS:
        raise InputError("Rôle du motif inconnu.", code="schema")
    if isinstance(reach, bool) or not isinstance(reach, (int, float)) or not math.isfinite(reach) or reach <= 0:
        raise InputError("Portée des écarts invalide.", code="schema")
    shapes, part, outlines, islands, pieces = _cutouts(geometry, motif)
    count = len(shapes)
    result = {
        "motif": motif,
        "requested_reach": reach,
        "reach": reach,
        "truncated": False,
        "islands": islands,
        # Plus d'un morceau : du métal détaché, que l'analyse refusera (DISCONNECTED_METAL).
        "pieces": pieces,
        "cutouts": {"count": count, "bounds": [], "part": part, "width": [], "outline_gap": None, "outline_point": None},
        "pairs": {"count": 0, "first": [], "second": [], "gap": [], "point": []},
    }
    if not count:
        return result
    holes = np.array(shapes, dtype=object)
    rings = shapely.get_exterior_ring(holes)
    bounds = shapely.bounds(holes)
    cutouts = result["cutouts"]
    cutouts["bounds"] = bounds.ravel().tolist()
    # Diamètre du plus grand cercle inscrit : sous l'ouverture minimale, l'érosion de
    # SMALL_CUTOUT ne laisse rien.
    cutouts["width"] = (2 * shapely.length(shapely.maximum_inscribed_circle(holes))).tolist()
    if outlines is not None:
        edges = np.array(outlines, dtype=object)
        cutouts["outline_gap"] = shapely.distance(rings, edges).tolist()
        ends = shapely.get_coordinates(shapely.shortest_line(rings, edges)).reshape(-1, 2, 2)
        cutouts["outline_point"] = ((ends[:, 0] + ends[:, 1]) / 2).ravel().tolist()
    effective = _bounded_reach(reach, bounds, count, max_pairs)
    if effective <= 0:
        result.update(reach=0.0, truncated=True)
        return result
    first, second = STRtree(rings).query(rings, predicate="dwithin", distance=effective)
    groups = np.asarray(part)
    keep = (first < second) & (groups[first] == groups[second])
    first, second = first[keep], second[keep]
    gaps = shapely.distance(rings[first], rings[second])
    order = np.lexsort((second, first, gaps))
    if len(order) > max_pairs:
        # La table reste complète sous la portée rendue : on coupe juste avant un écart
        # distinct, jamais au milieu d'écarts égaux.
        cut = float(gaps[order[max_pairs]])
        order = order[gaps[order] < cut]
        effective = cut
    first, second, gaps = first[order], second[order], gaps[order]
    ends = shapely.get_coordinates(shapely.shortest_line(rings[first], rings[second])).reshape(-1, 2, 2)
    result.update(reach=float(effective), truncated=effective < reach)
    result["pairs"] = {
        "count": len(order),
        "first": first.tolist(),
        "second": second.tolist(),
        "gap": gaps.tolist(),
        "point": ((ends[:, 0] + ends[:, 1]) / 2).ravel().tolist(),
    }
    return result


def estimate(gaps, scale, offset, settings, bridge_mm, border_mm, hole_mm=None):
    """Écarts sous les seuils pour un cadrage (`source_matrix` = [scale, 0, 0, scale, *offset]).

    Référence de ce que l'interface calcule pendant le placement, et miroir de
    `geometry._close_cuts` : une paire de découpes compte une fois, le bord une fois par
    découpe. Une découpe coupée par le bord d'un panneau se fond dans ce bord ; l'écart
    d'une voisine au bord est alors estimé par défaut (jamais plus large que le vrai),
    car la partie la plus proche de la découpe coupée peut être hors de la plaque.

    Positions en mm dans le repère de chaque panneau, comme les constats de l'analyse."""
    cutouts, pairs = gaps["cutouts"], gaps["pairs"]
    count = cutouts["count"]
    dx, dy = offset
    box = np.asarray(cutouts["bounds"], dtype=float).reshape(-1, 4) * scale + [dx, dy, dx, dy]
    step = settings.panel_width_mm + settings.gap_mm
    height = settings.panel_height_mm
    home = np.full(count, -1)  # panneau qui contient toute la découpe
    edge = np.full(count, math.inf)  # écart au bord de ce panneau
    spot = np.zeros((count, 2))
    clipped = [set() for _ in range(count)]  # panneaux dont le bord coupe la découpe
    for panel in range(settings.panels):
        left, right = panel * step, panel * step + settings.panel_width_mm
        sides = np.stack([box[:, 0] - left, right - box[:, 2], box[:, 1], height - box[:, 3]], axis=1)
        inside = (sides > 0).all(axis=1)
        touches = ~inside & (box[:, 2] >= left) & (box[:, 0] <= right) & (box[:, 3] >= 0) & (box[:, 1] <= height)
        for k in np.flatnonzero(touches):
            clipped[k].add(panel)
        nearest = sides.argmin(axis=1)
        middle = np.stack([(box[:, 0] + box[:, 2]) / 2 - left, (box[:, 1] + box[:, 3]) / 2], axis=1)
        for k in np.flatnonzero(inside):
            home[k], edge[k] = panel, sides[k, nearest[k]]
            half = edge[k] / 2
            x0, y0, x1, y1 = box[k] - [left, 0, left, 0]
            spot[k] = [(x0 - half, middle[k, 1]), (x1 + half, middle[k, 1]), (middle[k, 0], y0 - half), (middle[k, 0], y1 + half)][nearest[k]]
    if cutouts["outline_gap"] is not None:
        outline = np.asarray(cutouts["outline_gap"], dtype=float) * scale
        points = np.asarray(cutouts["outline_point"], dtype=float).reshape(-1, 2) * scale + [dx, dy]
        for k in np.flatnonzero((home >= 0) & (outline < edge)):
            edge[k], spot[k] = outline[k], points[k] - [home[k] * step, 0]
    between = []
    pair_points = np.asarray(pairs["point"], dtype=float).reshape(-1, 2) * scale + [dx, dy]
    for i, j, gap, point in zip(pairs["first"], pairs["second"], pairs["gap"], pair_points):
        gap *= scale
        if home[i] >= 0 and home[i] == home[j]:
            if gap < bridge_mm:
                between.append({"cutouts": [i, j], "panel": int(home[i]), "gap_mm": gap,
                                "position_mm": (point - [home[i] * step, 0]).tolist()})
            continue
        for inner, other in ((i, j), (j, i)):
            if home[inner] >= 0 and home[inner] in clipped[other] and gap < edge[inner]:
                edge[inner], spot[inner] = gap, point - [home[inner] * step, 0]
    border = [{"cutout": int(k), "panel": int(home[k]), "gap_mm": float(edge[k]), "position_mm": spot[k].tolist()}
              for k in np.flatnonzero((home >= 0) & (edge < border_mm))]
    small = []
    if hole_mm is not None:
        width = np.asarray(cutouts["width"], dtype=float) * scale
        small = [{"cutout": int(k), "panel": int(home[k]), "width_mm": float(width[k])}
                 for k in np.flatnonzero((home >= 0) & (width < hole_mm))]
    return {
        "inside": int((home >= 0).sum()),
        "clipped": sum(1 for panels in clipped if panels),
        "outside": int(sum(1 for k in range(count) if home[k] < 0 and not clipped[k])),
        # Comparer dans les unités de la source, comme pour la portée demandée par l'interface.
        "covered": 0 < scale < math.inf and gaps["reach"] >= max(bridge_mm, border_mm) / scale,
        "between": between,
        "border": border,
        "small": small,
    }


def project_table(root, motif, reach):
    """Table des écarts de la source d'un projet ; lecture seule.

    Une image n'a pas de géométrie avant sa vectorisation, qui dépend du cadrage :
    la table n'existe que pour une source SVG."""
    from . import projects
    from .cutting_workflow import project_rules
    from .mechanical_case import strict
    from .model import Settings
    from .source_import import metadata
    from .svg import read_svg

    root, project = projects.load(root)
    source = projects.local_file(root, project["source"]["path"])
    info = metadata(source)
    head = {"schema_version": 1, "kind": "MotifGaps", "source_sha256": project["source"]["sha256"]}
    if motif not in MOTIFS:
        raise InputError("Rôle du motif inconnu.", code="schema")
    if info.get("status") != "known" or info.get("format") != "svg" or not info.get("viewport"):
        return {**head, "status": "unavailable", "reason": "vector_source_required"}
    settings = strict(Settings, project["settings"])
    _, _, width, height = info["viewport"]
    # Tolérance d'aplatissement de la plaque, ramenée aux unités de la source à l'échelle
    # du motif entier sur la plaque (placement, zoom 1).
    fit = min(settings.width_mm / width, settings.panel_height_mm / height)
    geometry = read_svg(source, width, height, settings.tolerance_mm / fit)
    # Les seuils que l'analyse appliquera : ils ne dépendent pas du cadrage.
    rules = project_rules(root, settings)
    applied = {"bridge_mm": rules["bridges"], "border_mm": rules["borders"], "hole_mm": rules["holes"]}
    thresholds = {key: rule["threshold_mm"] for key, rule in applied.items()}
    thresholds["provisional"] = any(rule["status"] != "confirmed" for rule in applied.values())
    return {**head, "status": "available", "source_box": [width, height], "tolerance": settings.tolerance_mm / fit,
            "thresholds": thresholds, **table(geometry, motif, reach)}
