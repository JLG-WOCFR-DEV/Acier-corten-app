"""Core spatial primitives, parallel buffers, morphological openings cache, and panel splitting.

Extracted from ``geometry.py`` (Roadmap L2 / R4) with zero behaviour change.
"""

import os
import threading
from concurrent.futures import Future, ThreadPoolExecutor

import numpy as np
import shapely
from shapely import STRtree, affinity
from shapely.geometry import GeometryCollection, LinearRing, MultiPolygon, Polygon, box
from shapely.ops import polygonize, unary_union

from .model import InputError


def polygons(geometry):
    if isinstance(geometry, Polygon):
        return [] if geometry.is_empty else [geometry]
    if isinstance(geometry, MultiPolygon):
        if geometry.is_empty:
            return []
        parts = shapely.get_parts(geometry)
        return parts[~shapely.is_empty(parts)].tolist()
    if isinstance(geometry, GeometryCollection):
        if geometry.is_empty:
            return []
        parts = shapely.get_parts(geometry)
        out = []
        for p in parts:
            t = p.geom_type
            if t == "Polygon":
                if not p.is_empty:
                    out.append(p)
            elif t in ("MultiPolygon", "GeometryCollection"):
                out.extend(polygons(p))
        return out
    return []


def _groups(pairs, count):
    """Connected groups of `count` items linked by `pairs` (i, j), each listed in index order, by first member."""
    parent = list(range(count))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, j in pairs:
        parent[root(int(i))] = root(int(j))
    grouped = {}
    for i in range(count):
        grouped.setdefault(root(i), []).append(i)
    return list(grouped.values())


# GEOS releases the GIL: independent buffers run side by side in threads.
WORKERS = min(8, os.cpu_count() or 1)


def _buffers(geometries, distance):
    """Geometry.buffer(distance) of each geometry (16 segments per quarter circle, not shapely.buffer's 8), in threads."""
    geometries = np.asarray(geometries, dtype=object)
    if len(geometries) < 2:
        return shapely.buffer(geometries, distance, quad_segs=16)
    chunks = np.array_split(geometries, min(len(geometries), 4 * WORKERS))
    with ThreadPoolExecutor(WORKERS) as pool:
        return np.concatenate(list(pool.map(lambda chunk: shapely.buffer(chunk, distance, quad_segs=16), chunks)))


def _reduced_precision(geometries):
    """True when one result has every coordinate on a 10⁻ᵏ mm grid: GEOS's fallback after a robustness failure."""
    xy, owner = shapely.get_coordinates(geometries, return_index=True)
    for k in range(12, -1, -1):
        scale = 10.0**k
        off = np.floor(xy * scale + 0.5) / scale != xy
        if np.any(np.bincount(owner, off.any(axis=1), len(geometries)) == 0):
            return True
    return False


def dilate(geometry, radius):
    """Polygons of geometry.buffer(radius), the same vertex for vertex, without one buffer of the whole.

    Components further apart than 2 × radius stay apart once dilated: each group of
    components that may meet is buffered on its own, and the results are already
    disjoint, so nothing is merged. Only their order differs from GEOS's."""
    parts = np.array(polygons(geometry), dtype=object)
    if not len(parts):
        return []
    reach = 2 * radius * 1.01
    x0, y0, x1, y1 = shapely.bounds(parts).T
    i, j = STRtree(parts).query(shapely.box(x0 - reach, y0 - reach, x1 + reach, y1 + reach))
    i, j = i[i < j], j[i < j]
    # The larger of each pair is prepared, so a frame with thousands of vertices is indexed once.
    sizes = shapely.get_num_coordinates(parts)
    larger = sizes[i] >= sizes[j]
    shapely.prepare(parts)
    near = shapely.dwithin(parts[np.where(larger, i, j)], parts[np.where(larger, j, i)], reach)
    groups = [
        parts[g[0]] if len(g) == 1 else MultiPolygon(list(parts[g]))
        for g in _groups(zip(i[near], j[near]), len(parts))
    ]
    dilated = _buffers(groups, radius)
    if _reduced_precision(dilated):
        # GEOS retried a group on a coarser grid; the whole buffer would have been retried on its own grid.
        return polygons(geometry.buffer(radius))
    return [p for g in dilated for p in polygons(g)]


