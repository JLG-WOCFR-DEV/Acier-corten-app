from collections import OrderedDict
import copy
from dataclasses import asdict
import hashlib
import json
import math
import threading

import numpy as np
import shapely
from shapely import STRtree
from shapely.geometry import LineString, LinearRing, MultiPolygon, Polygon, box  # noqa: F401
from shapely.ops import nearest_points, unary_union

from .geometry_ops import (  # noqa: F401
    WORKERS,
    Openings,
    _buffers,
    _groups,
    _reduced_precision,
    _steady,
    dilate,
    finding,
    polygons,
    rings_to_region,
    split_panels,
    surfaces,
)
from .geometry_rules import (  # noqa: F401
    DEFAULT_SHEET_FORMATS,
    LONG_BRIDGE_FACTOR,
    LONG_BRIDGE_LENGTH_MM,
    PROCESS_ALIASES,
    SHEET_MARGIN_MM,
    SOURCE_PHRASES,
    STRICTEST_PROCESS,
    THICKNESS_FACTORS,
    _cites,
    _declared,
    _opening_rules,
    _process,
    _profile_rule,
    _rule,
    _sheet_use,
    analysis_rules,
    sheet_fit,
)
from .model import InputError


def _length(polygon):
    """Plus grand côté du rectangle englobant minimal : longueur d'une zone mince."""
    # GEOS rotating-calipers can emit numpy FP warnings on parallel
    # rectangle edges; validate the returned coordinates explicitly.
    with np.errstate(divide="ignore", invalid="ignore"):
        envelope = polygon.minimum_rotated_rectangle
    if not isinstance(envelope, Polygon):
        return envelope.length
    rect = list(envelope.exterior.coords)
    if not all(math.isfinite(v) for xy in rect for v in xy):
        raise InputError("Enveloppe de zone mince non calculable.")
    return max(math.dist(rect[k], rect[k+1]) for k in range(min(4, len(rect)-1)))


def _disjoint_union(shapes, disjoint=False):
    """unary_union(shapes), without overlaying shapes known (`disjoint`) or found not to overlap.

    Interiors that do not overlap (shared points allowed) already form a valid MultiPolygon. A shape
    strictly inside another adds nothing to the union and is left out first."""
    if not disjoint and len(shapes) > 1:
        i, j = STRtree(shapes).query(shapes, predicate="contains_properly")
        inner = set(j[i != j].tolist())
        shapes = [shape for k, shape in enumerate(shapes) if k not in inner]
        i, j = STRtree(shapes).query(shapes, predicate="contains")
        disjoint = not np.any(i != j)
    return MultiPolygon(shapes) if disjoint else unary_union(shapes)


def _metal_residue(parts, opened, valid=False, *, openings=None):
    """Métal absent de l'ouverture morphologique (ses polygones `opened`), calculé contour par contour.

    Équivaut à geometry.difference(ouverture) sans superposer deux
    polygones à des milliers de trous : chaque trou de l'ouverture n'est
    comparé qu'aux trous du métal qu'il recouvre. Les trous d'une géométrie
    `valid` sont disjoints : ils ne sont pas réunis.
    """
    owners = STRtree(parts).query([o.representative_point() for o in opened], predicate="intersects") if opened else np.empty((2, 0))
    owned, seen = [[] for _ in parts], set()
    for o, p in owners.T:
        if o not in seen:
            seen.add(o)
            owned[p].append(opened[o])
    hole_indexes = openings.hole_indexes(parts) if openings is not None else [([Polygon(r) for r in part.interiors], None) for part in parts]
    pieces = []
    for part, mine, (holes, tree) in zip(parts, owned, hole_indexes):
        if holes and tree is None:
            tree = STRtree(holes)

        def minus_holes(region, enclosed=False):
            near = tree.query(region, predicate="intersects") if holes else []
            # Autour d'une seule ouverture convexe, le métal n'a que des angles
            # rentrants : l'ouverture ne laisse que des éclats d'arrondi.
            if enclosed and len(near) == 1 and _convex(holes[near[0]]):
                return Polygon()
            return region.difference(_disjoint_union([holes[i] for i in near], valid)) if len(near) else region

        # Composantes disjointes de l'ouverture : leurs contours extérieurs ne se chevauchent que par emboîtement.
        shells = [Polygon(o.exterior) for o in mine]
        nested = []
        if len(shells) > 1:
            outer, inner = STRtree(shells).query(shells, predicate="contains")
            nested = [shells[k] for k in np.unique(inner[outer != inner])]
        filled = _disjoint_union(shells)
        pieces.append(minus_holes(Polygon(part.exterior).difference(filled)))
        nested_tree = STRtree(nested) if nested else None
        for o in mine:
            for r in o.interiors:
                region = Polygon(r)
                residue = minus_holes(region, True)
                if nested_tree is not None and not residue.is_empty:
                    islands = nested_tree.query(region, predicate="covers")
                    if len(islands):
                        residue = residue.difference(_disjoint_union([nested[k] for k in islands]))
                pieces.append(residue)
    # Morceaux disjoints : chaque composante du reliquat tient dans un seul.
    return pieces


