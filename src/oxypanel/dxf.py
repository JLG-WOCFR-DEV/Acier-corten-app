import math
import numpy as np
import shapely
from shapely import affinity, make_valid
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from .geometry import rings_to_region, polygons
from .model import InputError

# Cut first the inner contours, then the outer one, so the piece stays held by
# the sheet until its last cut. Layer names state the role for the CAM operator.
INNER_LAYER, OUTER_LAYER = "DECOUPE_INTERIEURE", "DECOUPE_EXTERIEURE"


def _circle_points(entity, sagitta):
    """Vertices on the circle itself. The Bezier path of ezdxf runs outside it by 0.027 % of the
    radius, 0.08 mm at 300 mm, which the comparison would count against the file."""
    x, y, radius = entity.dxf.center.x, entity.dxf.center.y, entity.dxf.radius
    if not (all(map(math.isfinite, (x, y, radius))) and radius > 0):
        raise InputError("DXF : cercle de centre ou de rayon invalide.")
    count = max(32, math.ceil(math.pi / math.acos(1 - min(sagitta / radius, 1))))
    if count > 100000:
        raise InputError("DXF : cercle trop grand pour cette tolérance.")
    angles = np.arange(count) * (2 * math.pi / count)
    return list(zip((x + radius * np.cos(angles)).tolist(), (y + radius * np.sin(angles)).tolist()))


def _polyline_points(entity, sagitta):
    """Vertices of a closed polyline, its bulges sampled on the arcs themselves for the same reason."""
    vertices = list(entity.get_points("xyb"))
    if not all(math.isfinite(v) for vertex in vertices for v in vertex):
        raise InputError("DXF : coordonnée non finie.")
    points = []
    for (x, y, bulge), (x2, y2, _) in zip(vertices, vertices[1:] + vertices[:1]):
        points.append((x, y))
        chord = math.hypot(x2 - x, y2 - y)
        if not bulge or not chord:
            continue
        # Measured from the chord: the centre of a nearly straight arc is too far away for floats.
        sweep = 4 * math.atan(bulge)
        radius, along = chord / (2 * math.sin(abs(sweep) / 2)), math.atan2(y2 - y, x2 - x) - sweep / 2
        # acos(1 - u) >= sqrt(2 u): never fewer points than the sagitta asks for.
        count = max(8, math.ceil(abs(sweep) / (2 * math.sqrt(2 * min(sagitta / radius, 1)))))
        if count > 100000:
            raise InputError("DXF : arc trop grand pour cette tolérance.")
        for half in (sweep * i / (2 * count) for i in range(1, count)):
            reach = chord * math.sin(half) / math.sin(sweep / 2)
            points.append((x + reach * math.cos(along + half), y + reach * math.sin(along + half)))
    return points


def entity_ring(entity, tolerance_mm):
    """The closed ring one cutting entity describes, or a refusal of what a cutting file must not hold."""
    kind = entity.dxftype()
    if kind not in ("LWPOLYLINE","CIRCLE"):
        raise InputError(f"DXF : entité {kind} non prise en charge. Convertir en polylignes fermées ou cercles.")
    if tuple(entity.dxf.get("extrusion",(0,0,1))) != (0,0,1):
        raise InputError("DXF : normale hors du plan XY non prise en charge.")
    if kind == "LWPOLYLINE":
        if not entity.closed:
            raise InputError("DXF : contour ouvert.")
        if entity.has_width or abs(entity.dxf.elevation) > 1e-9:
            raise InputError("DXF : épaisseur graphique ou élévation non nulle.")
    elif abs(entity.dxf.center.z) > 1e-9:
        raise InputError("DXF : cercle hors du plan XY.")
    # A quarter of the tolerance leaves margin for comparing a reread arc
    # with the polygon it was fitted to.
    points = (_circle_points if kind == "CIRCLE" else _polyline_points)(entity,tolerance_mm/4)
    if not all(math.isfinite(x) and math.isfinite(y) for x,y in points):
        raise InputError("DXF : coordonnée non finie.")
    if points and points[-1] != points[0]:
        points.append(points[0])
    return points


def region(rings):
    return rings_to_region(rings,"evenodd")


