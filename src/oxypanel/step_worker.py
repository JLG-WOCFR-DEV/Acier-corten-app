"""Separate Gmsh/OpenCASCADE process: extrude a checked workshop DXF into a STEP solid, then read it back.

The DXF of the applied revision is the only source, so the solid and the cutting file describe the same part:
same true arcs, same orientation, same origin. This module measures; panel_export.py decides.
"""
import argparse
import json
import math
from pathlib import Path
import re

import ezdxf
import numpy as np
from ezdxf import path as dxfpath
from shapely import affinity
from shapely.geometry import MultiPolygon, Point, Polygon

from .dxf import OUTER_LAYER
from .mesh_worker import gmsh

# OpenCASCADE merges points closer than 1e-7 mm; a shorter side would make an invalid edge.
MINIMUM_SIDE_MM = 1e-6
# Files written before 30 December 2026 hold straight sides as arcs of astronomical radius, which
# OpenCASCADE cannot build: an arc rising less than this from its chord is a line.
MINIMUM_RISE_MM = 1e-3


def contours(source, tolerance):
    """One entry per region of metal: its outer contour first, then its holes."""
    outers, holes = [], []
    for entity in ezdxf.readfile(source).modelspace():
        if entity.dxftype() == 'CIRCLE':
            shape = ('circle', (entity.dxf.center.x, entity.dxf.center.y, entity.dxf.radius))
        elif entity.dxftype() == 'LWPOLYLINE' and entity.closed:
            shape = ('polyline', without_tiny_sides([tuple(map(float, v)) for v in entity.get_points('xyb')]))
        else:
            raise ValueError(f'Entité DXF inattendue : {entity.dxftype()}')
        (outers if entity.dxf.layer == OUTER_LAYER else holes).append((shape, entity))
    if len(outers) == 1:
        return [[shape for shape, _ in outers + holes]]

    def flattened(entity):
        return Polygon([(p.x, p.y) for p in dxfpath.make_path(entity).flattening(distance=tolerance / 4, segments=8)])
    regions = [([shape], flattened(entity)) for shape, entity in outers]
    for shape, entity in holes:
        # A point of its edge, not of its inside, where an island may stand.
        edge = Point(flattened(entity).exterior.coords[0])
        inside = [region for region in regions if region[1].contains(edge)]
        if not inside:
            raise ValueError('Ajour hors de tout contour extérieur')
        min(inside, key=lambda region: region[1].area)[0].append(shape)
    return [shapes for shapes, _ in regions]


def without_tiny_sides(vertices):
    kept = []
    for index, vertex in enumerate(vertices):
        following = vertices[(index + 1) % len(vertices)]
        if math.dist(vertex[:2], following[:2]) > MINIMUM_SIDE_MM:
            kept.append(vertex)
    return kept


def curve_loop(shape):
    occ = gmsh.model.occ
    kind, values = shape
    if kind == 'circle':
        x, y, radius = values
        return occ.addCurveLoop([occ.addCircle(x, y, 0, radius)])
    points = [occ.addPoint(x, y, 0) for x, y, _ in values]
    curves, helpers = [], []
    for index, (x0, y0, bulge) in enumerate(values):
        following = (index + 1) % len(values)
        x1, y1, _ = values[following]
        if abs(bulge) * math.dist((x0, y0), (x1, y1)) / 2 >= MINIMUM_RISE_MM:
            # The bulge is the sagitta over half the chord, to the right of the direction of travel.
            middle = occ.addPoint((x0 + x1) / 2 + bulge * (y1 - y0) / 2, (y0 + y1) / 2 - bulge * (x1 - x0) / 2, 0)
            helpers.append((0, middle))
            curves.append(occ.addCircleArc(points[index], middle, points[following], center=False))
        else:
            curves.append(occ.addLine(points[index], points[following]))
    loop = occ.addCurveLoop(curves)
    # Left in the model, these points would be written as loose parts of the assembly.
    occ.remove(helpers)
    return loop


def start():
    gmsh.initialize()
    gmsh.option.setNumber('General.Terminal', 0)
    gmsh.option.setString('Geometry.OCCTargetUnit', 'MM')


def write(source, target, thickness, tolerance, name):
    start()
    try:
        occ = gmsh.model.occ
        for shapes in contours(source, tolerance):
            face = occ.addPlaneSurface([curve_loop(shape) for shape in shapes])
            solid = [tag for tag in occ.extrude([(2, face)], 0, 0, thickness) if tag[0] == 3]
            if len(solid) != 1:
                raise ValueError('Extrusion incomplète')
        occ.synchronize()
        gmsh.write(str(target))
    finally:
        gmsh.finalize()
    label(target, name)