def _thin_zones(pieces, radius, admit=None, keep_short=False):
    """Zones plus fines que 2 × radius, par ouverture morphologique.

    Un coin convexe ordinaire laisse un reliquat plus court que 2 × radius ;
    les appelants ne retiennent que les zones allongées (languette, pointe)
    ou celles qui relient deux lobes (col). `admit` écarte une composante
    avant le nettoyage, coûteux sur un grand réseau de ponts.
    """
    eps = radius / 20
    min_area = eps * eps
    candidates = [c for piece in pieces for c in polygons(piece)]
    if not candidates:
        return [], eps
    arr = np.asarray(candidates, dtype=object)
    kept = arr[shapely.area(arr) >= min_area].tolist()
    zones = []
    for component in kept:
        if admit and not admit(component, eps):
            continue
        # Retire les éclats dus à l'approximation polygonale des arcs.
        cleaned = polygons(component.buffer(-eps).buffer(eps))
        if not cleaned and keep_short:
            cleaned = [component]
        zones.extend((zone, _length(zone)) for zone in cleaned)
    return zones, eps


def _close_cuts(part, bridge, border):
    """Écarts entre contours d'une même pièce, candidats trouvés par STRtree.

    Une paire de découpes ne compte qu'une fois ; le bord extérieur est à part.
    Renvoie (libellé, règle, écart, milieu de l'écart)."""
    rings = [LinearRing(r) for r in part.interiors]
    if not rings:
        return []
    tree = STRtree(rings)
    near = {}
    for i in tree.query(part.exterior, predicate="dwithin", distance=border["threshold_mm"]):
        near.setdefault(int(i), []).append((part.exterior, "bord extérieur", border))
    pairs = tree.query(rings, predicate="dwithin", distance=bridge["threshold_mm"])
    for i, j in sorted((int(i), int(j)) for i, j in pairs.T if i < j):
        near.setdefault(i, []).append((rings[j], "autre découpe", bridge))
    candidates = [(i, *entry) for i in sorted(near) for entry in near[i]]
    # Distances et plus courts segments de toutes les paires d'un coup, comme distance et nearest_points.
    mine = np.array([rings[i] for i, *_ in candidates], dtype=object)
    other = np.array([boundary for _, boundary, _, _ in candidates], dtype=object)
    gaps = shapely.distance(mine, other)
    close = gaps < np.array([rule["threshold_mm"] for *_, rule in candidates]) - 1e-9
    ends = shapely.get_coordinates(shapely.shortest_line(mine[close], other[close])).reshape(-1, 2, 2)
    middles = ((ends[:, 0] + ends[:, 1]) / 2).tolist()
    kept = [(label, rule, d) for (_, _, label, rule), d, keep in zip(candidates, gaps.tolist(), close) if keep]
    return [(label, rule, d, tuple(middle)) for (label, rule, d), middle in zip(kept, middles)]


# Au-delà, les zones les moins serrées d'un même code sont résumées en un constat.
MAX_FINDINGS_PER_CODE = 200
GAP_PHRASES = {"autre découpe": "entre découpes", "bord extérieur": "avec le bord extérieur"}


def _bounds(points):
    xy = np.asarray(points)
    return [float(v) for v in (*xy.min(axis=0), *xy.max(axis=0))]


def _close_cut_findings(gaps):
    """Un constat par zone, pas par paire.

    Les écarts de même nature distants de moins de deux fois le seuil sont fusionnés
    de proche en proche ; le constat porte leur nombre, le plus serré (sa position) et
    leur emprise. Un écart isolé garde son constat d'origine. Au-delà de
    MAX_FINDINGS_PER_CODE zones, les moins serrées sont résumées par CLOSE_CUTS_MORE."""
    zones = []
    for label in GAP_PHRASES:
        members = [k for k, gap in enumerate(gaps) if gap[0] == label]
        if not members:
            continue
        points = shapely.points([gaps[k][3] for k in members])
        near = STRtree(points).query(points, predicate="dwithin", distance=2 * gaps[members[0]][1]["threshold_mm"])
        zones.extend([members[i] for i in group] for group in _groups(near.T, len(members)))
    tightest = {id(zone): min(zone, key=lambda k: gaps[k][2]) for zone in zones}
    ranked = sorted(zones, key=lambda zone: gaps[tightest[id(zone)]][2])
    kept, rest = ranked[:MAX_FINDINGS_PER_CODE], ranked[MAX_FINDINGS_PER_CODE:]
    out = []
    for zone in sorted(kept, key=lambda zone: zone[0]):
        label, rule, d, position = gaps[tightest[id(zone)]]
        if len(zone) == 1:
            out.append(finding("CLOSE_CUTS", "warning",
                f"Découpe proche d'un {label} : seuil {SOURCE_PHRASES[rule['source']]} dépassé.",
                position, measured_gap_mm=d, **_cites(rule)))
            continue
        widest = max(gaps[k][2] for k in zone)
        out.append(finding("CLOSE_CUTS", "warning",
            f"{len(zone)} écarts {GAP_PHRASES[label]} sous le seuil {SOURCE_PHRASES[rule['source']]} dans cette zone.",
            position, measured_gap_mm=d, count=len(zone), min_gap_mm=d, max_gap_mm=widest, **_cites(rule)))
        out[-1]["cluster_bounds_mm"] = _bounds([gaps[k][3] for k in zone])
    if rest:
        members = [k for zone in rest for k in zone]
        label, rule, d, _ = gaps[min(members, key=lambda k: gaps[k][2])]
        out.append(finding("CLOSE_CUTS_MORE", "warning",
            f"{len(members)} autres écarts du même type, dans {len(rest)} zones moins serrées.",
            count=len(members), zones=len(rest), min_gap_mm=d, max_gap_mm=max(gaps[k][2] for k in members),
            **_cites(rule)))
        out[-1]["cluster_bounds_mm"] = _bounds([gaps[k][3] for k in members])
    return out


