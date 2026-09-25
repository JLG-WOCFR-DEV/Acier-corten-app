#!/usr/bin/env python3
"""Locate plate plasticity with three bounded, output-only CalculiX variations."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from oxypanel.solid_plate_reference import mesh_and_load, calculix_deck, load_topology, read_solver, assess
from oxypanel.plate_fields import field_deck, read_fields, summarize
from oxypanel.mechanical_case import file_digest, write_json, Resources
from oxypanel.solver_runner import execute
from oxypanel.model import InputError
from run_solid_plate_reference import archive_summary

BASELINES={1:'pro73-plate-pilot-export-2026-09-25',2:'pro73-plate-pilot-export-2026-09-25',3:'pro74-plate-refinement-2026-09-25'}


def prepare(folder):
    folder.mkdir(parents=True,exist_ok=False);jobs=[]
    for level,mesh in enumerate([(4,4,2),(8,8,4),(12,12,6)],1):
        key=f'plastic-L{level}';base=ROOT/'artifacts'/BASELINES[level]/key
        proof=ROOT/'docs/verification'/('pro73-plate-pilot-2026-09-25' if level<3 else 'pro74-plate-refinement-2026-09-25')
        verification=json.loads((proof/'verification.json').read_text())
        hashes=verification['raw_artifact_hashes' if level<3 else 'raw_artifacts_sha256']
        baseline_hashes={}
        for relative in ['calculix/panel.dat','calculix/run.json']:
            path=base/relative;record=str(path.relative_to(ROOT))
            if file_digest(path)!=hashes.get(record):raise InputError('Sortie historique modifiée')
            baseline_hashes[record]=hashes[record]
        meta=json.loads((base/'calculix/run.json').read_text())
        if not meta['completed_without_solver_error']:raise InputError('Référence inachevée')
        t=mesh_and_load(mesh,4.)
        if calculix_deck(t)!=(base/'panel.inp').read_text() or file_digest(base/'panel.inp')!=meta['input_sha256']['panel.inp']:
            raise InputError('Entrée physique incompatible')
        phases=read_solver(base,'calculix',t)
        ends=[p for p in phases if p['time'] in (1.,2.)]
        sub=folder/key;sub.mkdir()
        (sub/'panel.inp').write_text(field_deck(t));write_json(sub/'topology.json',t)
        jobs.append({'id':key,'level':level,'mesh':mesh,'reference_end_phases':ends,
                     'baseline_raw_sha256':baseline_hashes,'baseline_image_id':meta['image_id'],
                     'input_sha256':{n:file_digest(sub/n) for n in ['panel.inp','topology.json']}})
    sources=[Path(__file__).resolve(),ROOT/'src/oxypanel/plate_fields.py',ROOT/'src/oxypanel/solid_plate_reference.py',
             ROOT/'src/oxypanel/bending_reference.py',ROOT/'src/oxypanel/solver_runner.py']
    p={'schema_version':1,'id':'PRO-6.3-PLATE-FIELDS-v1','jobs':jobs,
       'limits':{'max_runs':3,'cpus':2,'memory_mb':3072,'timeout_seconds':360},
       'source_sha256':{str(f.relative_to(ROOT)):file_digest(f) for f in sources}}
    write_json(folder/'protocol.json',p);return p


def run(folder,protocol,*,read_existing=False):
    results=[]
    for job in protocol['jobs']:
        sub=folder/job['id'];print(job['id'],flush=True)
        for name,digest in job['input_sha256'].items():
            if file_digest(sub/name)!=digest:raise InputError('Entrée de diagnostic modifiée')
        for name,digest in job['baseline_raw_sha256'].items():
            if file_digest(ROOT/name)!=digest:raise InputError('Référence modifiée depuis préparation')
        meta=json.loads((sub/'calculix/run.json').read_text()) if read_existing else execute(sub,'calculix',Resources(cpus=2,memory_mb=3072,timeout_seconds=360))
        row={'id':job['id'],'mesh':job['mesh'],'execution':meta}
        if meta['completed_without_solver_error']:
            try:
                if meta['image_id']!=job['baseline_image_id'] or meta['input_sha256']!={'panel.inp':job['input_sha256']['panel.inp']}:
                    raise InputError('Provenance incompatible avec le calcul historique')
                t=load_topology(sub);phases,fields=read_fields((sub/'calculix/panel.dat').read_text(),t)
                if phases!=job['reference_end_phases']:raise InputError('L’instrumentation a changé les états nodaux extrêmes')
                row.update(assessment=assess(t,phases),fields=summarize(fields),end_phases_identical=True)
                write_json(sub/'phases.json',phases)
                (sub/'fields.json').write_text(json.dumps(fields,separators=(',',':'),allow_nan=False)+'\n')
            except (ValueError,OSError,KeyError) as exc:row['extraction_error']=str(exc)
        results.append(row);write_json(folder/'progress.json',results)
        if 'fields' not in row:break
    summary={'schema_version':1,'results':results,'not_started':[j['id'] for j in protocol['jobs'][len(results):]],
             'execution_complete':len(results)==3 and all('fields' in r for r in results),
             'numerical_status':'diagnostic_only','convergence_status':'not_evaluated','qualification_status':'not_evaluated',
             'protocol_sha256':file_digest(folder/'protocol.json'),'read_existing':read_existing,
             'reader_sha256':file_digest(ROOT/'src/oxypanel/plate_fields.py')}
    write_json(folder/'summary.json',summary);return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group();mode.add_argument('--run',action='store_true');mode.add_argument('--read-existing',action='store_true')
    a=parser.parse_args()
    if a.read_existing:
        p=json.loads((a.out/'protocol.json').read_text())
        if p['id']!='PRO-6.3-PLATE-FIELDS-v1':raise InputError('Protocole incompatible')
        archive_summary(a.out);return 0 if run(a.out,p,read_existing=True)['execution_complete'] else 1
    p=prepare(a.out)
    if a.run:return 0 if run(a.out,p)['execution_complete'] else 1
    print('Three diagnostics prepared; no solver launched.');return 0


if __name__=='__main__':raise SystemExit(main())
