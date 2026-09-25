"""Mesh-only experiment: isolate background size fields, without changing production defaults."""
import argparse
from pathlib import Path
from oxypanel import mesh_worker
from oxypanel.mechanical_case import file_digest,read_json,write_json

parser=argparse.ArgumentParser();parser.add_argument('--source',required=True);parser.add_argument('--out',required=True)
parser.add_argument('--size',type=float,required=True);parser.add_argument('--local-size',type=float,required=True)
args=parser.parse_args();out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
options={'Mesh.MeshSizeExtendFromBoundary':0,'Mesh.MeshSizeFromPoints':0,'Mesh.MeshSizeFromCurvature':0}
mesh_worker.run(args.source,out,args.size,1800,local_size=args.local_size,refine_distance=20,algorithm=6,max_triangles=200000,size_source_policy='background_field')
write_json(out/'experiment.json',{'kind':'MeshOnlyExperiment','source_sha256':file_digest(args.source),'options':options,
    'size_mm':args.size,'local_size_mm':args.local_size,'quality':read_json(out/'quality.json'),
    'reference':'https://gmsh.info/doc/texinfo/#Specifying-mesh-element-sizes','mechanical_verification':'not_performed'})