def read_dxf(path, height_mm, tolerance_mm=0.15, *, return_arcs=False):
    """Metal region of a DXF, y downward. With return_arcs, also the entity counts of `dxf_arcs`, without a second read."""
    import ezdxf
    doc = ezdxf.readfile(path)
    if doc.units != 4:
        raise InputError("DXF : unités millimètres explicites requises ($INSUNITS=4).")
    audit = doc.audit()
    if audit.errors or audit.fixes:
        raise InputError("DXF : anomalies ou réparations détectées par l'audit ; vérifier dans la CAO.")
    rings = [entity_ring(entity, tolerance_mm) for entity in doc.modelspace()]
    if not rings:
        raise InputError("DXF sans contour de découpe.")
    shape = affinity.affine_transform(region(rings),[1,0,0,-1,0,height_mm])
    return (shape, entity_counts(doc.modelspace())) if return_arcs else shape


def _circle(a, b, c):
    """Centre and radius through three points, or None when they are aligned."""
    (ax, ay), (bx, by), (cx, cy) = a, b, c
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return None
    ux = ((ax*ax + ay*ay) * (by - cy) + (bx*bx + by*by) * (cy - ay) + (cx*cx + cy*cy) * (ay - by)) / d
    uy = ((ax*ax + ay*ay) * (cx - bx) + (bx*bx + by*by) * (ax - cx) + (cx*cx + cy*cy) * (bx - ax)) / d
    return ux, uy, math.hypot(ax - ux, ay - uy)


