import math
import ezdxf
import numpy as np
import shapely
from ezdxf import path as dxfpath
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


def read_dxf(path, height_mm, tolerance_mm=0.15):
    doc = ezdxf.readfile(path)
    if doc.units != 4:
        raise InputError("DXF : unités millimètres explicites requises ($INSUNITS=4).")
    audit = doc.audit()
    if audit.errors or audit.fixes:
        raise InputError("DXF : anomalies ou réparations détectées par l'audit ; vérifier dans la CAO.")
    rings = []
    for entity in doc.modelspace():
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
        points = (_circle_points(entity,tolerance_mm/4) if kind == "CIRCLE" else
            [(p.x,p.y) for p in dxfpath.make_path(entity).flattening(distance=tolerance_mm/4,segments=8)])
        if not all(math.isfinite(x) and math.isfinite(y) for x,y in points):
            raise InputError("DXF : coordonnée non finie.")
        if points and points[-1] != points[0]:
            points.append(points[0])
        rings.append(points)
    if not rings:
        raise InputError("DXF sans contour de découpe.")
    geometry = rings_to_region(rings,"evenodd")
    return affinity.affine_transform(geometry,[1,0,0,-1,0,height_mm])


def _circle(a, b, c):
    """Centre and radius through three points, or None when they are aligned."""
    (ax, ay), (bx, by), (cx, cy) = a, b, c
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return None
    ux = ((ax*ax + ay*ay) * (by - cy) + (bx*bx + by*by) * (cy - ay) + (cx*cx + cy*cy) * (ay - by)) / d
    uy = ((ax*ax + ay*ay) * (cx - bx) + (bx*bx + by*by) * (ax - cx) + (cx*cx + cy*cy) * (bx - ax)) / d
    return ux, uy, math.hypot(ax - ux, ay - uy)


def _arc(points, tolerance):
    """(centre, radius, sweep) when every vertex lies within `tolerance` of one
    circular arc of less than a half turn, and no chord strays more than twice
    that from it, else None. With the reread flattened at a quarter of the export
    tolerance and `tolerance` a quarter too, the reread stays within 3/4 of it."""
    circle = _circle(points[0], points[len(points) // 2], points[-1])
    if circle is None:
        return None
    ux, uy, radius = circle
    xy = np.asarray(points)
    if np.max(np.abs(np.hypot(xy[:, 0] - ux, xy[:, 1] - uy) - radius)) > tolerance:
        return None
    chords = np.hypot(*np.diff(xy, axis=0).T)
    if np.max(chords) ** 2 / (8 * radius) > 2 * tolerance:
        return None
    angles = np.unwrap(np.arctan2(xy[:, 1] - uy, xy[:, 0] - ux))
    steps = np.diff(angles)
    if not (np.all(steps > 0) or np.all(steps < 0)):
        return None
    sweep = float(angles[-1] - angles[0])
    return (ux, uy), radius, sweep if abs(sweep) < math.pi else None


def _bulged(ring, tolerance):
    """Polyline vertices (x, y, bulge): runs of at least three segments on one arc become one bulge."""
    pts = list(ring.coords)[:-1]
    n = len(pts)
    # Start on the sharpest corner, so the closing point never splits an arc.
    xy = np.asarray(pts)
    before, after = xy - np.roll(xy, 1, axis=0), np.roll(xy, -1, axis=0) - xy
    turn = np.abs(np.arctan2(before[:, 0] * after[:, 1] - before[:, 1] * after[:, 0], (before * after).sum(axis=1)))
    first = int(np.argmax(turn))
    pts = pts[first:] + pts[:first] + [pts[first]]
    out, i = [], 0
    while i < n:
        def fits(j):
            found = _arc(pts[i:j + 1], tolerance)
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
            sweep = _arc(pts[i:low + 1], tolerance)[2]
            out.append((pts[i][0], pts[i][1], math.tan(sweep / 4)))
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
    ux, uy, radius = found
    if np.max(np.abs(np.hypot(xy[:, 0] - ux, xy[:, 1] - uy) - radius)) > 2 * tolerance:
        return None
    middles = (xy + np.roll(xy, -1, axis=0)) / 2
    if radius - np.min(np.hypot(middles[:, 0] - ux, middles[:, 1] - uy)) > 4 * tolerance:
        return None
    return (ux, uy), radius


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
                entity = space.add_lwpolyline(_bulged(ring, arc_tolerance_mm), format="xyb", close=True,
                                              dxfattribs={"layer": layer})
                # An arc may bulge across a narrow neighbour: such a contour keeps its plain vertices.
                reread = [(q.x, q.y) for q in dxfpath.make_path(entity).flattening(distance=arc_tolerance_mm, segments=8)]
                if len(reread) >= 4 and Polygon(reread).is_valid:
                    continue
                space.delete_entity(entity)
                space.add_lwpolyline(list(ring.coords)[:-1], close=True, dxfattribs={"layer": layer})
            else:
                space.add_lwpolyline(list(ring.coords)[:-1], close=True, dxfattribs={"layer": layer})
    doc.saveas(path)


def dxf_arcs(path):
    """Counts the reviewer can check: native circles, arc segments and plain segments."""
    space = ezdxf.readfile(path).modelspace()
    circles = len(space.query("CIRCLE"))
    arcs = segments = 0
    for entity in space.query("LWPOLYLINE"):
        for *_, bulge in entity.get_points("xyb"):
            arcs += bool(bulge)
            segments += not bulge
    return {"circles": circles, "arc_segments": arcs, "line_segments": segments}


def _rings(geometry):
    return [ring for polygon in polygons(geometry) for ring in (polygon.exterior, *polygon.interiors)]


def _paired_deviation(original, reread):
    """Largest distance between each contour and its pair, milliseconds where the boundaries' distance takes seconds.

    Over a one-to-one pairing of all the contours this bounds the distance between the boundaries from above, whatever
    the pairing: a wrong pair can only reject here, never accept. None when no such pairing is found.
    """
    before, after = np.array(_rings(original), dtype=object), np.array(_rings(reread), dtype=object)
    if not len(before) or len(before) != len(after):
        return None
    pairs = shapely.STRtree(after).nearest(shapely.get_point(before, 0))
    if len(set(pairs.tolist())) != len(after):
        return None
    return float(shapely.hausdorff_distance(before, after[pairs]).max())


def compare(original, reread, tolerance_mm):
    # A true arc can cross a nearby contour on reread: such a file is not faithful and GEOS cannot
    # overlay it, so the area gap is measured on the repaired shape and the comparison fails.
    valid = reread.is_valid
    difference = original.symmetric_difference(reread if valid else make_valid(reread)).area
    # Published as an upper bound of the distance between the boundaries when it passes; the exact distance decides.
    hausdorff = _paired_deviation(original, reread) if valid else None
    if hausdorff is None or hausdorff > tolerance_mm:
        hausdorff = original.boundary.hausdorff_distance(reread.boundary)
    def topology(g):
        return (len(polygons(g)),sum(len(p.interiors) for p in polygons(g)))
    # DXF export is polygonal, so differences should be at serialization precision.
    area_limit = max(1e-7, original.boundary.length*tolerance_mm)
    ok = valid and topology(original) == topology(reread) and hausdorff <= tolerance_mm and difference <= area_limit
    return {"passed":bool(ok),"symmetric_difference_mm2":difference,
        "boundary_deviation_mm":hausdorff,"tolerance_mm":tolerance_mm,
        "topology_before":topology(original),"topology_after":topology(reread)}
