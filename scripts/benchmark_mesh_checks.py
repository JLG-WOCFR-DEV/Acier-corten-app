"""Compare old and vectorized checks on exactly the same dense mesh, three times."""
import argparse
from pathlib import Path
import time
import json
import numpy as np
from shapely import wkt, affinity
from shapely.geometry import Polygon
from oxypanel.mesh_worker import check_triangles
from oxypanel.mechanical_case import write_json


def old_checks(nodes,triangles,geometry):
    area=outside=0.;minimum=180.;centroids=0
    for tri in triangles:
        points=[nodes[n][:2] for n in tri];poly=Polygon(points)
        area+=poly.area;outside+=poly.difference(geometry).area
        centroids+=not geometry.covers(poly.centroid)
        lengths=[np.linalg.norm(np.array(points[i])-points[(i+1)%3]) for i in range(3)]
        for i in range(3):
            a,b,c=lengths[i],lengths[(i+1)%3],lengths[(i+2)%3]
            minimum=min(minimum,float(np.degrees(np.arccos(np.clip((a*a+b*b-c*c)/(2*a*b),-1,1)))))
    return {'mesh_area_mm2':area,'area_outside_metal_mm2':outside,'centroids_outside_metal':centroids,'minimum_angle_deg':minimum}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mesh');p.add_argument('geometry');p.add_argument('--height',type=float,required=True);p.add_argument('--out',required=True);a=p.parse_args()
    mesh=json.loads(Path(a.mesh).read_text());nodes={int(n):v for n,v in mesh['nodes'].items()}
    geometry=affinity.affine_transform(wkt.loads(Path(a.geometry).read_text()),[1,0,0,-1,0,a.height])
    result={'triangles':len(mesh['triangles']),'repetitions':[]}
    for index in range(3):
        row={}
        for name,fn in [('old',old_checks),('vectorized',check_triangles)]:
            start=time.perf_counter();values=fn(nodes,mesh['triangles'],geometry);row[name]={'seconds':time.perf_counter()-start,'checks':values}
        for key,value in row['old']['checks'].items():
            if not np.isclose(value,row['vectorized']['checks'][key],rtol=1e-7,atol=1e-7):raise AssertionError(key)
        result['repetitions'].append(row)
        print({name:row[name]['seconds'] for name in row},flush=True)
    write_json(a.out,result)
