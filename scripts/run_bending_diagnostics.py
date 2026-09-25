#!/usr/bin/env python3
"""Three fixed diagnostics of the refused strip reference, not a new qualification."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oxypanel.bending_reference import Strip, assess, deck, read_phases, section_quadrature
from oxypanel.mechanical_case import Resources, file_digest, write_json
from oxypanel.model import InputError
from oxypanel.solver_runner import execute


def verified_baseline(folder):
    strip = Strip()
    moment = 1.25*strip.yield_moment_Nmm
    text,topology = deck(strip,moment,(16,2,16))
    expected = hashlib.sha256(text.encode()).hexdigest()
    meta = json.loads((folder/'calculix/run.json').read_text())
    if (file_digest(folder/'panel.inp') != expected or meta.get('input_sha256',{}).get('panel.inp') != expected
            or meta.get('execution_status') != 'completed' or not meta.get('completed_without_solver_error')
            or not meta.get('image_id')):
        raise InputError('La référence existante ne correspond pas au cas attendu ou a échoué')
    phases = read_phases((folder/'calculix/panel.dat').read_text(),topology)
    if phases != json.loads((folder/'phases.json').read_text()):
        raise InputError('Le résultat existant et ses incréments enregistrés divergent')
    return {'id':'baseline-5mm-midline','origin':'existing_run_rechecked_no_new_solve',
            'source_folder':str(folder.resolve()),'execution':meta,
            'source_sha256':{name:file_digest(folder/name) for name in
                             ['panel.inp','calculix/run.json','calculix/panel.dat','phases.json']},
            'assessment':assess(strip,moment,phases,topology)}


def prepare(folder, baseline_folder):
    baseline = verified_baseline(baseline_folder)
    folder.mkdir(parents=True,exist_ok=False)
    specifications = [('width-mesh-4',Strip(),(16,4,16),'midline'),
                      ('root-center',Strip(),(16,2,16),'center'),
                      ('narrow-1mm',Strip(width_mm=1),(16,2,16),'midline')]
    jobs = []
    for name,strip,mesh,support in specifications:
        sub=folder/name;sub.mkdir()
        moment=1.25*strip.yield_moment_Nmm
        text,topology=deck(strip,moment,mesh,root_vertical=support)
        (sub/'panel.inp').write_text(text)
        write_json(sub/'topology.json',topology)
        jobs.append({'id':name,'strip':asdict(strip),'mesh':mesh,'root_vertical':support,
                     'moment_Nmm':moment,'deck_sha256':file_digest(sub/'panel.inp'),
                     'topology_sha256':file_digest(sub/'topology.json')})
    root=Path(__file__).resolve().parents[1]
    protocol={'schema_version':1,'id':'PRO-6.3-D1-v1','baseline':baseline,'jobs':jobs,
              'limits':{'max_runs':3,'cpus':2,'memory_mb':3072,'timeout_seconds':360},
              'reference_criteria':'unchanged from PRO-6.3-BENDING-v2; isolated diagnostics, no convergence claim',
              'qualification_status':'not_evaluated',
              'source_sha256':{str(p.relative_to(root)):file_digest(p) for p in
                               [Path(__file__).resolve(),root/'src/oxypanel/bending_reference.py',root/'src/oxypanel/solver_runner.py']},
              'section_quadrature':[section_quadrature(Strip(),1.25*Strip().yield_moment_Nmm,n)
                                    for n in (4,8,16,32,64)]}
    write_json(folder/'protocol.json',protocol)
    return protocol


def run(folder,protocol):
    rows=[]
    for job in protocol['jobs']:
        sub=folder/job['id']
        if file_digest(sub/'panel.inp') != job['deck_sha256'] or file_digest(sub/'topology.json') != job['topology_sha256']:
            raise InputError('Entrée modifiée après fixation du protocole')
        print(job['id'],flush=True)
        meta=execute(sub,'calculix',Resources(cpus=2,memory_mb=3072,timeout_seconds=360))
        row={'id':job['id'],'execution':meta}
        if meta['completed_without_solver_error']:
            try:
                topology=json.loads((sub/'topology.json').read_text())
                topology['nodes']={int(n):point for n,point in topology['nodes'].items()}
                phases=read_phases((sub/'calculix/panel.dat').read_text(),topology)
                write_json(sub/'phases.json',phases)
                row['assessment']=assess(Strip(**job['strip']),job['moment_Nmm'],phases,topology)
                row['residual_change_from_baseline_mm']=(row['assessment']['residual_tip_z_mm']-
                                                        protocol['baseline']['assessment']['residual_tip_z_mm'])
            except (OSError,ValueError,InputError) as exc:
                row['extraction_error']=str(exc)
        rows.append(row)
        write_json(folder/'progress.json',rows)
        if meta['execution_status'] in ('cancelled','timed_out'):
            break
    summary={'schema_version':1,'protocol_sha256':file_digest(folder/'protocol.json'),'results':rows,
             'not_started':[j['id'] for j in protocol['jobs'][len(rows):]],
             'execution_complete':len(rows)==3 and all('assessment' in r for r in rows),
             'numerical_status':'diagnostic_only','qualification_status':'not_evaluated'}
    write_json(folder/'summary.json',summary)
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--baseline',type=Path,required=True,help='Dossier plastic-1mm-L3 original, avec sorties CalculiX')
    parser.add_argument('--run',action='store_true')
    args=parser.parse_args()
    protocol=prepare(args.out,args.baseline)
    if args.run:
        summary=run(args.out,protocol)
        return 0 if summary['execution_complete'] else 1
    print('Trois diagnostics préparés ; aucun solveur lancé.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
