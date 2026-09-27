"""PRO102: canonical contour order diagnostic, at most two mesher processes."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import shapely
from shapely import wkt
from oxypanel.mechanical_case import file_digest,write_json,digest
from oxypanel.review_package import verified_files
from oxypanel.model import InputError
SOURCES={
 'historical':ROOT/'artifacts/pro62-ramures-force-2026-09-25/ramures-variant/aster/level-3',
 'project':ROOT/'artifacts/pro63-ramures-project-2026-09-25/project/calculations/calculation-7dc2cca08d6f/result/level-3',
}
PROTOCOL=ROOT/'docs/mechanics/PRO102_RAMURES_ORDER_PROTOCOL.md'
KEYS=('nodes','triangles','fixed_bottom_nodes','groups','coordinates')


def prepare(out):
    cases=[];geometries=[];references={};original_meshes={}
    for name,root in SOURCES.items():
        verified_files(root,json.loads((root/'manifest.json').read_text()))
        case=json.loads((root/'case.json').read_text());cases.append(case)
        geo=wkt.loads((root/'source.wkt').read_text());geometries.append(geo)
        references[name]={str(p.relative_to(ROOT)):file_digest(p) for p in [root/'source.wkt',root/'case.json',root/'mesh-attempt-1/mesh.json',root/'manifest.json',root/'run.json']}
        mesh=json.loads((root/'mesh-attempt-1/mesh.json').read_text())
        original_meshes[name]={'nodes':len(mesh['nodes']),'triangles':len(mesh['triangles']),'physical_mesh_sha256':digest({k:mesh[k] for k in KEYS}),'quality':mesh['quality']}
    for key in ('width_mm','height_mm','thickness_mm','support','loads','material','mesh','aster_postprocessing'):
        if cases[0][key]!=cases[1][key]:raise InputError('Cas physiquement différents : '+key)
    a,b=geometries
    normalized=[shapely.normalize(g) for g in geometries]
    if not a.equals(b) or normalized[0].wkb!=normalized[1].wkb:raise InputError('La normalisation ne suffit pas à identifier les géométries')
    out.mkdir(parents=True,exist_ok=False)
    hashes={}
    for name,geo in zip(SOURCES,normalized):
        if not geo.equals(a):raise InputError('Géométrie modifiée')
        path=out/(name+'.wkt');path.write_text(shapely.to_wkt(geo,rounding_precision=-1))
        hashes[path.name]=file_digest(path)
    evidence={'id':'PRO102-v1','max_mesh_runs':2,'timeout_seconds':120,'solver_runs':0,
        'references':references,'original_meshes':original_meshes,'case':cases[0],
        'geometry_equal':True,'symmetric_difference_mm2':a.symmetric_difference(b).area,'holes':len(a.interiors),
        'normalized_source_sha256':hashes,'protocol_sha256':file_digest(PROTOCOL),
        'source_sha256':{str(p.relative_to(ROOT)):file_digest(p) for p in (Path(__file__),ROOT/'src/oxypanel/mesh_worker.py',ROOT/'src/oxypanel/mesh_diagnostics.py')}}
    write_json(out/'prepared.json',evidence);return evidence


def run(out):
    p=json.loads((out/'prepared.json').read_text())
    if p['id']!='PRO102-v1' or p['max_mesh_runs']!=2 or p['timeout_seconds']!=120:raise InputError('Budget modifié')
    if (out/'attempted.json').exists():raise InputError('Diagnostic déjà tenté ; aucune relance')
    if p['protocol_sha256']!=file_digest(PROTOCOL):raise InputError('Protocole modifié')
    for group in [p['source_sha256'],*p['references'].values()]:
        for path,sha in group.items():
            if file_digest(ROOT/path)!=sha:raise InputError('Référence ou source modifiée : '+path)
    for name,sha in p['normalized_source_sha256'].items():
        if file_digest(out/name)!=sha:raise InputError('Source normalisée modifiée')
    write_json(out/'attempted.json',{'started_unix':time.time(),'max_mesh_runs':2})
    result={'id':p['id'],'solver_runs':0,'mesh_runs':[],'qualification_status':'not_evaluated','mechanical_convergence_status':'not_evaluated'}
    for name in SOURCES:
        case=p['case'];mesh=case['mesh'];dest=out/name
        command=[sys.executable,'-m','oxypanel.mesh_worker',str(out/(name+'.wkt')),str(dest),'--height',str(case['height_mm']),
            '--size',str(mesh['size_mm']),'--local-size',str(mesh['local_size_mm']),'--refine-distance',str(mesh['refine_distance_mm']),
            '--algorithm',str(mesh['algorithm']),'--max-triangles',str(mesh['max_triangles']),'--size-source-policy',mesh['size_source_policy']]
        try:
            r=subprocess.run(command,capture_output=True,text=True,timeout=120)
            (out/(name+'.log')).write_text(r.stdout+'\n'+r.stderr)
            if r.returncode:raise InputError('Gmsh a échoué : '+name)
            data=json.loads((dest/'mesh.json').read_text());quality=json.loads((dest/'quality.json').read_text())
            if not quality['passed_basic_checks']:raise InputError('Qualité refusée : '+name)
            result['mesh_runs'].append({'name':name,'physical_mesh_sha256':digest({k:data[k] for k in KEYS}),'quality':quality})
        except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
            result['error']=str(exc);break
    records=result['mesh_runs']
    result['pair_complete']=len(records)==2
    result['same_physical_mesh']=len(records)==2 and records[0]['physical_mesh_sha256']==records[1]['physical_mesh_sha256']
    result['raw_sha256']={str(path.relative_to(out)):file_digest(path) for path in out.rglob('*') if path.is_file()}
    write_json(out/'diagnostic.json',result);return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True);parser.add_argument('--run-prepared',action='store_true');args=parser.parse_args();out=args.out.resolve()
    result=run(out) if args.run_prepared else prepare(out)
    print(json.dumps({k:v for k,v in result.items() if k in ('geometry_equal','pair_complete','same_physical_mesh','error','solver_runs')},indent=2))


if __name__=='__main__':main()