def label(target, name):
    """Replace OpenCASCADE's placeholder names: CAD software shows them in its part tree."""
    if not re.fullmatch(r'[A-Za-z0-9 ._-]+', name):
        raise ValueError('Nom de pièce STEP non pris en charge')
    text = Path(target).read_text(encoding='utf-8')
    text = re.sub(r"'Open CASCADE STEP translator[^']*'", f"'{name}'", text)
    text = text.replace("'Open CASCADE Shape Model'", f"'{name}'", 1)
    text = text.replace("'Open CASCADE Model'", "'Solide de reference pour assemblage. Decoupe : utiliser le DXF.'", 1)
    Path(target).write_text(text, encoding='utf-8')


def sampled(curve, deflection):
    """Points along one curve, ends included, never further than `deflection` from it."""
    (low,), (high,) = gmsh.model.getParametrizationBounds(1, curve)
    count = 1
    if gmsh.model.getType(1, curve) != 'Line':
        curvature = gmsh.model.getCurvature(1, curve, [(low + high) / 2])[0]
        step = 2 * math.acos(max(-1., 1 - deflection * curvature))
        count = max(8, math.ceil(abs(high - low) / step))
    return np.reshape(gmsh.model.getValue(1, curve, np.linspace(low, high, count + 1)), (-1, 3))[:, :2].tolist()


def ring(curves, deflection):
    """Chain the curves of one loop, whatever the direction each was stored in."""
    parts = [sampled(int(curve), deflection) for curve in curves]
    points = parts[0]
    if len(parts) > 1 and min(math.dist(points[0], end) for end in (parts[1][0], parts[1][-1])) < min(
            math.dist(points[-1], end) for end in (parts[1][0], parts[1][-1])):
        points = points[::-1]
    for part in parts[1:]:
        points = points + (part if math.dist(points[-1], part[0]) <= math.dist(points[-1], part[-1]) else part[::-1])[1:]
    if math.dist(points[0], points[-1]) > 1e-3:
        raise ValueError('Contour ouvert dans le STEP relu')
    # Closed on the very first point: a last side of 1e-13 mm can cross its neighbour.
    return points[:-1] + points[:1]


def read(target, thickness, tolerance):
    """Section at the back of the plate and solid measures, from the written file alone."""
    start()
    try:
        occ = gmsh.model.occ
        occ.importShapes(str(target), highestDimOnly=False)
        occ.synchronize()
        solids = gmsh.model.getEntities(3)
        # A point, curve or face that bounds nothing would show up as an extra part.
        loose = sum(not len(gmsh.model.getAdjacencies(*entity)[0])
                    for dimension in range(3) for entity in gmsh.model.getEntities(dimension))
        regions, volume, area = [], 0., 0.
        low, high = math.inf, -math.inf
        for solid in solids:
            volume += occ.getMass(*solid)
            low, high = min(low, occ.getBoundingBox(*solid)[2]), max(high, occ.getBoundingBox(*solid)[5])
        for face in gmsh.model.getEntities(2):
            box = occ.getBoundingBox(*face)
            if abs(box[2]) > 1e-3 or abs(box[5]) > 1e-3:
                continue
            rings = [Polygon(ring(loop, tolerance / 4)) for loop in occ.getCurveLoops(face[1])[1]]
            outer = max(rings, key=lambda item: item.area)
            regions.append(Polygon(outer.exterior, [item.exterior for item in rings if item is not outer]))
            area += occ.getMass(*face)
        section = regions[0] if len(regions) == 1 else MultiPolygon(regions)
        return section, {'solids': len(solids), 'faces': len(gmsh.model.getEntities(2)),
                         'loose_shapes': loose,
                         'back_faces': len(regions), 'section_area_mm2': area, 'volume_mm3': volume,
                         'thickness_mm': high - low, 'expected_thickness_mm': thickness}
    finally:
        gmsh.finalize()


def run(source, target, out, thickness, height, tolerance, name):
    write(source, target, thickness, tolerance, name)
    section, measures = read(target, thickness, tolerance)
    # Back to the project frame, Y down, as read_dxf does.
    section = affinity.affine_transform(section, [1, 0, 0, -1, 0, height])
    out = Path(out)
    (out / 'section.wkt').write_text(section.wkt)
    (out / 'measures.json').write_text(json.dumps({**measures, 'gmsh_version': gmsh.__version__}, allow_nan=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source')
    parser.add_argument('target')
    parser.add_argument('out')
    for option in ('--thickness', '--height', '--tolerance'):
        parser.add_argument(option, type=float, required=True)
    parser.add_argument('--name', required=True)
    a = parser.parse_args()
    run(a.source, a.target, a.out, a.thickness, a.height, a.tolerance, a.name)
