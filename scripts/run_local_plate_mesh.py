#!/usr/bin/env python3
"""Three one/factorial mesh-distribution diagnostics with immutable reference."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(Path(__file__).resolve().parent))
from oxypanel.graded_plate import graded_topology, compare_reference
from oxypanel.plate_fields import field_deck, read_fields, summarize
from oxypanel.solid_plate_reference import load_topology, assess
from oxypanel.mechanical_case import file_digest, write_json, Resources
from oxypanel.solver_runner import execute
from oxypanel.model import InputError
from run_solid_plate_reference import archive_summary

BASE=ROOT/'artifacts/pro75-plate-fields-2026-09-25/plastic-L3'
PROOF=ROOT/'docs/verification/pro75-plate-fields-2026-09-25/verification.json'


def baseline():
    hashes=json.loads(PROOF.read_text())['raw_artifacts_sha256'];verified={}
    for name in ('panel.inp','topology.json','calculix/run.json','calculix/panel.dat'):
        path=BASE/name;key=str(path.relative_to(ROOT))
        if file_digest(path)!=hashes.get(key):raise InputError('Référence uniforme modifiée')
        verified[key]=hashes[key]
    t=graded_topology('uniform')
    if field_deck(t)!=(BASE/'panel.inp').read_text():raise InputError('La référence physique a changé')
    meta=json.loads((BASE/'calculix/run.json').read_text())
    if not meta['completed_without_solver_error'] or meta['input_sha256']!={'panel.inp':file_digest(BASE/'panel.inp')}:
        raise InputError('Référence uniforme incomplète ou incompatible')
    phases,fields=read_fields((BASE/'calculix/panel.dat').read_text(),t)
    return t,assess(t,phases),summarize(fields),verified,meta['image_id']


def prepare(folder):
    t,a,f,hashes,image_id=baseline()
    folder.mkdir(parents=True,exist_ok=False);jobs=[]
    for profile in ('xy','z','xyz'):
        sub=folder/profile;sub.mkdir();topology=graded_topology(profile)
        (sub/'panel.inp').write_text(field_deck(topology));write_json(sub/'topology.json',topology)
        jobs.append({'id':profile,'input_sha256':{name:file_digest(sub/name) for name in ('panel.inp','topology.json')}})
    sources=[Path(__file__).resolve(),ROOT/'src/oxypanel/graded_plate.py',ROOT/'src/oxypanel/plate_fields.py',
             ROOT/'src/oxypanel/solid_plate_reference.py',ROOT/'src/oxypanel/plate_refinement.py',
             ROOT/'src/oxypanel/bending_reference.py',ROOT/'src/oxypanel/solver_runner.py']
    p={'schema_version':1,'id':'PRO-6.3-LOCAL-MESH-v1','jobs':jobs,'baseline_raw_sha256':hashes,'baseline_image_id':image_id,
       'baseline_assessment':a,'baseline_fields':f,
       'limits':{'max_runs':3,'cpus':2,'memory_mb':3072,'timeout_seconds':360},
       'source_sha256':{str(s.relative_to(ROOT)):file_digest(s) for s in sources}}
    write_json(folder/'protocol.json',p);return p


def run(folder,protocol,*,read_existing=False,reference_topology=None,
        comparison_scope='non-nested distribution diagnostic at constant element count'):
    for name,h in protocol['baseline_raw_sha256'].items():
        if file_digest(ROOT/name)!=h:raise InputError('Référence modifiée depuis préparation')
    reference=(reference_topology if reference_topology is not None else graded_topology('uniform'),protocol['baseline_assessment']);results=[]
    for job in protocol['jobs']:
        sub=folder/job['id'];print(job['id'],flush=True)
        for name,h in job['input_sha256'].items():
            if file_digest(sub/name)!=h:raise InputError('Entrée graduée modifiée')
        if read_existing and not (sub/'calculix/run.json').is_file():break
        meta=json.loads((sub/'calculix/run.json').read_text()) if read_existing else execute(sub,'calculix',Resources(cpus=2,memory_mb=3072,timeout_seconds=360))
        row={'id':job['id'],'execution':meta}
        if meta['completed_without_solver_error']:
            try:
                if meta['image_id']!=protocol['baseline_image_id'] or meta['input_sha256']!={'panel.inp':job['input_sha256']['panel.inp']}:
                    raise InputError('Provenance solveur incompatible')
                t=load_topology(sub);phases,fields=read_fields((sub/'calculix/panel.dat').read_text(),t)
                a=assess(t,phases)
                row.update(assessment=a,fields=summarize(fields),grading=t['grading'],
                           comparison=compare_reference(reference,t,a,scope=comparison_scope))
                write_json(sub/'phases.json',phases)
                (sub/'fields.json').write_text(json.dumps(fields,separators=(',',':'),allow_nan=False)+'\n')
            except (OSError,ValueError,KeyError) as exc:row['extraction_error']=str(exc)
        results.append(row);write_json(folder/'progress.json',results)
        if 'fields' not in row:break
    s={'schema_version':1,'protocol_sha256':file_digest(folder/'protocol.json'),'results':results,
       'not_started':[j['id'] for j in protocol['jobs'][len(results):]],
       'execution_complete':bool(protocol['jobs']) and len(results)==len(protocol['jobs']) and all('fields' in r for r in results),
       'numerical_status':'diagnostic_only','convergence_status':'not_evaluated','qualification_status':'not_evaluated',
       'read_existing':read_existing}
    write_json(folder/'summary.json',s);return s


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    modes=parser.add_mutually_exclusive_group();modes.add_argument('--run',action='store_true');modes.add_argument('--read-existing',action='store_true')
    a=parser.parse_args()
    if a.read_existing:
        p=json.loads((a.out/'protocol.json').read_text())
        if p['id']!='PRO-6.3-LOCAL-MESH-v1':raise InputError('Protocole incompatible')
        archive_summary(a.out);return 0 if run(a.out,p,read_existing=True)['execution_complete'] else 1
    p=prepare(a.out)
    if a.run:return 0 if run(a.out,p)['execution_complete'] else 1
    print('Three local distributions prepared; no solver launched.');return 0


if __name__=='__main__':raise SystemExit(main())