def _convex(polygon):
    return polygon.convex_hull.area - polygon.area <= 1e-9 * polygon.area


def inscribed_circles(holes):
    """Centre et rayon du plus grand cercle inscrit dans chaque ouverture, à une tolérance commune."""
    shapes = np.asarray(holes, dtype=object)
    x0, y0, x1, y1 = shapely.bounds(shapes).T
    tolerance = max(0.01, float(np.min(np.minimum(x1 - x0, y1 - y0))) / 200)
    lines = shapely.maximum_inscribed_circle(shapes, tolerance=tolerance)
    return shapely.get_coordinates(shapely.get_point(lines, 0)), shapely.length(lines), tolerance


def _declared_opening_findings(holes, rules):
    """Ajours trop petits pour l'amorçage ou fentes trop étroites, selon ce que l'atelier a déclaré."""
    centres, radii, tolerance = inscribed_circles(holes)
    lead_in, slots = rules.get("lead_in"), rules.get("slots")
    out = []
    for k in np.argsort(radii, kind="stable"):
        radius, centre = float(radii[k]), centres[k].tolist()
        if lead_in and radius < lead_in["threshold_mm"] - tolerance:
            out.append(finding("LEAD_IN_CLEARANCE", "warning",
                "Ajour trop petit pour le dégagement d'amorçage déclaré par l'atelier.",
                centre, clearance_mm=radius, **_cites(lead_in)))
        if slots and 2 * radius < slots["threshold_mm"] - 2 * tolerance and _length(holes[k]) >= 6 * radius:
            out.append(finding("NARROW_SLOT", "warning",
                "Fente plus étroite que la largeur déclarée par l'atelier.",
                centre, inscribed_width_mm=2 * radius, length_mm=_length(holes[k]), **_cites(slots)))
    return out[:MAX_FINDINGS_PER_CODE]


def _blunt_convex(polygon, minimum_angle_deg=60):
    """Ouverture convexe sans angle aigu : ni col ni pointe possible."""
    if not _convex(polygon):
        return False
    xy = np.asarray(polygon.exterior.coords)[:-1]
    before, after = np.roll(xy, 1, axis=0) - xy, np.roll(xy, -1, axis=0) - xy
    cosine = (before * after).sum(axis=1) / (np.linalg.norm(before, axis=1) * np.linalg.norm(after, axis=1))
    return bool(np.all(cosine <= math.cos(math.radians(minimum_angle_deg))))


def _blunt_convex_all(holes, minimum_angle_deg=60):
    """_blunt_convex de chaque ouverture, en une passe sur tous les sommets."""
    holes = np.asarray(holes, dtype=object)
    area = shapely.area(holes)
    convex = shapely.area(shapely.convex_hull(holes)) - area <= 1e-9 * area
    xy, ring = shapely.get_coordinates(shapely.get_exterior_ring(holes), return_index=True)
    # Sans le point de fermeture ; voisins pris en boucle sur chaque contour, comme np.roll.
    closing = np.r_[ring[1:] != ring[:-1], True]
    xy, ring = xy[~closing], ring[~closing]
    _, first, count = np.unique(ring, return_index=True, return_counts=True)
    start, size = np.repeat(first, count), np.repeat(count, count)
    position = np.arange(len(xy)) - start
    before = xy[start + (position - 1) % size] - xy
    after = xy[start + (position + 1) % size] - xy
    with np.errstate(divide="ignore", invalid="ignore"):
        cosine = (before * after).sum(axis=1) / (np.linalg.norm(before, axis=1) * np.linalg.norm(after, axis=1))
    sharp = np.bincount(ring, ~(cosine <= math.cos(math.radians(minimum_angle_deg))), len(holes)) > 0
    return convex & ~sharp


_CUTOUT_CACHE_SIZE = 512
_cutout_cache = OrderedDict()
_cutout_cache_lock = threading.Lock()


def _cutout_cache_key(hole, rule):
    return (
        shapely.to_wkb(hole, byte_order=1, include_srid=False),
        rule["threshold_mm"],
        rule["source"],
        rule["status"],
        rule.get("rule_reference"),
        rule.get("rule_date"),
    )


def _all_cutout_findings(holes, rule):
    """_cutout_findings de chaque ouverture, dans l'ordre. Les érosions sont calculées ensemble ;
    une ouverture convexe émoussée qui garde un seul lobe n'a pas de constat.

    C3 : chaque ouverture strictement identique (même WKB et mêmes paramètres de règle)
    réutilise ses constats exacts depuis le cache borné, sans changer l'ordre ni les valeurs."""
    if not holes:
        return []
    keys = [_cutout_cache_key(hole, rule) for hole in holes]
    cached_by_idx = {}
    missed_indices = []
    with _cutout_cache_lock:
        for idx, key in enumerate(keys):
            hit = _cutout_cache.get(key)
            if hit is not None:
                _cutout_cache.move_to_end(key)
                cached_by_idx[idx] = copy.deepcopy(hit)
            else:
                missed_indices.append(idx)

    if missed_indices:
        missed_holes = [holes[idx] for idx in missed_indices]
        cores = _buffers(missed_holes, -rule["threshold_mm"] / 2)
        plain = ~shapely.is_empty(cores) & (shapely.get_num_geometries(cores) == 1) & _blunt_convex_all(missed_holes)
        computed = {}
        for idx, hole, core, skip in zip(missed_indices, missed_holes, cores, plain):
            rows = [] if skip else _cutout_findings(hole, rule, core)
            computed[idx] = rows
            cached_by_idx[idx] = rows
        with _cutout_cache_lock:
            for idx, rows in computed.items():
                key = keys[idx]
                _cutout_cache[key] = copy.deepcopy(rows)
                while len(_cutout_cache) > _CUTOUT_CACHE_SIZE:
                    _cutout_cache.popitem(last=False)

    return [row for idx in range(len(holes)) for row in cached_by_idx[idx]]


