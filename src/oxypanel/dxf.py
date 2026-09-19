import math
import ezdxf
from ezdxf import path as dxfpath
from shapely import affinity
from .geometry import rings_to_region, polygons
from .model import InputError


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
        points = [(p.x,p.y) for p in dxfpath.make_path(entity).flattening(distance=tolerance_mm,segments=8)]
        if not all(math.isfinite(x) and math.isfinite(y) for x,y in points):
            raise InputError("DXF : coordonnée non finie.")
        if points and points[-1] != points[0]:
            points.append(points[0])
        rings.append(points)
    if not rings:
        raise InputError("DXF sans contour de découpe.")
    geometry = rings_to_region(rings,"evenodd")
    return affinity.affine_transform(geometry,[1,0,0,-1,0,height_mm])


def write_dxf(path, geometry, height_mm):
    doc = ezdxf.new("R2010")
    doc.units = 4
    doc.layers.new("CUT",dxfattribs={"color":7})
    physical = affinity.affine_transform(geometry,[1,0,0,-1,0,height_mm])
    for p in polygons(physical):
        for ring in [p.exterior,*p.interiors]:
            doc.modelspace().add_lwpolyline(list(ring.coords)[:-1],close=True,dxfattribs={"layer":"CUT"})
    doc.saveas(path)


def compare(original, reread, tolerance_mm):
    difference = original.symmetric_difference(reread).area
    hausdorff = original.boundary.hausdorff_distance(reread.boundary)
    def topology(g):
        return (len(polygons(g)),sum(len(p.interiors) for p in polygons(g)))
    # DXF export is polygonal, so differences should be at serialization precision.
    area_limit = max(1e-7, original.boundary.length*tolerance_mm)
    ok = topology(original) == topology(reread) and hausdorff <= tolerance_mm and difference <= area_limit
    return {"passed":bool(ok),"symmetric_difference_mm2":difference,
        "boundary_deviation_mm":hausdorff,"tolerance_mm":tolerance_mm,
        "topology_before":topology(original),"topology_after":topology(reread)}
