#!/usr/bin/env python3
"""Two bounded nested refinements of the outermost cells, not global qualification."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_local_plate_mesh import run as run_diagnostics
from run_solid_plate_reference import archive_summary
from oxypanel.graded_plate import graded_topology,edge_refined_topology
from oxypanel.plate_fields import field_deck,read_fields,summarize
from oxypanel.solid_plate_reference import assess,load_topology
from oxypanel.plate_refinement import compare_levels
from oxypanel.mechanical_case import file_digest,write_json
from oxypanel.model import InputError

BASE=ROOT/'artifacts/pro76-local-mesh-2026-09-25/xy'
PROOF=ROOT/'docs/verification/pro76-local-mesh-2026-09-25/verification.json'


def prepare(folder):
    hashes=json.loads(PROOF.read_text())['raw_artifacts_sha256'];verified={}
    for name in ('panel.inp','topology.json','calculix/run.json','calculix/panel.dat'):
        p=BASE/name;key=str(p.relative_to(ROOT))
        if file_digest(p)!=hashes.get(key):raise InputError('Référence de bord modifiée')
        verified[key]=hashes[key]
    t=graded_topology('xy')
    if field_deck(t)!=(BASE/'panel.inp').read_text():raise InputError('Géométrie ou cas de référence modifié')
    meta=json.loads((BASE/'calculix/run.json').read_text())
    if not meta['completed_without_solver_error'] or meta['input_sha256']!={'panel.inp':file_digest(BASE/'panel.inp')}:
        raise InputError('Référence incomplète ou incohérente')
    phases,fields=read_fields((BASE/'calculix/panel.dat').read_text(),t)
    folder.mkdir(parents=True,exist_ok=False);jobs=[]
    for level in (1,2):
        key=f'edge-{level}';sub=folder/key;sub.mkdir();topology=edge_refined_topology(level)
        (sub/'panel.inp').write_text(field_deck(topology));write_json(sub/'topology.json',topology)
        jobs.append({'id':key,'level':level,'mesh':topology['mesh'],'elements':len(topology['elements']),
                     'input_sha256':{n:file_digest(sub/n) for n in ('panel.inp','topology.json')}})
    sources=[Path(__file__).resolve(),ROOT/'scripts/run_local_plate_mesh.py',ROOT/'src/oxypanel/graded_plate.py',
             ROOT/'src/oxypanel/plate_fields.py',ROOT/'src/oxypanel/plate_refinement.py',
             ROOT/'src/oxypanel/solid_plate_reference.py',ROOT/'src/oxypanel/bending_reference.py',ROOT/'src/oxypanel/solver_runner.py']
    p={'schema_version':1,'id':'PRO-6.3-EDGE-REFINEMENT-v1','jobs':jobs,'baseline_raw_sha256':verified,
       'baseline_image_id':meta['image_id'],'baseline_assessment':assess(t,phases),'baseline_fields':summarize(fields),
       'limits':{'max_runs':2,'cpus':2,'memory_mb':3072,'timeout_seconds':360,'max_elements':1536},
       'acceptance':{'end_state_balance':.01,'last_pair_loaded_and_residual_field_change':.01},
       'source_sha256':{str(f.relative_to(ROOT)):file_digest(f) for f in sources}}
    write_json(folder/'protocol.json',p);return p


def run(folder,protocol,*,read_existing=False):
    reference=edge_refined_topology(0)
    result=run_diagnostics(folder,protocol,read_existing=read_existing,reference_topology=reference,
                           comparison_scope='nested refinement of outermost XY cells only; Z and inner cells unchanged')
    curve=None;unloading=[]
    if result['execution_complete']:
        levels=[(reference,protocol['baseline_assessment'])]
        for row in result['results']:
            levels.append((load_topology(folder/row['id']),row['assessment']))
        curve=compare_levels(levels)
        curve['level_names']=['xy-PRO76','edge-1','edge-2']
    for row in result['results']:
        if 'fields' not in row:continue
        fields=json.loads((folder/row['id']/'fields.json').read_text())
        a,b=[f['points'] for f in fields]
        if [(p['element'],p['point']) for p in a]!=[(p['element'],p['point']) for p in b]:raise InputError('Points de décharge incompatibles')
        delta=[y['peeq']-x['peeq'] for x,y in zip(a,b)]
        unloading.append({'id':row['id'],'points_with_peeq_increase_above_1e_10':sum(v>1e-10 for v in delta),
                          'max_peeq_increase':max(delta),'min_peeq_change':min(delta)})
    status='not_evaluated' if curve is None else ('edge_displacement_criterion_met' if curve['convergence_status']=='displacement_criterion_met' else 'not_converged')
    if curve is not None:curve['convergence_status']=status
    study={'schema_version':1,'protocol_sha256':file_digest(folder/'protocol.json'),'new_runs':result,
           'curve':curve,'unloading':unloading,'convergence_status':status,'qualification_status':'not_evaluated',
           'scope':'outermost XY cell refinement, fixed inner mesh and Z; no global convergence claim'}
    write_json(folder/'study.json',study);return study


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group();mode.add_argument('--run',action='store_true');mode.add_argument('--read-existing',action='store_true')
    a=parser.parse_args()
    if a.read_existing:
        p=json.loads((a.out/'protocol.json').read_text())
        if p['id']!='PRO-6.3-EDGE-REFINEMENT-v1':raise InputError('Protocole incompatible')
        archive_summary(a.out)
        if (a.out/'study.json').exists():
            with (a.out/'study-before-reread.json').open('x') as out:out.write((a.out/'study.json').read_text())
        study=run(a.out,p,read_existing=True)
    else:
        p=prepare(a.out)
        if not a.run:
            print('Two edge refinements prepared; no solver launched.');return 0
        study=run(a.out,p)
    return 0 if study['convergence_status']=='edge_displacement_criterion_met' else 1


if __name__=='__main__':raise SystemExit(main())