def _touching(lobes, zone, reach):
    """Nombre de lobes (préparés) à `reach` au plus de la zone, comme avec `distance() <= reach`."""
    sure = shapely.dwithin(lobes, zone, reach * (1 - 1e-9))
    edge = shapely.dwithin(lobes, zone, reach * (1 + 1e-9)) & ~sure
    return int(sure.sum()) + sum(zone.distance(lobes[i]) <= reach for i in np.flatnonzero(edge))


def _cutout_findings(hole, rule, core=None):
    """Érosion de l'ouverture de la moitié de l'ouverture minimale (`core`, si déjà calculée)."""
    radius = rule["threshold_mm"] / 2
    core = hole.buffer(-radius) if core is None else core
    lobes = polygons(core)
    if not lobes:
        inscribed = shapely.maximum_inscribed_circle(hole, radius / 50).length * 2
        return [finding("SMALL_CUTOUT", "warning", "Ouverture étroite à vérifier avec l'atelier.",
            hole.representative_point().coords[0], inscribed_width_mm=inscribed, **_cites(rule))]
    if len(lobes) == 1 and _blunt_convex(hole):
        return []
    necks, tips = [], []
    zones, eps = _thin_zones([hole.difference(core.buffer(radius))], radius)
    reach = 1.1 * radius + eps
    # Des centaines de zones face à des lobes de milliers de points : les lobes préparés tranchent
    # presque tout, la distance exacte ne sert qu'à la limite même du seuil.
    if len(lobes) > 1:
        shapely.prepare(lobes)
    for zone, length in zones:
        if len(lobes) > 1 and _touching(lobes, zone, reach) >= 2:
            necks.append(zone.representative_point().coords[0])
        elif length >= 3 * radius:
            # Plus strict que pour le métal (angle < 29° environ au lieu de 39°) :
            # une pointe d'ouverture s'émousse sous le trait sans fragiliser la pièce.
            tips.append(finding("CUTOUT_TIP", "warning",
                "Pointe d'ouverture plus fine que l'ouverture minimale : découpe incomplète possible.",
                zone.representative_point().coords[0], length_mm=length,
                mean_width_mm=zone.area/length, **_cites(rule)))
    if len(lobes) > 1 and not necks:
        # Col trop court pour laisser un reliquat : on le situe entre les deux plus grands lobes.
        a, b = nearest_points(*sorted(lobes, key=lambda lobe: -lobe.area)[:2])
        necks.append(((a.x+b.x)/2, (a.y+b.y)/2))
    return [finding("CUTOUT_NECK", "warning", "Ouverture resserrée par un col plus étroit que l'ouverture minimale.",
                    position, components_after=len(lobes), **_cites(rule)) for position in necks] + tips


def _neck_section(zone, segments, tree, metal, radius):
    """Shortest interior chord between opposing boundary segments near the neck."""
    local = [segments[k] for k in tree.query(zone, predicate="dwithin", distance=radius)]
    candidates = []
    i, j = STRtree(local).query(local, predicate="dwithin", distance=2 * radius)
    for first, second in zip(i[i < j], j[i < j]):
        a, b = local[first], local[second]
        if a.intersects(b):
            continue
        va = np.subtract(a.coords[-1], a.coords[0]) / a.length
        vb = np.subtract(b.coords[-1], b.coords[0]) / b.length
        if va @ vb > -0.7:
            continue
        chord = shapely.shortest_line(a, b)
        if va @ vb < -0.999999999:
            # Parallel banks have a continuum of minima. Use the middle of their overlap.
            lo, hi = sorted(np.subtract(pt, a.coords[0]) @ va for pt in b.coords)
            lo, hi = max(lo, 0), min(hi, a.length)
            if hi <= lo:
                continue
            chord = shapely.shortest_line(a.interpolate((lo + hi) / 2), b)
        width = chord.length
        if width < 1e-8:
            continue
        direction = np.subtract(chord.coords[-1], chord.coords[0]) / width
        if max(abs(direction @ va), abs(direction @ vb)) > 0.35:
            continue
        mid = chord.interpolate(0.5, normalized=True)
        if zone.distance(mid) <= radius and metal.contains(mid) and metal.covers(chord):
            candidates.append((width, mid.distance(zone.centroid), mid.coords[0]))
    if candidates:
        width, _, position = min(candidates)
        return position, width
    return None