class Openings:
    """Erosions and morphological openings of one geometry, each radius computed once.

    `prefetch` starts a radius in a background thread: GEOS releases the GIL, so a
    long erosion runs while the rest of the analysis goes on."""

    def __init__(self, geometry):
        self.geometry = geometry
        shapely.prepare(geometry)
        self._lock = threading.Lock()
        self._results = {}
        self._hole_trees = None

    def hole_indexes(self, parts):
        """Per-part (holes, STRtree(holes)) computed once and reused by _thin_metal and _long_bridges."""
        if self._hole_trees is None:
            indexed = []
            for part in parts:
                holes = [Polygon(r) for r in part.interiors]
                indexed.append((holes, STRtree(holes) if holes else None))
            self._hole_trees = indexed
        return self._hole_trees

    def _once(self, key, compute):
        with self._lock:
            future, owner = self._results.get(key), False
            if future is None:
                future = self._results[key] = Future()
                owner = True
        if owner:
            try:
                future.set_result(compute())
            except BaseException as error:
                future.set_exception(error)
        return future.result()

    def core(self, radius):
        """geometry.buffer(-radius)."""
        return self._once(("core", radius), lambda: self.geometry.buffer(-radius))

    def opened(self, radius):
        """Polygons of geometry.buffer(-radius).buffer(radius), see dilate."""
        return self._once(("opened", radius), lambda: dilate(self.core(radius), radius))

    def prefetch(self, radius):
        threading.Thread(target=self.opened, args=(radius,), daemon=True).start()


def _steady(parts, openings, radius):
    """The same metal, at 10⁻⁵ mm when GEOS cannot erode it at full precision.

    An outline written with nine decimals, as every applied correction is, can defeat the noding of GEOS: it answers
    on its own grid, and the opening leaves films of a few hundredths of a millimetre along sound edges. Each film
    long enough was reported as a tongue too thin to cut, and hid the real ones it touched."""
    if not _reduced_precision([openings.core(radius)]):
        return parts, openings
    rounded = shapely.transform(openings.geometry, lambda xy: np.round(xy, 5))
    again = polygons(rounded)
    if not rounded.is_valid or len(again) != len(parts):
        return parts, openings
    steady = Openings(rounded)
    return (parts, openings) if _reduced_precision([steady.core(radius)]) else (again, steady)


def rings_to_region(rings, rule="evenodd"):
    """Contours simples non tangents. Refus des doublons et croisements."""
    if rule not in ("evenodd", "nonzero"):
        raise InputError(f"Règle de remplissage inconnue : {rule}")
    shells = []
    signs = []
    refused = None
    for coords in rings:
        if len(coords) < 4 or coords[0] != coords[-1]:
            refused = InputError("Contour ouvert ou dégénéré.")
            break
        p = Polygon(coords)
        if not p.is_valid or p.area <= 1e-10:
            refused = InputError("Contour auto-intersecté ou de surface nulle.")
            break
        shells.append(p)
        signs.append(1 if LinearRing(coords).is_ccw else -1)
    # Same first refusal as a pairwise scan in input order, without comparing
    # every pair: only boundaries that actually meet are examined.
    boundaries = [p.boundary for p in shells]
    contacts = STRtree(boundaries).query(boundaries, predicate="intersects") if shells else np.empty((2, 0))
    pairs = sorted((int(i), int(j)) for i, j in contacts.T if j < i)
    if pairs:
        i, j = pairs[0]
        if shells[i].equals(shells[j]):
            raise InputError("Contour dupliqué.")
        raise InputError("Contours croisés ou tangents ; correction explicite nécessaire.")
    if refused:
        raise refused
    if not shells:
        return Polygon()
    cells = list(polygonize(unary_union(boundaries)))
    samples = [cell.representative_point() for cell in cells]
    within = STRtree(shells).query(samples, predicate="within")
    inside = [[] for _ in cells]
    for cell, shell in within.T:
        inside[cell].append(int(shell))
    kept = []
    for cell, members in zip(cells, inside):
        selected = len(members) % 2 if rule == "evenodd" else sum(signs[i] for i in members)
        if selected:
            kept.append(cell)
    return unary_union(kept) if kept else Polygon()


def surfaces(geometry):
    """A clip flush with a cutout also returns the shared edge: keep the metal, drop lines and points."""
    return geometry if isinstance(geometry, (Polygon, MultiPolygon)) else MultiPolygon(polygons(geometry))


def split_panels(geometry, settings):
    result = []
    for i in range(settings.panels):
        x = i * (settings.panel_width_mm + settings.gap_mm)
        window = box(x, 0, x + settings.panel_width_mm, settings.panel_height_mm)
        cut = surfaces(geometry.intersection(window))
        result.append(affinity.translate(cut, xoff=-x))
    return result


def finding(code, severity, message, position=None, **evidence):
    out = dict(code=code, severity=severity, message=message, evidence=evidence)
    if position is not None:
        out["position_mm"] = list(position)
    return out
