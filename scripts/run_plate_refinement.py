#!/usr/bin/env python3
"""Third plate mesh only; verified historical raw results are never recomputed."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_solid_plate_reference import run as run_pilot, archive_summary
from oxypanel.mechanical_case import file_digest, write_json
from oxypanel.solid_plate_reference import (prepare as prepare_case, load_topology,
    read_solver, assess, mesh_and_load, calculix_deck, aster_decks)
from oxypanel.plate_refinement import compare_levels
from oxypanel.model import InputError

REFERENCE=ROOT/'docs/verification/pro73-plate-pilot-2026-09-25'


def historical_levels(folder,reference=REFERENCE):
    """Require the committed raw-output hashes, original inputs and current adapter agreement."""
    protocol=json.loads((reference/'protocol.json').read_text())
    verification=json.loads((reference/'verification.json').read_text())
    recorded_prefix='artifacts/pro73-plate-pilot-export-2026-09-25/'
    levels={};hashes={}
    for job in protocol['jobs']:
        sub=folder/job['case'];solver=job['solver']
        for name,digest in job['input_sha256'].items():
            if file_digest(sub/name)!=digest:raise InputError('Entrées historiques modifiées')
        expected=mesh_and_load(job['mesh'],job['pressure_MPa'])
        mail,comm,export=aster_decks(expected)
        for name,data in [('panel.inp',calculix_deck(expected)),('panel.mail',mail),('panel.comm',comm),('panel.export',export)]:
            if (sub/name).read_text()!=data:raise InputError('Adaptateur incompatible avec la référence')
        names=['run.json','panel.dat'] if solver=='calculix' else ['run.json','aster-displacements.txt','aster-reactions.txt']
        for name in names:
            relative=f"{job['case']}/{solver}/{name}"
            actual=file_digest(folder/relative)
            if verification['raw_artifact_hashes'].get(recorded_prefix+relative)!=actual:
                raise InputError('Sortie historique modifiée ou non enregistrée')
            hashes[relative]=actual
        meta=json.loads((sub/solver/'run.json').read_text())
        if not meta['completed_without_solver_error']:raise InputError('Calcul historique inutilisable')
        keys=['panel.inp'] if solver=='calculix' else ['panel.comm','panel.mail','panel.export']
        if meta['solver']!=solver or meta['input_sha256']!={k:job['input_sha256'][k] for k in keys}:
            raise InputError('Provenance historique incompatible')
        topology=load_topology(sub);result=assess(topology,read_solver(sub,solver,topology))
        levels[(job['load_case'],solver,job['level'])]=(topology,result)
    return levels,hashes


def prepare(folder,baseline):
    _,hashes=historical_levels(baseline)
    folder.mkdir(parents=True,exist_ok=False);jobs=[]
    for name,p in [('elastic',.2),('plastic',4.)]:
        key=f'{name}-L3';sub=folder/key;t=prepare_case(sub,(12,12,6),p)
        for solver in ('calculix','aster'):
            jobs.append({'case':key,'solver':solver,'level':3,'load_case':name,
                         'pressure_MPa':p,'mesh':[12,12,6],'elements':len(t['elements']),
                         'input_sha256':{name:file_digest(sub/name) for name in
                                         ['panel.inp','panel.mail','panel.comm','panel.export','topology.json']}})
    sources=[Path(__file__).resolve(),ROOT/'scripts/run_solid_plate_reference.py',
             ROOT/'src/oxypanel/solid_plate_reference.py',ROOT/'src/oxypanel/plate_refinement.py',
             ROOT/'src/oxypanel/bending_reference.py',ROOT/'src/oxypanel/solver_runner.py']
    protocol={'schema_version':1,'id':'PRO-6.3-PLATE-REFINEMENT-v1','jobs':jobs,
              'limits':{'max_runs':4,'cpus':2,'memory_mb':3072,'timeout_seconds':360},
              'acceptance':{'balance':.01,'mesh_field_change':.01,'two_solver_field_change':.05},
              'baseline':str(baseline.resolve()),'baseline_raw_sha256':hashes,
              'reference_sha256':{name:file_digest(REFERENCE/name) for name in ['protocol.json','verification.json']},
              'source_sha256':{str(p.relative_to(ROOT)):file_digest(p) for p in sources}}
    write_json(folder/'protocol.json',protocol);return protocol


def validate(folder,protocol):
    for name,digest in protocol['reference_sha256'].items():
        if file_digest(REFERENCE/name)!=digest:raise InputError('Preuves de référence modifiées')
    levels,hashes=historical_levels(Path(protocol['baseline']))
    if hashes!=protocol['baseline_raw_sha256']:raise InputError('Référence changée depuis préparation')
    for job in protocol['jobs']:
        for name,digest in job['input_sha256'].items():
            if file_digest(folder/job['case']/name)!=digest:raise InputError('Entrées du troisième niveau modifiées')
    return levels


def run(folder,protocol,*,resume=False):
    levels=validate(folder,protocol)
    result=run_pilot(folder,protocol,resume=resume)
    curves=[]
    for name in ('elastic','plastic'):
        for solver in ('calculix','aster'):
            row=next((r for r in result['results'] if r['case']==f'{name}-L3' and r['solver']==solver),None)
            if row is None or 'assessment' not in row:continue
            group=[levels[(name,solver,l)] for l in (1,2)]
            group.append((load_topology(folder/f'{name}-L3'),row['assessment']))
            curves.append({'load_case':name,'solver':solver,**compare_levels(group)})
    if len(curves)!=4:
        status='not_evaluated'
    elif any(c['convergence_status']!='displacement_criterion_met' for c in curves) or result['status']!='pilot_agreement':
        status='not_converged'
    else:status='displacement_criterion_met'
    study={'schema_version':1,'protocol_sha256':file_digest(folder/'protocol.json'),
           'new_runs':result,'curves':curves,'convergence_status':status,
           'qualification_status':'not_evaluated','reused_historical_runs':8}
    write_json(folder/'study.json',study);return study


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--baseline',type=Path)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--run',action='store_true');mode.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    if args.resume:
        protocol=json.loads((args.out/'protocol.json').read_text())
        if protocol['id']!='PRO-6.3-PLATE-REFINEMENT-v1':raise InputError('Protocole incompatible')
        if args.baseline is not None:parser.error('--baseline ne se combine pas avec --resume')
        validate(args.out,protocol);archive_summary(args.out)
        if (args.out/'study.json').exists():
            # Match the numbered summary archive, preserving study history too.
            indices=sorted(args.out.glob('summary-before-resume*.json'),key=lambda p:p.stat().st_mtime_ns)
            name=indices[-1].name.replace('summary','study',1)
            with (args.out/name).open('x') as out:out.write((args.out/'study.json').read_text())
        result=run(args.out,protocol,resume=True)
    else:
        if args.baseline is None:parser.error('--baseline est requis pour préparer')
        protocol=prepare(args.out,args.baseline)
        if not args.run:
            print('Third mesh prepared; no solver launched.');return 0
        result=run(args.out,protocol)
    return 0 if result['convergence_status']=='displacement_criterion_met' else 1


if __name__=='__main__':raise SystemExit(main())
