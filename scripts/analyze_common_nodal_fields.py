"""PRO97: read verified existing displacements; no solver and no global acceptance."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from oxypanel.mechanical_case import file_digest,write_json
from oxypanel.plate_surface import split_displacements
from oxypanel.plate_thickness_diagnostic import accepted_steps
from oxypanel.plate_refinement import POINTS
from oxypanel.solid_plate_reference import load_topology
from oxypanel.model import InputError

REFERENCES={
 'edge1':('artifacts/pro79-solid-surface-2026-09-25','docs/verification/pro79-solid-surface-2026-09-25/verification.json',None),
 'edge2':('artifacts/pro88-spatial-followup-2026-09-27/edge-2','docs/verification/pro88-spatial-followup/verification.json',None),
 'edge3':('artifacts/pro88-spatial-followup-2026-09-27/edge-3','docs/verification/pro88-spatial-followup/verification.json',None),
 'z8':('artifacts/pro92-thickness-2026-09-27/z8','docs/verification/pro92-thickness/study.json','artifacts/pro92-thickness-2026-09-27'),
}
FILES=('panel.inp','topology.json','calculix/run.json','calculix/panel.dat','calculix/panel.sta')
PAIRS=(('edge1','edge2'),('edge2','edge3'),('edge3','z8'))


def coordinates(topology,blocks):
    nodes=topology['nodes'];index={}
    for node,position in nodes.items():
        if len(position)!=3 or not all(type(v) in (int,float) and math.isfinite(v) for v in position):
            raise InputError('Position nodale invalide')
        key=tuple(round(v,9) for v in position)
        if key in index:raise InputError('Collision de positions nodales')
        index[key]=node
    if not index or any(t not in blocks or set(blocks[t])!=set(nodes) for t in (1.,2.)):
        raise InputError('Champ nodal incomplet')
    for t in (1.,2.):
        if any(len(v)!=3 or not all(type(x) in (int,float) and math.isfinite(x) for x in v) for v in blocks[t].values()):
            raise InputError('Vecteur nodal incomplet ou non fini')
    return index


def region(p):
    distance=max(abs(p[0]),abs(p[1]))
    return 'edge_band' if distance>=9.5 else 'transition' if distance>=7.5 else 'interior'


def compare(a,b):
    ta,ba=a;tb,bb=b;ia=coordinates(ta,ba);ib=coordinates(tb,bb)
    if ta['material']!=tb['material'] or ta['pressure_MPa']!=tb['pressure_MPa']:
        raise InputError('Matière ou chargement incompatible')
    common=sorted(ia.keys()&ib.keys())
    if not common or not set(POINTS)<=set(common):raise InputError('Positions communes ou sondes historiques absentes')
    result={'common_nodes':len(common),'first_nodes':len(ia),'second_nodes':len(ib),
            'first_coverage':len(common)/len(ia),'second_coverage':len(common)/len(ib),'phases':[]}
    csv_rows=[]
    for time,label in ((1.,'loaded'),(2.,'unloaded')):
        rows=[]
        for p in common:
            u,v=ba[time][ia[p]],bb[time][ib[p]]
            difference=[y-x for x,y in zip(u,v)]
            rows.append({'position_mm':p,'delta_mm':difference,'norm_delta_mm':math.hypot(*difference),
                         'uz_delta_mm':abs(difference[2]),'a':u,'b':v,'region':region(p)})
        vector_scale=max(1e-6,max(math.hypot(*r[k]) for r in rows for k in ('a','b')))
        uz_scale=max(1e-6,max(abs(r[k][2]) for r in rows for k in ('a','b')))
        def maxima(selection):
            if not selection:return None
            vector=max(selection,key=lambda r:r['norm_delta_mm']);z=max(selection,key=lambda r:r['uz_delta_mm'])
            return {'nodes':len(selection),'max_vector_delta_mm':vector['norm_delta_mm'],
                    'vector_position_mm':vector['position_mm'],'vector_components_mm':vector['delta_mm'],
                    'relative_vector_delta':vector['norm_delta_mm']/vector_scale,
                    'max_uz_delta_mm':z['uz_delta_mm'],'uz_position_mm':z['position_mm'],
                    'relative_uz_delta':z['uz_delta_mm']/uz_scale}
        probes=[r for r in rows if r['position_mm'] in POINTS]
        probe_scale=max(1e-6,max(abs(r[k][2]) for r in probes for k in ('a','b')))
        result['phases'].append({'time':time,'phase':label,'vector_scale_mm':vector_scale,'uz_scale_mm':uz_scale,
            'all_common':maxima(rows),'regions':{name:maxima([r for r in rows if r['region']==name]) for name in ('edge_band','transition','interior')},
            'historical_17_probes':{'count':len(probes),'uz_scale_mm':probe_scale,
                'max_uz_delta_mm':max(r['uz_delta_mm'] for r in probes),
                'relative_uz_delta':max(r['uz_delta_mm'] for r in probes)/probe_scale}})
        for r in rows:csv_rows.append([label,*r['position_mm'],*r['a'],*r['b'],*r['delta_mm'],r['norm_delta_mm'],r['region']])
    result.update(global_spatial_convergence_status='not_evaluated',qualification_status='not_evaluated',diagnostic_threshold=.01)
    return result,csv_rows


def read_reference(name):
    folder_name,proof_name,relative=REFERENCES[name];folder=ROOT/folder_name;proof_path=ROOT/proof_name
    proof=json.loads(proof_path.read_text())['raw_artifacts_sha256'];hashes={}
    for filename in FILES:
        path=folder/filename;key=str(path.relative_to(ROOT/relative if relative else ROOT))
        if proof.get(key)!=file_digest(path):raise InputError('Référence modifiée : '+str(path))
        hashes[str(path.relative_to(ROOT))]=proof[key]
    topology=load_topology(folder);meta=json.loads((folder/'calculix/run.json').read_text())
    if (not meta['completed_without_solver_error'] or meta['input_sha256']!={'panel.inp':hashes[folder_name+'/panel.inp']}
            or topology['pressure_MPa']!=4.):raise InputError('Référence non comparable')
    steps=accepted_steps((folder/'calculix/panel.sta').read_text())
    if steps['count']!=80:raise InputError('Historique différent des 80 incréments prévus')
    _,blocks=split_displacements((folder/'calculix/panel.dat').read_text(),topology)
    index=coordinates(topology,blocks)
    if [(min(p[i] for p in index),max(p[i] for p in index)) for i in range(3)]!=[(-10.,10.),(-10.,10.),(-.5,.5)]:
        raise InputError('Dimensions de plaque différentes')
    expected_root={n for p,n in index.items() if abs(p[0])==10. or abs(p[1])==10.}
    if set(topology['root'])!=expected_root or any(abs(v)>1e-12 for t in (1.,2.) for n in expected_root for v in blocks[t][n]):
        raise InputError('Appuis différents ou déplacements imposés incompatibles')
    return (topology,blocks),{'image_id':meta['image_id'],'elements':len(topology['elements']),
        'source_files_sha256':hashes,'proof_sha256':file_digest(proof_path),'steps':steps}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
    data={};evidence={}
    for name in REFERENCES:data[name],evidence[name]=read_reference(name)
    if len({p['image_id'] for p in evidence.values()})!=1:raise InputError('Images solveur différentes')
    args.out.mkdir(parents=True,exist_ok=False)
    records=[]
    with (args.out/'common-nodes.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['pair','phase','x_mm','y_mm','z_mm','a_ux_mm','a_uy_mm','a_uz_mm','b_ux_mm','b_uy_mm','b_uz_mm','delta_ux_mm','delta_uy_mm','delta_uz_mm','norm_delta_mm','region'])
        for a,b in PAIRS:
            record,rows=compare(data[a],data[b]);record['pair']=a+'-'+b;records.append(record)
            writer.writerows([[a+'-'+b,*row] for row in rows])
    result={'schema_version':1,'kind':'CommonNodalFieldDiagnostic','solver_runs':0,'references':evidence,
            'pairs':records,'original_edge_status':'not_converged','global_spatial_convergence_status':'not_evaluated',
            'qualification_status':'not_evaluated','csv_sha256':file_digest(args.out/'common-nodes.csv'),
            'protocol_sha256':file_digest(ROOT/'docs/mechanics/PRO97_NODAL_DIAGNOSTIC.md'),
            'analysis_source_sha256':file_digest(Path(__file__))}
    write_json(args.out/'diagnostic.json',result)
    print(json.dumps([{'pair':p['pair'],'nodes':p['common_nodes'],'phases':[{k:r[k] for k in ('phase','all_common','historical_17_probes')} for r in p['phases']]} for p in records],indent=2))


if __name__=='__main__':main()