def _arc(xy, tolerance):
    """(centre, radius, sweep) when every vertex of the array lies within `tolerance` of one
    circular arc of less than a half turn, and no chord strays more than twice
    that from it, else None. With the reread flattened at a quarter of the export
    tolerance and `tolerance` a quarter too, the reread stays within 3/4 of it."""
    circle = _circle(*xy[[0, len(xy) // 2, -1]].tolist())
    if circle is None:
        return None
    ux, uy, radius = circle
    x, y = xy[:, 0], xy[:, 1]
    if np.abs(np.hypot(x - ux, y - uy) - radius).max() > tolerance:
        return None
    if np.hypot(x[1:] - x[:-1], y[1:] - y[:-1]).max() ** 2 / (8 * radius) > 2 * tolerance:
        return None
    angles = np.arctan2(y - uy, x - ux)
    steps = angles[1:] - angles[:-1]
    if np.abs(steps).max() >= math.pi:
        angles = np.unwrap(angles)
        steps = angles[1:] - angles[:-1]
    if not ((steps > 0).all() or (steps < 0).all()):
        return None
    sweep = float(angles[-1] - angles[0])
    return (ux, uy), radius, sweep if abs(sweep) < math.pi else None


def _arc_starts(xy, tolerance):
    """Whether the four vertices from each one may lie on an arc: the first tests of `_arc`, on the whole chain at once.

    Most vertices of a drawn motif start no arc. A hair more tolerant than `_arc`, which decides.
    """
    a, b, c, d = xy[:-3], xy[1:-2], xy[2:-1], xy[3:]
    c, d = c - a, d - a
    turn = 2 * (c[:, 0] * d[:, 1] - c[:, 1] * d[:, 0])
    cc, dd = (c * c).sum(axis=1), (d * d).sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        ux, uy = (d[:, 1] * cc - c[:, 1] * dd) / turn, (c[:, 0] * dd - d[:, 0] * cc) / turn
        radius = np.hypot(ux, uy)
        off = np.abs(np.hypot(b[:, 0] - a[:, 0] - ux, b[:, 1] - a[:, 1] - uy) - radius)
        sides = np.hypot(*np.diff(xy, axis=0).T)
        longest = np.maximum(np.maximum(sides[:-2], sides[1:-1]), sides[2:])
        # Rounding grows with the radius: aligned points, or nearly, are left to `_arc`.
        return ~((off > tolerance * 1.001 + 1e-9 * radius) | (longest ** 2 / (8 * radius) > 2.002 * tolerance))


def _drawn_arcs(xy, tolerance):
    """[(first vertex, segment count, sweep)] of the arcs that a drawing tool cut into equal chords.

    The import cuts an arc into chords up to the export tolerance, four times `tolerance`, too coarse
    for `_arc`. Such a run has a signature that drawn corners lack: at least four segments of one
    length, turning by one small angle, on one circle. Only then is that whole tolerance used.
    """
    n = len(xy)
    edges = np.roll(xy, -1, axis=0) - xy
    lengths, before = np.hypot(edges[:, 0], edges[:, 1]), np.roll(edges, 1, axis=0)
    # turns[i] is the angle at vertex i, between segments i-1 and i.
    turns = np.arctan2(before[:, 0] * edges[:, 1] - before[:, 1] * edges[:, 0], (before * edges).sum(axis=1))

    def alike(a, b, largest=max):
        return abs(a - b) <= 0.1 * largest(abs(a), abs(b))

    def beside(values, shift):
        return alike(values, np.roll(values, shift), np.maximum)
    inside = beside(lengths, 1) & (beside(turns, 1) | beside(turns, -1))
    if inside.all():
        return []
    origin, found, i = int(np.argmin(inside)), [], 0
    lengths, turns = lengths.tolist(), turns.tolist()
    while i + 4 <= n:
        first, count = (origin + i) % n, 1
        turn = turns[(first + 1) % n]
        # Regular shapes up to nine sides, octagons included, turn by at least 40 degrees.
        while 0 < abs(turn) < math.radians(40) and i + count < n:
            k = (first + count) % n
            if not (alike(turns[k], turn) and alike(lengths[k], lengths[first])):
                break
            count += 1
        run = xy[(first + np.arange(count + 1)) % n]
        circle = _circle(tuple(run[0]), tuple(run[count // 2]), tuple(run[-1])) if count >= 4 else None
        if circle is None or not _on_circle(run, circle, tolerance, 4 * tolerance):
            i += 1
            continue
        angles = np.unwrap(np.arctan2(run[:, 1] - circle[1], run[:, 0] - circle[0]))
        # A bulge of at most a half turn: longer runs are written as several arcs.
        pieces = max(1, math.ceil(abs(angles[-1] - angles[0]) / math.pi - 1e-6))
        cuts = [round(count * p / pieces) for p in range(pieces + 1)]
        found += [((first + a) % n, b - a, float(angles[b] - angles[a])) for a, b in zip(cuts, cuts[1:])]
        i += count
    return found


def _on_circle(xy, circle, vertices, chords):
    """Whether an open chain stays near a circle: its vertices, then the middle of its segments."""
    ux, uy, radius = circle
    middles = (xy[:-1] + xy[1:]) / 2
    return (np.max(np.abs(np.hypot(xy[:, 0] - ux, xy[:, 1] - uy) - radius)) <= vertices
            and radius - np.min(np.hypot(middles[:, 0] - ux, middles[:, 1] - uy)) <= chords)


def _bulged(ring, tolerance, drawn=True):
    """Polyline vertices (x, y, bulge): the shorter of the greedy arcs and of the drawn arcs."""
    # Joined arcs may repeat their common point within rounding: a zero side would split the turn.
    pts = [a for a, b in zip(ring.coords, ring.coords[1:]) if math.dist(a, b) > 1e-6]
    n = len(pts)
    # Start on the sharpest corner, so the closing point never splits an arc.
    xy = np.asarray(pts)
    before, after = xy - np.roll(xy, 1, axis=0), np.roll(xy, -1, axis=0) - xy
    turn = np.abs(np.arctan2(before[:, 0] * after[:, 1] - before[:, 1] * after[:, 0], (before * after).sum(axis=1)))
    first = int(np.argmax(turn))
    greedy = _fitted(xy[np.arange(first, first + n + 1) % n], tolerance)
    arcs = _drawn_arcs(xy, tolerance) if drawn else []
    mixed = []
    for (first, count, sweep), (following, *_) in zip(arcs, arcs[1:] + arcs[:1]):
        last = first + count
        mixed.append((*pts[first], math.tan(sweep / 4)))
        mixed += _fitted(xy[np.arange(last, last + (following - last) % n + 1) % n], tolerance)
    return mixed if mixed and len(mixed) < len(greedy) else greedy


def _fitted(xy, tolerance):
    """Greedy arcs along an open chain, without its last point."""
    n, pts = len(xy) - 1, xy.tolist()
    out, i = [], 0
    starts = _arc_starts(xy, tolerance).tolist()
    while i < n:
        if i + 3 > n or not starts[i]:
            out.append((pts[i][0], pts[i][1], 0.0))
            i += 1
            continue

        def fits(j):
            found = _arc(xy[i:j + 1], tolerance)
            return found is not None and found[2] is not None
        best, step = None, 3
        # Gallop then bisect on the run length: validity is monotone in practice.
        while i + step <= n and fits(i + step):
            best, step = i + step, step * 2
        if best is not None:
            low, high = best, min(i + step, n)
            while high - low > 1:
                middle = (low + high) // 2
                if fits(middle):
                    low = middle
                else:
                    high = middle
            if high <= n and fits(high):
                low = high
            sweep = _arc(xy[i:low + 1], tolerance)[2]
            bulge = math.tan(sweep / 4)
            # Points of a straight side are not an arc of astronomical radius: below 1 micrometre, a line.
            straight = abs(bulge) * math.dist(pts[i], pts[low]) / 2 < 1e-3
            out.append((pts[i][0], pts[i][1], 0.0 if straight else bulge))
            i = low
        else:
            out.append((pts[i][0], pts[i][1], 0.0))
            i += 1
    return out


def _full_circle(ring, tolerance):
    """(centre, radius) of the circle through the vertices, else None.

    The SVG import cuts a circle into chords up to the export tolerance, four times `tolerance`:
    the circle through its vertices is then the drawn one, at its true diameter. It is written when
    the whole contour, middle of the chords included, stays within that export tolerance. Vertices
    may stray by half of it: four Bezier curves, the usual circle of drawing software, run outside
    the circle by 0.027 % of its radius. A polygon whose sides stray further keeps its vertices.
    """
    xy = np.asarray(ring.coords)[:-1]
    if len(xy) < 8:
        return None
    a, b, c = xy[0], xy[len(xy) // 3], xy[2 * len(xy) // 3]
    found = _circle(tuple(a), tuple(b), tuple(c))
    if found is None:
        return None
    if not _on_circle(np.vstack([xy, xy[:1]]), found, 2 * tolerance, 4 * tolerance):
        return None
    return found[:2], found[2]


def _cut_order(holes, band=100.0):
    """Inner contours in serpentine bands from the bottom: short, deterministic travels."""
    def key(ring):
        x, y = ring.centroid.x, ring.centroid.y
        row = int(y // band)
        return row, x if row % 2 == 0 else -x
    return sorted(holes, key=key)


def write_dxf(path, geometry, height_mm, arc_tolerance_mm=None):
    """Closed contours in mm, physical lower-left origin.

    Inner contours (clockwise, layer DECOUPE_INTERIEURE) come before the outer
    ones (counter-clockwise, layer DECOUPE_EXTERIEURE). With `arc_tolerance_mm`,
    whole circles become CIRCLE entities and runs of vertices on one arc become
    polyline bulges, never further than that tolerance from the geometry; the
    machine then follows true arcs instead of hundreds of short segments.
    """
    import ezdxf
    doc = ezdxf.new("R2010")
    doc.units = 4
    doc.layers.new(INNER_LAYER, dxfattribs={"color": 1})
    doc.layers.new(OUTER_LAYER, dxfattribs={"color": 5})
    space = doc.modelspace()
    physical = affinity.affine_transform(geometry,[1,0,0,-1,0,height_mm])
    parts = [orient(p, sign=1.0) for p in polygons(physical)]
    holes = _cut_order([ring for p in parts for ring in p.interiors])
    for layer, rings in ((INNER_LAYER, holes), (OUTER_LAYER, [p.exterior for p in parts])):
        for ring in rings:
            if arc_tolerance_mm:
                circle = _full_circle(ring, arc_tolerance_mm)
                if circle:
                    space.add_circle(circle[0], circle[1], dxfattribs={"layer": layer})
                    continue
                # An arc may bulge across a narrow neighbour: such a contour tries finer arcs only, then
                # keeps its plain vertices.
                for drawn in (True, False):
                    entity = space.add_lwpolyline(_bulged(ring, arc_tolerance_mm, drawn), format="xyb", close=True,
                                                  dxfattribs={"layer": layer})
                    reread = _polyline_points(entity, arc_tolerance_mm)
                    if len(reread) >= 4 and Polygon(reread).is_valid:
                        break
                    space.delete_entity(entity)
                else:
                    space.add_lwpolyline(list(ring.coords)[:-1], close=True, dxfattribs={"layer": layer})
            else:
                space.add_lwpolyline(list(ring.coords)[:-1], close=True, dxfattribs={"layer": layer})
    doc.saveas(path)


def dxf_arcs(path):
    """Counts the reviewer can check: native circles, arc segments and plain segments."""
    import ezdxf
    return entity_counts(ezdxf.readfile(path).modelspace())


def entity_counts(space):
    circles = len(space.query("CIRCLE"))
    arcs = segments = 0
    for entity in space.query("LWPOLYLINE"):
        for *_, bulge in entity.get_points("xyb"):
            arcs += bool(bulge)
            segments += not bulge
    return {"circles": circles, "arc_segments": arcs, "line_segments": segments}


def _rings(geometry):
    return [ring for polygon in polygons(geometry) for ring in (polygon.exterior, *polygon.interiors)]


class _Sides:
    """Segments of closed contours as complex numbers, each with the previous and the next one on its contour."""

    def __init__(self, rings):
        points, owners = shapely.get_coordinates(rings, return_index=True)
        self.points = points[:, 0] + 1j * points[:, 1]
        # A contour of n + 1 points, the last repeating the first, has n segments.
        first = np.flatnonzero(np.r_[True, owners[1:] != owners[:-1]])
        last = np.r_[first[1:], len(points)] - 1
        self.index = np.delete(np.arange(len(points)), last)
        self.previous, self.next = np.arange(len(points)) - 1, np.arange(len(points)) + 1
        self.previous[first], self.next[last - 1] = last - 1, first

    def distance(self, points, sides):
        start = self.points[sides]
        along = self.points[sides + 1] - start
        square = (along * along.conj()).real
        position = ((points - start) * along.conj()).real / np.where(square > 0, square, 1)
        return np.abs(points - start - np.clip(position, 0, 1) * along)

    def bound(self, starts, ends, sides):
        """Upper bound of the distance from any point of each chain segment to these contours, near `sides`.

        The distance to one straight side is convex, so the ends of a segment bound it. A segment that passes a corner
        is cut at the projection of that corner, which belongs to both sides.
        """
        along = ends - starts
        square = (along * along.conj()).real
        at_start, at_end = self.distance(starts, sides), self.distance(ends, sides)
        for other, corner in ((self.previous[sides], self.points[sides]), (self.next[sides], self.points[sides + 1])):
            position = ((corner - starts) * along.conj()).real / np.where(square > 0, square, 1)
            gap = np.abs(corner - starts - np.clip(position, 0, 1) * along)
            at_start = np.minimum(at_start, np.maximum(gap, self.distance(starts, other)))
            at_end = np.minimum(at_end, np.maximum(gap, self.distance(ends, other)))
        return np.maximum(at_start, at_end)


def _farthest(chain, target, slack, reached=0.0):
    """Largest distance from any point of `chain`, corners or not, to `target`.

    Returns (reached, bound): the exact value lies between them, `slack` apart at most. Every segment first gets a
    quick bound from the sides around the nearest corners; the exact distance is then sought on the worst ones only,
    cut in two until nothing can exceed what was reached.
    """
    # Loads scipy: on use only, every command starts a process and most of them compare nothing.
    from scipy.spatial import cKDTree
    starts, ends = chain.points[chain.index], chain.points[chain.index + 1]
    corners = cKDTree(np.c_[target.points[target.index].real, target.points[target.index].imag])
    upper = np.full(len(starts), np.inf)
    tree, bound, quick, size = None, 0.0, [0, 0.5], 32
    while True:
        if quick:
            origin = starts + quick.pop(0) * (ends - starts)
            near = target.index[corners.query(np.c_[origin.real, origin.imag])[1]]
            for sides in (near, target.previous[near]):
                upper = np.minimum(upper, target.bound(starts, ends, sides))
        open_ = upper > reached + slack
        bound = max(bound, float(upper.max(initial=0, where=~open_)))
        if not open_.any():
            return reached, bound
        starts, ends, upper = starts[open_], ends[open_], upper[open_]
        first = tree is None
        if first:
            tree = shapely.STRtree(shapely.linestrings(np.stack([
                np.c_[c.real, c.imag] for c in (target.points[target.index], target.points[target.index + 1])], axis=1)))
        order = np.argsort(-upper)
        worst, rest = order[:size], order[size:]
        a, b, was = starts[worst], ends[worst], upper[worst]
        middles = (a + b) / 2

        def exactly(points):
            sides = target.index[tree.nearest(shapely.points(points.real, points.imag))]
            return target.distance(points, sides), sides
        size *= 2
        exact, sides = exactly(middles)
        reached = max(reached, float(exact.max()))
        if first:
            # The largest distance is often at a corner, which the middles only approach.
            reached = max(reached, float(exactly(np.r_[a, b])[0].max()))
        # The distance grows no faster than the path walked, which ends the search whatever the shapes.
        was = np.minimum(was, exact + np.abs(b - a) / 2)
        halves = [(x, y, np.minimum(was, target.bound(x, y, sides))) for x, y in ((a, middles), (middles, b))]
        starts, ends, upper = (np.concatenate((kept[rest], *new)) for kept, new in zip((starts, ends, upper), zip(*halves)))


def _deviation(before, after, tolerance_mm):
    """Distance between two sets of contours, along their segments and both ways, never understated.

    Comparing vertices alone once missed a deep V whose tip came close to the opposite side.
    """
    if not before or not after:
        return math.nan
    before, after = _Sides(before), _Sides(after)
    # The published value exceeds the exact one by 1/200 of the tolerance at most, far less when that would decide.
    for slack in (tolerance_mm / 200, tolerance_mm / 1e5):
        reached, there = _farthest(before, after, slack)
        reached, back = _farthest(after, before, slack, reached)
        bound = max(there, back)
        if not reached <= tolerance_mm < bound:
            break
    return bound


def _paired_difference(before, after):
    """Area between each contour and its pair, or None without a one-to-one pairing.

    A point inside one shape and outside the other is on different sides of at least one contour and its pair, so
    over any such pairing the sum is never below the area between the shapes. It equals it when each contour only
    overlaps its own pair. The overlay of the whole shapes costs several times more on a dense motif.
    """
    if not before or len(before) != len(after):
        return None
    before, after = np.array(before, dtype=object), np.array(after, dtype=object)
    pairs = shapely.STRtree(after).nearest(shapely.get_point(before, 0))
    if len(set(pairs.tolist())) != len(after):
        return None
    return float(shapely.area(shapely.symmetric_difference(shapely.polygons(before), shapely.polygons(after[pairs]))).sum())


def boundary_deviation(original, reread, tolerance_mm):
    """Distance between the boundaries of two shapes, along their segments and both ways, never understated."""
    return _deviation(_rings(original), _rings(reread), tolerance_mm)


def compare(original, reread, tolerance_mm):
    # A true arc can cross a nearby contour on reread: such a file is not faithful and GEOS cannot
    # overlay it, so the area gap is measured on the repaired shape and the comparison fails.
    valid = reread.is_valid
    before, after = _rings(original), _rings(reread)
    deviation = _deviation(before, after, tolerance_mm)
    difference = _paired_difference(before, after) if valid else None
    # Contours this close enclose at most a thin band: a larger sum comes from a wrong pair or overlapping gaps.
    if difference is None or not difference <= max(1e-7, 2 * deviation * original.length):
        difference = original.symmetric_difference(reread if valid else make_valid(reread)).area
    def topology(g):
        return (len(polygons(g)),sum(len(p.interiors) for p in polygons(g)))
    # DXF export is polygonal, so differences should be at serialization precision.
    area_limit = max(1e-7, original.boundary.length*tolerance_mm)
    ok = valid and topology(original) == topology(reread) and deviation <= tolerance_mm and difference <= area_limit
    return {"passed":bool(ok),"symmetric_difference_mm2":difference,
        "boundary_deviation_mm":deviation,"tolerance_mm":tolerance_mm,
        "topology_before":topology(original),"topology_after":topology(reread)}