def _thin_metal(parts, openings, rule, valid=False):
    """Languettes, porte-à-faux et pointes : métal plus fin que le pont minimal.

    Une zone mince bordée par deux contours distincts est un pont entre
    découpes, déjà signalé par CLOSE_CUTS.
    """
    rings = [LinearRing(r) for p in parts for r in [p.exterior, *p.interiors]]
    tree = STRtree(rings)

    def touched_ring(zone, eps):
        shapely.prepare(zone)
        x0, y0, x1, y1 = zone.bounds
        found = None
        for i in tree.query(box(x0 - 2*eps, y0 - 2*eps, x1 + 2*eps, y1 + 2*eps)):
            if shapely.dwithin(zone, rings[i], 2 * eps):
                if found is not None:
                    return -1
                found = int(i)
        return found

    def single_contour(zone, eps):
        return touched_ring(zone, eps) != -1

    def ring_edges(index):
        if index not in edge_indexes:
            vertices = list(rings[index].coords)
            segs = [LineString((v, w)) for v, w in zip(vertices, vertices[1:]) if v != w]
            edge_indexes[index] = (segs, STRtree(segs))
        return edge_indexes[index]

    radius = rule["threshold_mm"] / 2
    lobes = openings.opened(radius)
    tree_lobes = STRtree(lobes) if len(lobes) > 1 else None
    zones, eps = _thin_zones(
        _metal_residue(parts, lobes, valid, openings=openings), radius, single_contour, keep_short=tree_lobes is not None
    )
    edge_indexes = {}
    out = []
    for zone, length in zones:
        ring_idx = touched_ring(zone, eps)
        if ring_idx == -1:
            continue
        near = tree_lobes.query(zone, predicate="dwithin", distance=2 * eps) if tree_lobes is not None else []
        if len(near) >= 2:
            if ring_idx is not None:
                segs, seg_tree = ring_edges(ring_idx)
                section = _neck_section(zone, segs, seg_tree, openings.geometry, radius)
            else:
                section = None
            position = zone.representative_point().coords[0]
            evidence = {"length_mm": length, "mean_width_mm": zone.area / length, "slenderness": length**2 / zone.area}
            if section:
                position, width = section
                if width >= 2 * radius - 1e-8:
                    continue
                evidence["measured_width_mm"] = width
            out.append(finding("THIN_METAL", "warning", "Col de métal à examiner entre deux zones de métal.",
                               position, **evidence, **_cites(rule)))
            continue
        if length < 2 * radius:
            continue
        width = zone.area / length
        out.append(finding("THIN_METAL", "warning",
            "Zone de métal plus fine que le pont minimal (languette, pointe ou porte-à-faux) : risque de pliage.",
            zone.representative_point().coords[0], length_mm=length, mean_width_mm=width,
            slenderness=length / width if width else None, **_cites(rule)))
    # Short notches can disappear when two independent eroded lobes expand again.
    # Test a real cut through their shared neighbourhood before attributing a width.
    cores = polygons(openings.core(radius))
    if len(cores) > len(parts):
        left, right = STRtree(cores).query(cores, predicate="dwithin", distance=3*radius + eps)
        for a, b in zip(left[left < right], right[left < right]):
            gap = shapely.shortest_line(cores[a], cores[b])
            centre = gap.interpolate(0.5, normalized=True)
            nearby = tree.query(centre, predicate="dwithin", distance=2*radius)
            if len(nearby) != 1:
                continue
            _, edges = ring_edges(int(nearby[0]))
            segments = edges.geometries[sorted(edges.query(centre, predicate="dwithin", distance=2*radius))]
            # If this metal path between cores survives the cut, the cores remain connected.
            direct_path = openings.geometry.covers(gap)
            slit_radius = max(1e-7, radius*1e-7)
            chords = []
            for idx, edge in enumerate(segments):
                for other in segments[idx+1:]:
                    if edge.intersects(other):
                        continue
                    chord = shapely.shortest_line(edge, other)
                    if 1e-8 < chord.length < 2*radius - 1e-8 and openings.geometry.covers(chord):
                        chords.append(chord)
            for chord in sorted(chords, key=lambda c: (c.length, c.distance(centre))):
                if direct_path and chord.distance(gap) > slit_radius:
                    continue
                mid = chord.interpolate(0.5, normalized=True)
                if not openings.geometry.contains(mid):
                    continue
                core_a, core_b = cores[a].representative_point(), cores[b].representative_point()
                pieces = polygons(openings.geometry.difference(chord.buffer(max(1e-7, radius*1e-7))))
                if any(part.contains(core_a) and part.contains(core_b) for part in pieces):
                    continue
                existing = next((f for f in out if math.dist(f["position_mm"], mid.coords[0]) <= 2*radius), None)
                if existing is None:
                    out.append(finding("THIN_METAL", "warning", "Col de métal mesuré entre deux zones de métal.",
                                       mid.coords[0], measured_width_mm=chord.length, **_cites(rule)))
                elif existing["evidence"].get("measured_width_mm", math.inf) > chord.length + 1e-8:
                    existing.update(position_mm=list(mid.coords[0]))
                    existing["evidence"]["measured_width_mm"] = chord.length
                break
    return out


