#!/usr/bin/env python3
"""One fixed-mesh half-step calculation with selected integration-point histories."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(Path(__file__).resolve().parent))
from oxypanel.graded_plate import edge_refined_topology
from oxypanel.plate_fields import field_deck,read_fields
from oxypanel.plate_time_history import history_deck,analyze
from oxypanel.solid_plate_reference import load_topology,assess
from oxypanel.mechanical_case import file_digest,write_json,Resources
from oxypanel.solver_runner import execute
from oxypanel.model import InputError
from run_solid_plate_reference import archive_summary

BASE=ROOT/'artifacts/pro77-edge-refinement-2026-09-25/edge-1'
PROOF=ROOT/'docs/verification/pro77-edge-refinement-2026-09-25/verification.json'


def prepare(folder):
    hashes=json.loads(PROOF.read_text())['raw_artifacts_sha256'];verified={}
    for name in ('panel.inp','topology.json','calculix/run.json','calculix/panel.dat'):
        path=BASE/name;key=str(path.relative_to(ROOT))
        if file_digest(path)!=hashes.get(key):raise InputError('Référence temporelle modifiée')
        verified[key]=hashes[key]
    t=edge_refined_topology(1)
    if field_deck(t)!=(BASE/'panel.inp').read_text():raise InputError('Cas de référence différent')
    meta=json.loads((BASE/'calculix/run.json').read_text())
    if not meta['completed_without_solver_error'] or meta['input_sha256']!={'panel.inp':file_digest(BASE/'panel.inp')}:
        raise InputError('Référence temporelle incomplète')
    phases,fields=read_fields((BASE/'calculix/panel.dat').read_text(),t)
    loaded,unloaded=[f['points'] for f in fields]
    selected=sorted({a['element'] for a,b in zip(loaded,unloaded) if b['peeq']-a['peeq']>1e-10})
    if len(selected)!=16:raise InputError('La sélection ne correspond plus au protocole préalable')
    folder.mkdir(parents=True,exist_ok=False)
    (folder/'panel.inp').write_text(history_deck(t,selected));write_json(folder/'topology.json',t)
    retained=[{'time':f['time'],'points':[p for p in f['points'] if p['element'] in selected]} for f in fields]
    (folder/'baseline-fields.json').write_text(json.dumps(retained,separators=(',',':'),allow_nan=False)+'\n')
    sources=[Path(__file__).resolve(),ROOT/'src/oxypanel/plate_time_history.py',ROOT/'src/oxypanel/plate_fields.py',
             ROOT/'src/oxypanel/solid_plate_reference.py',ROOT/'src/oxypanel/graded_plate.py',
             ROOT/'src/oxypanel/plate_refinement.py',ROOT/'src/oxypanel/bending_reference.py',ROOT/'src/oxypanel/solver_runner.py']
    p={'schema_version':1,'id':'PRO-6.3-TIME-STEP-v1','selected_elements':selected,'baseline_raw_sha256':verified,
       'baseline_image_id':meta['image_id'],'baseline_assessment':assess(t,phases),
       'input_sha256':{name:file_digest(folder/name) for name in ['panel.inp','topology.json','baseline-fields.json']},
       'limits':{'max_runs':1,'cpus':2,'memory_mb':3072,'timeout_seconds':360,'step_max':.025},
       'acceptance':{'end_displacement_and_selected_peeq_change':.01,'balance':.01},
       'source_sha256':{str(f.relative_to(ROOT)):file_digest(f) for f in sources}}
    write_json(folder/'protocol.json',p);return p


def run(folder,p,*,read_existing=False):
    for name,h in p['baseline_raw_sha256'].items():
        if file_digest(ROOT/name)!=h:raise InputError('Référence modifiée depuis préparation')
    for name,h in p['input_sha256'].items():
        if file_digest(folder/name)!=h:raise InputError('Entrée temporelle modifiée')
    meta=json.loads((folder/'calculix/run.json').read_text()) if read_existing else execute(folder,'calculix',Resources(cpus=2,memory_mb=3072,timeout_seconds=360))
    result={'schema_version':1,'execution':meta,'temporal_status':'not_evaluated','qualification_status':'not_evaluated',
            'spatial_convergence_status':'not_converged','read_existing':read_existing,'protocol_sha256':file_digest(folder/'protocol.json')}
    if meta['completed_without_solver_error']:
        try:
            if meta['image_id']!=p['baseline_image_id'] or meta['input_sha256']!={'panel.inp':p['input_sha256']['panel.inp']}:
                raise InputError('Provenance du calcul temporel incompatible')
            t=load_topology(folder)
            phases,fields=read_fields((folder/'calculix/panel.dat').read_text(),t,history=True,elements=p['selected_elements'],group='WATCH')
            a=assess(t,phases);reference=json.loads((folder/'baseline-fields.json').read_text())
            result.update(assessment=a,**analyze(t,a,phases,fields,p['baseline_assessment'],reference))
            write_json(folder/'phases.json',phases)
            (folder/'fields.json').write_text(json.dumps(fields,separators=(',',':'),allow_nan=False)+'\n')
        except (ValueError,OSError,KeyError) as exc:result['extraction_error']=str(exc)
    write_json(folder/'summary.json',result);return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    modes=parser.add_mutually_exclusive_group();modes.add_argument('--run',action='store_true');modes.add_argument('--read-existing',action='store_true')
    a=parser.parse_args()
    if a.read_existing:
        p=json.loads((a.out/'protocol.json').read_text())
        if p['id']!='PRO-6.3-TIME-STEP-v1':raise InputError('Protocole incompatible')
        archive_summary(a.out);result=run(a.out,p,read_existing=True)
    else:
        p=prepare(a.out)
        if not a.run:
            print('One temporal diagnostic prepared; no solver launched.');return 0
        result=run(a.out,p)
    return 0 if result['temporal_status']=='sampled_temporal_criterion_met' else 1


if __name__=='__main__':raise SystemExit(main())
