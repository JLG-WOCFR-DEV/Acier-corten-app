"""Processus séparé Gmsh. Aucun résultat mécanique implicite."""
import argparse
import json
import time
from pathlib import Path
import importlib.util
import platform
try:
    import gmsh
except ModuleNotFoundError as exc:
    # PyPI has no Linux ARM wheel. Load only Debian's ctypes binding,
    # not its entire dist-packages tree (which could shadow NumPy/SciPy).
    system_binding = Path('/usr/lib/python3/dist-packages/gmsh.py')
    if exc.name != 'gmsh' or platform.system() != 'Linux' or platform.machine() not in ('aarch64', 'arm64') or not system_binding.is_file():
        raise ImportError('Gmsh indisponible. Linux ARM : installer python3-gmsh avec apt, ou utiliser le Dockerfile fourni.') from exc
    spec = importlib.util.spec_from_file_location('gmsh', system_binding)
    gmsh = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gmsh)
import numpy as np
import shapely
from shapely import wkt, affinity
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from .mesh_diagnostics import triangle_defects, write_defect_report
from .contour_order import order_contours
from .contour_detail import simplify_contours


def run(source, out, size, height, local_size=None, refine_distance=20., algorithm=6, max_triangles=200000, size_source_policy='legacy', contour_order='source', short_edge_refinement=False, contour_detail='exact'):
    if size_source_policy not in ('legacy', 'background_field'):
        raise ValueError('Politique de taille Gmsh inconnue')
    if size_source_policy == 'background_field' and local_size is None:
        raise ValueError('Le champ de taille explicite exige local_size_mm')
    g = wkt.loads(Path(source).read_text())
    if not isinstance(g,Polygon) or not g.is_valid:
        raise ValueError("Le maillage pilote requiert une seule région métallique valide.")
    g, detail = simplify_contours(g, contour_detail)
    g, ordering = order_contours(g, contour_order)
    ordered_wkt = shapely.to_wkt(g, rounding_precision=-1)
    g = orient(affinity.affine_transform(g,[1,0,0,-1,0,height]),sign=1)
    out = Path(out)
    out.mkdir(parents=True,exist_ok=True)
    if contour_order != 'source' or detail['applied']:
        (out/'ordered-contours.wkt').write_text(ordered_wkt)
    start = time.perf_counter()
    if not np.isfinite(size) or size <= 0 or not np.isfinite(height) or height <= 0:
        raise ValueError('Dimensions de maillage finies et positives requises')
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal",0)
        gmsh.model.add("panel")
        loops = []
        bottom = []
        hole_lines = []
        exterior_lines = []
        edge_groups = {}
        for ring_index, ring in enumerate([g.exterior,*g.interiors]):
            xy = list(ring.coords)[:-1]
            pts = [gmsh.model.geo.addPoint(x,y,0,size) for x,y in xy]
            lines = []
            for i,tag in enumerate(pts):
                line = gmsh.model.geo.addLine(tag,pts[(i+1)%len(pts)])
                lines.append(line)
                if short_edge_refinement:
                    length = np.linalg.norm(np.subtract(xy[i], xy[(i + 1) % len(pts)]))
                    target = local_size or size
                    # Group short segments by powers of two. Each group gets a local
                    # size ramp so a sub-pixel segment cannot refine the entire panel.
                    if 0 < 8 * length < target:
                        level = int(np.floor(np.log2(target / (4 * length))))
                        edge_groups.setdefault(level, set()).update((tag, pts[(i + 1) % len(pts)]))
                if ring_index == 0 and abs(xy[i][1]) < 1e-7 and abs(xy[(i+1)%len(xy)][1]) < 1e-7:
                    bottom.append(line)
            (exterior_lines if ring_index == 0 else hole_lines).extend(lines)
            loops.append(gmsh.model.geo.addCurveLoop(lines))
        surface = gmsh.model.geo.addPlaneSurface(loops)
        gmsh.model.geo.synchronize()
        plate_group = gmsh.model.addPhysicalGroup(2,[surface])
        gmsh.model.setPhysicalName(2,plate_group,"PLATE")
        if bottom:
            bottom_group = gmsh.model.addPhysicalGroup(1,bottom)
            gmsh.model.setPhysicalName(1,bottom_group,"FIXED_BOTTOM")
        exterior_group = gmsh.model.addPhysicalGroup(1, exterior_lines)
        gmsh.model.setPhysicalName(1, exterior_group, 'EXTERIOR')
        if hole_lines:
            holes_group = gmsh.model.addPhysicalGroup(1, hole_lines)
            gmsh.model.setPhysicalName(1, holes_group, 'CUTOUTS')
        gmsh.option.setNumber("Mesh.Algorithm",algorithm)
        gmsh.option.setNumber("Mesh.MeshSizeMax",size)
        gmsh.option.setNumber("Mesh.MeshSizeMin",min(0.5,size/10))
        gmsh.option.setNumber("Mesh.ElementOrder",1)
        gmsh.option.setNumber("Mesh.MshFileVersion",2.2)
        size_options = ('Mesh.MeshSizeExtendFromBoundary', 'Mesh.MeshSizeFromPoints', 'Mesh.MeshSizeFromCurvature')
        if size_source_policy == 'background_field':
            for name in size_options:
                gmsh.option.setNumber(name, 0)
        fields = []
        if local_size is not None:
            if not np.isfinite(local_size) or not 0 < local_size <= size or not np.isfinite(refine_distance) or refine_distance <= 0:
                raise ValueError('Raffinement local invalide')
            distance = gmsh.model.mesh.field.add('Distance')
            gmsh.model.mesh.field.setNumbers(distance, 'CurvesList', exterior_lines + hole_lines)
            threshold = gmsh.model.mesh.field.add('Threshold')
            gmsh.model.mesh.field.setNumber(threshold, 'InField', distance)
            gmsh.model.mesh.field.setNumber(threshold, 'SizeMin', local_size)
            gmsh.model.mesh.field.setNumber(threshold, 'SizeMax', size)
            gmsh.model.mesh.field.setNumber(threshold, 'DistMin', 0)
            gmsh.model.mesh.field.setNumber(threshold, 'DistMax', refine_distance)
            fields.append(threshold)
        for level, tags in sorted(edge_groups.items()):
            fine = (local_size or size) / 2**level
            distance = gmsh.model.mesh.field.add('Distance')
            gmsh.model.mesh.field.setNumbers(distance, 'PointsList', sorted(tags))
            ramp = gmsh.model.mesh.field.add('Threshold')
            for key, value in [('InField', distance), ('SizeMin', fine), ('DistMin', fine),
                               ('SizeMax', size), ('DistMax', fine + 2 * (size - fine))]:
                gmsh.model.mesh.field.setNumber(ramp, key, value)
            fields.append(ramp)
        if edge_groups:
            gmsh.option.setNumber('Mesh.MeshSizeMin', min(0.5, size/10, (local_size or size) / 2**max(edge_groups)))
        if len(fields) > 1:
            combined = gmsh.model.mesh.field.add('Min')
            gmsh.model.mesh.field.setNumbers(combined, 'FieldsList', fields)
            gmsh.model.mesh.field.setAsBackgroundMesh(combined)
        elif fields:
            gmsh.model.mesh.field.setAsBackgroundMesh(fields[0])
        geometry_seconds = time.perf_counter() - start
        gmsh.model.mesh.generate(2)
        generation_seconds = time.perf_counter() - start - geometry_seconds
        node_ids,coords,_ = gmsh.model.mesh.getNodes()
        nodes = {int(i):list(map(float,p)) for i,p in zip(node_ids,np.array(coords).reshape(-1,3))}
        types,tags,connectivity = gmsh.model.mesh.getElements(2)
        triangles = []
        ids = []
        for kind,element_ids,conn in zip(types,tags,connectivity):
            if kind != 2:
                raise ValueError(f"Type Gmsh inattendu : {kind}")
            triangles += np.array(conn).reshape(-1,3).astype(int).tolist()
            ids += [int(i) for i in element_ids]
        if len(triangles) > max_triangles:
            raise ValueError(f'Limite de ressources : {len(triangles)} triangles > {max_triangles}')
        checks_start = time.perf_counter()
        quality = check_triangles(nodes, triangles, g)
        boundary_nodes = sorted(int(n) for line in bottom for n in gmsh.model.mesh.getNodes(1, line, includeBoundary=True)[0])
        exterior_nodes = sorted(set(int(n) for line in exterior_lines for n in gmsh.model.mesh.getNodes(1, line, includeBoundary=True)[0]))
        hole_nodes = sorted(set(int(n) for line in hole_lines for n in gmsh.model.mesh.getNodes(1, line, includeBoundary=True)[0]))
        boundary_nodes = sorted(set(boundary_nodes))
        checks_seconds = time.perf_counter() - checks_start
        quality.update({"nodes":len(nodes),"triangles":len(triangles),"seconds":time.perf_counter()-start,
            "gmsh_version":gmsh.__version__,"target_size_mm":size,
            'short_edge_refinement': short_edge_refinement, 'algorithm': algorithm, 'local_size_mm': local_size,
            'size_source_policy': size_source_policy,
            'contour_order': ordering,
            'contour_detail': detail,
            'size_source_options': {name: gmsh.option.getNumber(name) for name in size_options},
            'timings': {'geometry_seconds': geometry_seconds, 'generation_seconds': generation_seconds, 'checks_seconds': checks_seconds},
            "scope":"Maillage linéaire expérimental ; aucune convergence mécanique déduite."})
        serialization_start = time.perf_counter()
        gmsh.write(str(out/"panel.msh"))
        (out/"mesh.json").write_text(json.dumps({"nodes":nodes,"triangles":triangles,"fixed_bottom_nodes":boundary_nodes,
            'groups': {'bottom': boundary_nodes, 'exterior': exterior_nodes, 'cutouts': hole_nodes},
            'coordinates': 'mechanical_y_up', "quality":quality},indent=2,allow_nan=False))
        quality['timings']['serialization_seconds'] = time.perf_counter() - serialization_start
        quality['seconds'] = time.perf_counter() - start
        (out/"quality.json").write_text(json.dumps(quality,indent=2))
        if not quality['passed_basic_checks']:
            write_defect_report(out/'defects.html',g,quality['triangle_defects'])
        print(json.dumps(quality))
    finally:
        gmsh.finalize()