def _long_bridges(parts, openings, bridge, rule, valid=False):
    """Ponts entre deux contours, au moins aussi larges que le pont minimal mais plus fins
    que le seuil des ponts longs, sur plus de `rule["length_mm"]`.

    Les ponts plus fins que le minimum relèvent déjà de CLOSE_CUTS ; une zone tenue par
    un seul contour (languette, pointe) relève de THIN_METAL.

    Un pont plus long que `rule["length_mm"]` longe ses deux contours : seuls comptent ceux
    dont l'encombrement atteint cette longueur, moins un seuil à chaque bout. Les petits trous
    d'un motif dense n'en sont pas ; sans deux tels contours, ni ouverture ni nettoyage du
    réseau de ponts courts qu'ils dessinent, le plus coûteux de l'analyse (bilan du 28/10, B2)."""
    rings = [LinearRing(r) for p in parts for r in [p.exterior, *p.interiors]]
    x0, y0, x1, y1 = shapely.bounds(rings).T if rings else np.empty((4, 0))
    reach = rule["length_mm"] - 2 * rule["threshold_mm"]
    rings = [ring for ring, diagonal in zip(rings, np.hypot(x1 - x0, y1 - y0)) if diagonal >= reach]
    if len(rings) < 2:
        return []
    tree = STRtree(rings)

    def two_contours(zone, eps):
        shapely.prepare(zone)
        x0, y0, x1, y1 = zone.bounds
        touching = 0
        for i in tree.query(box(x0 - 2*eps, y0 - 2*eps, x1 + 2*eps, y1 + 2*eps)):
            touching += shapely.dwithin(zone, rings[i], 2 * eps)
            if touching >= 2:
                return True
        return False

    radius = rule["threshold_mm"] / 2
    zones, _ = _thin_zones(
        _metal_residue(parts, openings.opened(radius), valid, openings=openings), radius, two_contours
    )
    out = []
    for zone, length in zones:
        width = zone.area / length if length else 0
        # A mean width beyond the long-bridge threshold is a network of short bridges, not one long bridge.
        if length <= rule["length_mm"] or not bridge["threshold_mm"] <= width < rule["threshold_mm"]:
            continue
        threshold = f"{rule['threshold_mm']:.1f}".replace(".", ",").removesuffix(",0")
        out.append(finding("LONG_BRIDGE", "warning",
            f"Pont long : sur plus de {rule['length_mm']:.0f} mm, il demande {threshold} mm "
            "de large pour ne pas vibrer ni se voiler à la découpe.",
            zone.representative_point().coords[0], length_mm=length, mean_width_mm=width,
            minimum_length_mm=rule["length_mm"], **_cites(rule)))
    return out


# Analyses déjà faites dans ce processus, au plus CACHE_SIZE, la plus ancienne consultée sortant la première.
CACHE_SIZE = 16
_analyses = OrderedDict()
_analyses_lock = threading.Lock()
_cache_hits = 0
_cache_misses = 0
_cache_seen_keys = set()


# A pixel is at most this large on a traced panel; ten steps cannot come from a drawn corner or two.
STEP_LIMIT_MM = 3.0
MIN_STEPS = 10


def _stepped_contours(parts):
    """The staircase an image leaves when its pixels are followed: short horizontal and vertical edges
    turning left, right, left. A drawn motif has corners, never such a run of tiny alternating ones."""
    count, lengths, position = 0, [], None
    for part in parts:
        for ring in (part.exterior, *part.interiors):
            points = np.asarray(ring.coords)
            dx, dy = np.diff(points[:, :2], axis=0).T
            if len(dx) < 8:
                continue
            length = np.hypot(dx, dy)
            short = (np.minimum(np.abs(dx), np.abs(dy)) <= 1e-6) & (length <= STEP_LIMIT_MM)
            upright = np.abs(dx) <= 1e-6
            corner = short & np.roll(short, -1) & (upright != np.roll(upright, -1))
            turn = np.sign(dx * np.roll(dy, -1) - dy * np.roll(dx, -1)) * corner
            steps = np.flatnonzero((turn != 0) & (np.roll(turn, -1) == -turn) & (np.roll(turn, -2) == turn))
            if not len(steps):
                continue
            count += len(steps)
            lengths.append(length[steps])
            position = position or [float(v) for v in points[steps[0]][:2]]
    if count < MIN_STEPS:
        return []
    size = float(np.median(np.concatenate(lengths)))
    return [finding("STEPPED_CONTOUR", "warning",
        "Contour en marches d'escalier : le tracé suit les pixels d'une image et la découpe les suivrait aussi. "
        "Réimportez l'image d'origine, ou lissez le contour dans votre logiciel de dessin.",
        position, steps=count, step_mm=size, rule_source="default", rule_status="provisional")]


def analysis_cache_stats():
    """Return process-wide hit/miss/distinct-key counters for the 16-entry geometry analysis cache."""
    with _analyses_lock:
        return {
            "capacity": CACHE_SIZE,
            "entries": len(_analyses),
            "hits": _cache_hits,
            "misses": _cache_misses,
            "distinct_keys": len(_cache_seen_keys),
        }


def reset_analysis_cache():
    """Clear cached analyses and reset hit/miss/distinct-key counters (tests and diagnostics)."""
    global _cache_hits, _cache_misses
    with _analyses_lock:
        _analyses.clear()
        _cache_hits = 0
        _cache_misses = 0
        _cache_seen_keys.clear()
    with _cutout_cache_lock:
        _cutout_cache.clear()


def fingerprint(geometry, settings, rules, material=None, *, scope=None):
    """Empreinte d'une analyse : WKB de la géométrie, réglages, seuils (matière et site compris), matière et portée."""
    digest = hashlib.sha256(shapely.to_wkb(geometry, byte_order=1, include_srid=False))
    material = material.to_dict() if hasattr(material, "to_dict") else material
    digest.update(
        json.dumps(
            {"settings": asdict(settings), "rules": rules, "material": material, **({"scope": scope} if scope is not None else {})},
            sort_keys=True,
        ).encode()
    )
    return digest.hexdigest()


def metal_signature(geometry):
    return hashlib.sha256(shapely.normalize(geometry).wkb).hexdigest()


