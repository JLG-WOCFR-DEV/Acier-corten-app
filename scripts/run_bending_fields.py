#!/usr/bin/env python3
"""Inspect transverse stress and plastic strain in two bounded strip experiments."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oxypanel.bending_reference import Strip, assess
from oxypanel.bending_fields import field_deck, read_fields, field_summary
from oxypanel.mechanical_case import Resources, file_digest, write_json
from oxypanel.model import InputError
from oxypanel.solver_runner import execute


def prepare(folder):
    folder.mkdir(parents=True,exist_ok=False)
    jobs=[]
    for name,width in [('original-5mm',5.),('thin-width-0.1mm',.1)]:
        sub=folder/name;sub.mkdir();strip=Strip(width_mm=width)
        moment=1.25*strip.yield_moment_Nmm
        text,topology=field_deck(strip,moment)
        (sub/'panel.inp').write_text(text);write_json(sub/'topology.json',topology)
        jobs.append({'id':name,'strip':asdict(strip),'moment_Nmm':moment,'mesh':[16,2,16],
                     'deck_sha256':file_digest(sub/'panel.inp'),'topology_sha256':file_digest(sub/'topology.json')})
    root=Path(__file__).resolve().parents[1]
    sources=[Path(__file__).resolve(),root/'src/oxypanel/bending_reference.py',
             root/'src/oxypanel/bending_fields.py',root/'src/oxypanel/solver_runner.py']
    protocol={'schema_version':1,'id':'PRO-6.3-D2-v1','jobs':jobs,
              'limits':{'max_runs':2,'cpus':2,'memory_mb':3072,'timeout_seconds':360},
              'meaning':'Same M/My=1.25; two widths, not the same applied moment. Stress diagnostics only.',
              'source_sha256':{str(p.relative_to(root)):file_digest(p) for p in sources},
              'qualification_status':'not_evaluated'}
    write_json(folder/'protocol.json',protocol)
    return protocol


def run(folder,protocol, *, read_existing=False):
    results=[]
    for job in protocol['jobs']:
        sub=folder/job['id'];print(job['id'],flush=True)
        if file_digest(sub/'panel.inp')!=job['deck_sha256'] or file_digest(sub/'topology.json')!=job['topology_sha256']:
            raise InputError('Entrée de diagnostic modifiée')
        meta=(json.loads((sub/'calculix/run.json').read_text()) if read_existing else
              execute(sub,'calculix',Resources(cpus=2,memory_mb=3072,timeout_seconds=360)))
        row={'id':job['id'],'execution':meta}
        if meta['completed_without_solver_error']:
            try:
                if meta.get('input_sha256',{}).get('panel.inp') != job['deck_sha256']:
                    raise InputError('Le résultat solveur appartient à une autre entrée')
                row['dat_sha256']=file_digest(sub/'calculix/panel.dat')
                topology=json.loads((sub/'topology.json').read_text())
                topology['nodes']={int(n):xyz for n,xyz in topology['nodes'].items()}
                phases,fields=read_fields((sub/'calculix/panel.dat').read_text(),topology)
                write_json(sub/'phases.json',phases)
                write_json(sub/'fields.json',fields)
                row['assessment']=assess(Strip(**job['strip']),job['moment_Nmm'],phases,topology)
                row['fields']=field_summary(fields)
            except (OSError,ValueError,InputError) as exc:
                row['extraction_error']=str(exc)
        results.append(row);write_json(folder/'progress.json',results)
        if meta['execution_status'] in ('cancelled','timed_out'):
            break
    summary={'schema_version':1,'protocol_sha256':file_digest(folder/'protocol.json'),'results':results,
             'not_started':[j['id'] for j in protocol['jobs'][len(results):]],
             'execution_complete':len(results)==2 and all('fields' in r for r in results),
             'numerical_status':'diagnostic_only','qualification_status':'not_evaluated',
             'read_existing':read_existing,
             'reader_sha256':file_digest(Path(__file__).resolve().parents[1]/'src/oxypanel/bending_fields.py')}
    write_json(folder/'summary.json',summary)
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--run',action='store_true')
    mode.add_argument('--read-existing',action='store_true',help='Relire les sorties présentes sans aucun solveur')
    args=parser.parse_args()
    if args.read_existing:
        protocol=json.loads((args.out/'protocol.json').read_text())
        if protocol.get('id')!='PRO-6.3-D2-v1' or [j['id'] for j in protocol['jobs']]!=['original-5mm','thin-width-0.1mm']:
            raise InputError('Protocole de diagnostic incompatible')
        # Preserve the first extraction failure. A second reread must use a new
        # explicitly named analysis instead of overwriting this history.
        original_summary=(args.out/'summary.json').read_text()
        with (args.out/'summary-before-reread.json').open('x') as archive:
            archive.write(original_summary)
        return 0 if run(args.out,protocol,read_existing=True)['execution_complete'] else 1
    protocol=prepare(args.out)
    if args.run:
        return 0 if run(args.out,protocol)['execution_complete'] else 1
    print('Deux diagnostics de champs préparés ; aucun solveur lancé.')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
