#!/usr/bin/env python3
"""Bounded two-solver pilot on a clamped square plate; no qualification verdict."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oxypanel.solid_plate_reference import prepare as prepare_case, load_topology, read_solver, assess
from oxypanel.mechanical_case import Resources, file_digest, write_json
from oxypanel.solver_runner import execute


def prepare(folder):
    folder.mkdir(parents=True,exist_ok=False);jobs=[]
    for level,mesh in enumerate([(4,4,2),(8,8,4)],1):
        for name,pressure in [('elastic',.2),('plastic',4.)]:
            key=f'{name}-L{level}';sub=folder/key
            topology=prepare_case(sub,mesh,pressure)
            for solver in ('calculix','aster'):
                jobs.append({'case':key,'solver':solver,'level':level,'load_case':name,
                             'pressure_MPa':pressure,'mesh':mesh,'elements':len(topology['elements']),
                             'input_sha256':{p:file_digest(sub/p) for p in
                                             ['panel.inp','panel.mail','panel.comm','panel.export','topology.json']}})
    root=Path(__file__).resolve().parents[1]
    sources=[Path(__file__).resolve(),root/'src/oxypanel/solid_plate_reference.py',
             root/'src/oxypanel/bending_reference.py',root/'src/oxypanel/solver_runner.py']
    protocol={'schema_version':1,'id':'PRO-6.3-PLATE-PILOT-v1','jobs':jobs,
              'limits':{'max_runs':8,'cpus':2,'memory_mb':3072,'timeout_seconds':360},
              'acceptance':{'balance':.01,'two_solver_peak_and_residual_fields':.05,
                            'elastic_residual_abs_mm':1e-6,'plastic_min_residual_abs_mm':1e-5},
              'convergence_status':'not_evaluated','qualification_status':'not_evaluated',
              'source_sha256':{str(p.relative_to(root)):file_digest(p) for p in sources}}
    write_json(folder/'protocol.json',protocol)
    return protocol


def compare(results,protocol):
    comparisons=[]
    for case in dict.fromkeys(j['case'] for j in protocol['jobs']):
        rows=[r for r in results if r['case']==case]
        result={'case':case,'status':'incomplete','convergence_status':'not_evaluated',
                'qualification_status':'not_evaluated'}
        if len(rows)==2 and all('assessment' in r for r in rows):
            a,b=[r['assessment'] for r in rows];errors={}
            for name in ('loaded_probe_z_mm','residual_probe_z_mm'):
                scale=max(max(abs(x) for x in a[name]),max(abs(x) for x in b[name]),1e-6)
                errors[name]=max(abs(x-y) for x,y in zip(a[name],b[name]))/scale
            is_elastic=case.startswith('elastic')
            behavior=all(r['assessment']['center_loaded_z_mm']<0 and (
                abs(r['assessment']['center_residual_z_mm'])<=1e-6 if is_elastic else
                r['assessment']['center_residual_z_mm'] < -1e-5) for r in rows)
            result.update(relative_field_differences=errors,expected_behavior_pass=behavior,
                          status='agreement' if behavior and a['balance_pass'] and b['balance_pass'] and
                          max(errors.values())<=.05 else 'insufficient')
        comparisons.append(result)
    return comparisons


def run(folder,protocol, *, resume=False):
    results=[]
    for job in protocol['jobs']:
        print(job['case'],job['solver'],flush=True);sub=folder/job['case']
        if any(file_digest(sub/p)!=digest for p,digest in job['input_sha256'].items()):
            raise ValueError('Entrées de plaque modifiées')
        existing=sub/job['solver']/'run.json'
        reused=resume and existing.is_file()
        if reused:
            meta=json.loads(existing.read_text())
            keys=['panel.inp'] if job['solver']=='calculix' else ['panel.comm','panel.mail','panel.export']
            if (meta.get('solver')!=job['solver'] or meta.get('input_sha256')!={p:job['input_sha256'][p] for p in keys}):
                raise ValueError('Ancien résultat incompatible avec les entrées du protocole')
        else:
            meta=execute(sub,job['solver'],Resources(cpus=2,memory_mb=3072,timeout_seconds=360))
        result={'case':job['case'],'solver':job['solver'],'execution':meta,'reused_existing_execution':reused}
        if meta['completed_without_solver_error']:
            try:
                topology=load_topology(sub);phases=read_solver(sub,job['solver'],topology)
                write_json(sub/(job['solver']+'-phases.json'),phases)
                result['assessment']=assess(topology,phases)
            except (ValueError,OSError,KeyError,TypeError) as exc:
                result['extraction_error']=str(exc)
        results.append(result);write_json(folder/'progress.json',results)
        if 'assessment' not in result:
            break
    comparisons=compare(results,protocol)
    summary={'schema_version':1,'protocol_sha256':file_digest(folder/'protocol.json'),
             'results':results,'comparisons':comparisons,'not_started':protocol['jobs'][len(results):],
             'status':'pilot_agreement' if all(c['status']=='agreement' for c in comparisons) else 'insufficient',
             'convergence_status':'not_evaluated','qualification_status':'not_evaluated',
             'reader_sha256':file_digest(Path(__file__).resolve().parents[1]/'src/oxypanel/solid_plate_reference.py')}
    write_json(folder/'summary.json',summary)
    return summary


def archive_summary(folder):
    previous=(folder/'summary.json').read_text()
    for index in range(1,10001):
        suffix='' if index==1 else f'-{index:03d}'
        try:
            with (folder/f'summary-before-resume{suffix}.json').open('x') as out:out.write(previous)
            return
        except FileExistsError:
            continue
    raise ValueError('Trop de reprises archivées')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group();mode.add_argument('--run',action='store_true');mode.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    if args.resume:
        protocol=json.loads((args.out/'protocol.json').read_text())
        expected=[(f'{name}-L{level}',solver) for level in (1,2) for name in ('elastic','plastic') for solver in ('calculix','aster')]
        if protocol.get('id')!='PRO-6.3-PLATE-PILOT-v1' or [(j['case'],j['solver']) for j in protocol['jobs']]!=expected:
            raise ValueError('Protocole incompatible')
        archive_summary(args.out)
        return 0 if run(args.out,protocol,resume=True)['status']=='pilot_agreement' else 1
    protocol=prepare(args.out)
    if args.run:
        return 0 if run(args.out,protocol)['status']=='pilot_agreement' else 1
    print('Pilot prepared; no solver launched.')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