def analyze(geometry, settings, rules=None, material=None, *, scope=None, force_recalculate=False):
    """Constats et métriques d'un panneau. La matière vient de `material`, sinon des seuils
    (`rules["material"]`), sinon des défauts provisoires des indicateurs de tenue.

    Une analyse déjà faite dans ce processus avec la même empreinte est rendue sans
    recalcul ; chaque appel reçoit sa propre copie, que l'appelant peut compléter."""
    global _cache_hits, _cache_misses
    rules = rules or analysis_rules(settings)
    if "stock_geometry" in rules:
        signature = metal_signature(geometry)
        bindings = rules["stock_geometry"]
        rules = {**rules, "stock_options": [{**r, "availability": "quote"} if r["availability"] == "confirmed" and signature not in bindings.get(r["reference"], []) else r
                                             for r in rules.get("stock_options", [])]}
    key = fingerprint(geometry, settings, rules, material, scope=scope)
    cached = None
    if not force_recalculate:
        with _analyses_lock:
            cached = _analyses.get(key)
            if cached is not None:
                _analyses.move_to_end(key)
                _cache_hits += 1
    if cached is not None:
        return copy.deepcopy(cached)
    result = _analyze(geometry, settings, rules, material)
    if not force_recalculate:
        # A copy: the result holds the caller's rules, and callers add their own findings.
        with _analyses_lock:
            _cache_misses += 1
            _cache_seen_keys.add(key)
            _analyses[key] = copy.deepcopy(result)
            while len(_analyses) > CACHE_SIZE:
                _analyses.popitem(last=False)
    return result