def check_triangles(nodes, triangles, geometry):
    """Vectorized checks preserve the previous coverage and angle thresholds."""
    if not triangles:
        raise ValueError('Maillage vide')
    points = np.array([[nodes[n][:2] for n in tri] for tri in triangles])
    edges = np.roll(points, -1, axis=1) - points
    lengths = np.linalg.norm(edges, axis=2)
    signed_area = (edges[:, 0, 0] * -edges[:, 2, 1] - edges[:, 0, 1] * -edges[:, 2, 0]) / 2
    with np.errstate(divide='ignore', invalid='ignore'):
        angles = np.degrees(np.arccos(np.clip((lengths**2 + np.roll(lengths, -1, axis=1)**2 - np.roll(lengths, -2, axis=1)**2) /
            (2 * lengths * np.roll(lengths, -1, axis=1)), -1, 1)))
    degenerate = int(np.count_nonzero((signed_area <= 0) | ~np.isfinite(angles).all(axis=1)))
    minimum = float(np.nanmin(angles)) if np.isfinite(angles).any() else 0.
    mesh_area = float(np.abs(signed_area).sum())
    polys = shapely.polygons(points)
    shapely.prepare(geometry)
    covered = shapely.covers(geometry, polys)
    outside = float(shapely.area(shapely.difference(polys[~covered], geometry)).sum())
    outside_centroids = ~shapely.covers(geometry, shapely.centroid(polys))
    centroids_outside = int(np.count_nonzero(outside_centroids))
    shape = np.divide(4 * np.sqrt(3) * np.abs(signed_area), (lengths**2).sum(axis=1), out=np.zeros(len(triangles)), where=(lengths**2).sum(axis=1)>0)
    relative = abs(mesh_area - geometry.area) / geometry.area
    return {'mesh_area_mm2': mesh_area, 'geometry_area_mm2': geometry.area, 'relative_area_error': relative,
        'area_outside_metal_mm2': outside, 'centroids_outside_metal': centroids_outside,
        'minimum_angle_deg': minimum, 'degenerate_or_inverted': degenerate,
        'triangle_defects': triangle_defects(points, triangles, angles, signed_area, outside_centroids),
        'shape_quality_percentiles': dict(zip(('min', 'p05', 'median'), np.quantile(shape, [0, .05, .5]).tolist())),
        'passed_basic_checks': bool(relative < 1e-7 and outside < max(1e-6, geometry.area*1e-9) and not centroids_outside and not degenerate and minimum > 1)}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("out")
    p.add_argument("--size",type=float,default=40)
    p.add_argument("--height",type=float,required=True)
    p.add_argument('--local-size', type=float)
    p.add_argument('--refine-distance', type=float, default=20.)
    p.add_argument('--algorithm', type=int, choices=(5,6), default=6)
    p.add_argument('--max-triangles', type=int, default=200000)
    p.add_argument('--size-source-policy', choices=('legacy','background_field'), default='legacy')
    p.add_argument('--contour-order', choices=('source','canonical_v1'), default='source')
    p.add_argument('--contour-detail', choices=('exact','simplified_v1'), default='exact')
    p.add_argument("--refine-short-edges", action="store_true")
    a = p.parse_args()
    if a.size <= 0:
        p.error("size doit être positif")
    run(a.source,a.out,a.size,a.height,a.local_size,a.refine_distance,a.algorithm,a.max_triangles,a.size_source_policy,a.contour_order,a.refine_short_edges,a.contour_detail)
