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
from shapely import wkt, affinity
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient


def run(source, out, size, height):
    g = wkt.loads(Path(source).read_text())
    if not isinstance(g,Polygon) or not g.is_valid:
        raise ValueError("Le maillage pilote requiert une seule région métallique valide.")
    g = orient(affinity.affine_transform(g,[1,0,0,-1,0,height]),sign=1)
    out = Path(out); out.mkdir(parents=True,exist_ok=True)
    start = time.perf_counter()
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal",0)
        gmsh.model.add("panel")
        loops = []; bottom = []
        for ring in [g.exterior,*g.interiors]:
            xy = list(ring.coords)[:-1]
            pts = [gmsh.model.geo.addPoint(x,y,0,size) for x,y in xy]
            lines = []
            for i,tag in enumerate(pts):
                line = gmsh.model.geo.addLine(tag,pts[(i+1)%len(pts)])
                lines.append(line)
                if abs(xy[i][1]) < 1e-7 and abs(xy[(i+1)%len(xy)][1]) < 1e-7:
                    bottom.append(line)
            loops.append(gmsh.model.geo.addCurveLoop(lines))
        surface = gmsh.model.geo.addPlaneSurface(loops)
        gmsh.model.geo.synchronize()
        plate_group = gmsh.model.addPhysicalGroup(2,[surface])
        gmsh.model.setPhysicalName(2,plate_group,"PLATE")
        if bottom:
            bottom_group = gmsh.model.addPhysicalGroup(1,bottom)
            gmsh.model.setPhysicalName(1,bottom_group,"FIXED_BOTTOM")
        gmsh.option.setNumber("Mesh.Algorithm",6)
        gmsh.option.setNumber("Mesh.MeshSizeMax",size)
        gmsh.option.setNumber("Mesh.MeshSizeMin",min(0.5,size/10))
        gmsh.option.setNumber("Mesh.ElementOrder",1)
        gmsh.option.setNumber("Mesh.MshFileVersion",2.2)
        gmsh.model.mesh.generate(2)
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
        mesh_area = 0.; outside_area = 0.; min_angle = 180.; centroids_outside = 0
        for tri in triangles:
            points = [nodes[n][:2] for n in tri]
            poly = Polygon(points)
            mesh_area += poly.area
            outside_area += poly.difference(g).area
            if not g.covers(poly.centroid):
                centroids_outside += 1
            lengths = [np.linalg.norm(np.array(points[i])-points[(i+1)%3]) for i in range(3)]
            for i in range(3):
                a,b,c = lengths[i],lengths[(i+1)%3],lengths[(i+2)%3]
                angle = np.degrees(np.arccos(np.clip((a*a+b*b-c*c)/(2*a*b),-1,1)))
                min_angle = min(min_angle,float(angle))
        boundary_nodes = [i for i,p in nodes.items() if abs(p[1]) < 1e-7]
        quality = {"nodes":len(nodes),"triangles":len(triangles),"mesh_area_mm2":mesh_area,
            "geometry_area_mm2":g.area,"relative_area_error":abs(mesh_area-g.area)/g.area,
            "area_outside_metal_mm2":outside_area,"centroids_outside_metal":centroids_outside,
            "minimum_angle_deg":min_angle,"seconds":time.perf_counter()-start,
            "gmsh_version":gmsh.__version__,"target_size_mm":size,
            "scope":"Maillage linéaire expérimental ; aucune convergence mécanique déduite."}
        quality["passed_basic_checks"] = bool(triangles and quality["relative_area_error"]<1e-7
            and outside_area<max(1e-6,g.area*1e-9) and not centroids_outside and min_angle>1)
        gmsh.write(str(out/"panel.msh"))
        (out/"mesh.json").write_text(json.dumps({"nodes":nodes,"triangles":triangles,"fixed_bottom_nodes":boundary_nodes,"quality":quality},indent=2))
        (out/"quality.json").write_text(json.dumps(quality,indent=2))
        print(json.dumps(quality))
    finally:
        gmsh.finalize()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source"); p.add_argument("out")
    p.add_argument("--size",type=float,default=40)
    p.add_argument("--height",type=float,required=True)
    a = p.parse_args()
    if a.size <= 0:
        p.error("size doit être positif")
    run(a.source,a.out,a.size,a.height)