def _analyze(geometry, settings, rules, material):
    from .flatness import DEFAULTS, flatness
    from .occlusion import occlusion
    if material is None:
        material = rules.get("material")
    bridge, cutout, border = rules["bridges"], rules["holes"], rules["borders"]
    parts = polygons(geometry)
    # The cantilever opening, often the longest step, runs meanwhile; same radius, same opening.
    openings = Openings(geometry)
    if parts:
        openings.prefetch(DEFAULTS["cantilever_width_mm"] / 2)
    findings = []
    if not parts:
        findings.append(finding("EMPTY", "error", "Aucun métal dans ce panneau."))
    valid = geometry.is_valid
    if not valid:
        findings.append(finding("INVALID", "error", "Géométrie non valide."))
    if len(parts) > 1:
        for p in sorted(parts, key=lambda p: p.area)[:-1]:
            findings.append(finding("DISCONNECTED_METAL", "error",
                "Morceau de métal détaché : il ne fait pas partie d'une pièce continue.",
                p.representative_point().coords[0], area_mm2=p.area))
    if "stock_options" in rules and not any(r["availability"] == "confirmed" for r in rules["stock_options"]):
        findings.append(finding("STOCK_TO_CONFIRM", "warning",
            "Disponibilité à confirmer pour cette nuance, épaisseur, format utile et procédé.",
            profile_revision=rules["stock_revision"], thickness_mm=settings.thickness_mm,
            rule_source="workshop_profile", rule_status="provisional"))
    if rules["cut_density"].get("outside_domain"):
        findings.append(finding("CUT_DENSITY_OUTSIDE_DOMAIN","warning",
            "La limite thermique de l’atelier ne couvre pas cette nuance, cette épaisseur, ce procédé ou cette fenêtre. Le risque de voile reste à confirmer.",
            rule_source="default",rule_status="provisional"))
    if rules.get("workshop_conflict"):
        findings.append(finding("WORKSHOP_CONFLICT", "warning",
            "Le procédé ou le fournisseur du brief diffère du profil chargé. Règles du brief à confirmer avec l’atelier."))
    thickness = rules["thicknesses"]
    if thickness and not thickness["minimum_mm"] <= settings.thickness_mm <= thickness["maximum_mm"]:
        findings.append(finding("THICKNESS_OUTSIDE_PROFILE", "warning",
            "Épaisseur du projet hors de la plage d'épaisseurs du profil atelier.",
            thickness_mm=settings.thickness_mm, minimum_mm=thickness["minimum_mm"],
            maximum_mm=thickness["maximum_mm"], rule_source=thickness["source"], rule_status=thickness["status"]))
    # First: these steps cause part of the findings below, and a new trace lifts them together.
    findings.extend(_stepped_contours(parts))
    # Distances entre contours distincts : vrais espacements géométriques ;
    # les cols internes d'un même contour relèvent de l'érosion ci-dessous.
    cutouts = [Polygon(r) for p in parts for r in p.interiors]
    findings.extend(_close_cut_findings([gap for p in parts for gap in _close_cuts(p, bridge, border)]))
    findings.extend(_all_cutout_findings(cutouts, cutout))
    if cutouts and ("lead_in" in rules or "slots" in rules):
        findings.extend(_declared_opening_findings(cutouts, rules))
    # Érosion = indicateur de fragilité, pas une mesure FEM,
    # ni un certificat de largeur minimale de tous les ligaments.
    radius = bridge["threshold_mm"]/2
    erosion = openings.core(radius)
    eroded_parts = polygons(erosion)
    if (parts and len(eroded_parts) > len(parts)
            and len(polygons(openings.core(max(0, radius-1e-6)))) > len(parts)):
        findings.append(finding("EROSION_DISCONNECTION", "warning",
            "L'érosion du métal sépare la pièce : pont étroit possible. Analyse heuristique.",
            radius_mm=radius, components_after=len(eroded_parts), **_cites(bridge)))
    if parts and erosion.is_empty:
        findings.append(finding("EROSION_COLLAPSE", "warning", "Toute la pièce disparaît sous l'érosion de contrôle.",
            radius_mm=radius, **_cites(bridge)))
    if parts:
        findings.extend(_thin_metal(*_steady(parts, openings, radius), bridge, valid))
    # Analyses enregistrées avant cette règle : leurs seuils n'ont pas de ponts longs.
    if parts and "long_bridges" in rules:
        findings.extend(_long_bridges(parts, openings, bridge, rules["long_bridges"], valid))
    if parts:
        from .oxymax_public import findings as published_findings
        findings.extend(published_findings(rules.get("published_capacity"), settings.panel_width_mm,
                                           settings.panel_height_mm, settings.thickness_mm, finding))
    sheets = rules.get("sheet_formats")
    if parts and sheets and sheet_fit(settings.panel_width_mm, settings.panel_height_mm, sheets) is None:
        largest = max(sheets["formats"], key=lambda f: f["width_mm"] * f["height_mm"])
        findings.append(finding("SHEET_FORMAT", "warning",
            "Panneau plus grand que les formats de tôle " + ("du profil atelier." if sheets["source"] == "workshop_profile"
                                                             else "courants (liste provisoire)."),
            width_mm=settings.panel_width_mm, height_mm=settings.panel_height_mm,
            largest_sheet_mm=[largest["width_mm"], largest["height_mm"]], margin_mm=sheets["margin_mm"],
            rule_source=sheets["source"], rule_status=sheets["status"]))
    # Planéité et rigidité : indicateurs rapides, voir flatness.py.
    flat, flat_findings = (flatness(geometry, settings, thin_metal_mm=bridge["threshold_mm"], material=material,
                                    site=rules.get("site"), cut_density=rules.get("cut_density"), openings=openings,
                                    open_area=rules.get("open_area"), handling=rules.get("handling"),
                                    corner_placement=rules.get("corner_placement"))
                           if parts else (None, []))
    findings.extend(flat_findings)
    if rules.get("image_reading"):
        from .image_reading import doubt_message
        findings.append(finding("IMAGE_READING", "warning", doubt_message(rules["image_reading"]),
                                **rules["image_reading"]))
    # Une seule densité, donc un seul chiffre de masse, pour le rapport et les indicateurs.
    density_kg_m3 = flat["density_kg_m3"] if flat else settings.density_kg_m3
    area = geometry.area
    gross = settings.panel_width_mm * settings.panel_height_mm
    center = list(geometry.centroid.coords[0]) if area else None
    keys = ("bridges", "holes", "borders")
    # A confirmed profile stays confirmed when k × thickness governs; only the factor is provisional,
    # unless the profile declares and confirms its own factors.
    profile = all(rules[k]["absolute_source"] == "workshop_profile" and rules[k].get("absolute_status", rules[k]["status"]) == "confirmed"
                  for k in keys)
    confirmed = profile and all(rules[k]["source"] == "workshop_profile" and rules[k]["status"] == "confirmed"
                                for k in keys)
    profile_with_factors = profile and not confirmed
    result = {
        "geometry_status": "rejected" if any(f["severity"] == "error" for f in findings)
            else "review_required" if findings else "checked_in_supported_scope",
        "manufacturing_status": "not_evaluated_supplier_profile_unconfirmed",
        "mechanical_status": "not_evaluated",
        "metrics": {"metal_area_mm2": area, "open_area_percent": 100*(1-area/gross),
            "mass_kg": area * settings.thickness_mm * density_kg_m3 * 1e-9,
            "centroid_mm": center, "cut_length_mm": geometry.boundary.length,
            "metal_components": len(parts), "holes": len(cutouts),
            "closed_cut_contours": len(parts)+len(cutouts), "flatness": flat,
            "occlusion": occlusion(geometry, settings.panel_width_mm, settings.panel_height_mm, settings.thickness_mm)},
        "rules": rules,
        "findings": findings,
        "limitations": ["Seuils du profil atelier confirmé, sans accord de fabrication." if confirmed
                else "Seuils du profil atelier confirmé ; facteurs d'épaisseur provisoires, à confirmer par Oxymax."
                if profile_with_factors else "Seuils de démonstration non approuvés par Oxymax.",
            "Les distances entre contours et l'érosion ne détectent pas toutes les faiblesses mécaniques.",
            "Masse hors cadre, retours, poteaux et fixations.",
            "Flèche et contrainte au vent : poutre entre appuis linéaires, sans effet de plaque ni fatigue ; "
            "à confirmer par un calcul pour le site."
            + (f" Site et pose : {flat['site_text']}." if flat else "")
            + (f" Limite élastique : {flat['yield_source_text']}." if flat else ""),
            "Nombre de contours distinct du nombre réel d'amorçages choisi par la FAO."]}
    pixel_mm = rules.get("source_mm_per_pixel")
    if pixel_mm:
        for item in findings:
            evidence = item["evidence"]
            width = evidence.get("measured_width_mm", evidence.get("measured_gap_mm"))
            if width is None and item["code"] in {"DISCONNECTED_METAL", "EROSION_DISCONNECTION", "THIN_METAL"}:
                # No local chord for this finding. Express only the inspection threshold in pixels.
                width = bridge["threshold_mm"]
                key = "bridge_threshold_px"
            else:
                key = "measured_metal_px"
            if width is not None and width / pixel_mm < 4:
                evidence.update(source_mm_per_pixel=pixel_mm, **{key: width / pixel_mm})
                item["message"] += " Vérifier le raccord sur la photo originale ou sur le DXF avant toute retouche (repère de lecture : quatre pixels)."
    # Verdict par critère ; à recalculer par verdict.attach quand un appelant ajoute des constats.
    from .verdict import attach
    return attach(result, (settings.panel_width_mm, settings.panel_height_mm))
