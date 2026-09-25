#!/usr/bin/env python3
"""Prepare, or explicitly run, a bounded fictitious strip bending campaign."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from oxypanel.bending_reference import Strip, assess, deck, read_phases, reference
from oxypanel.mechanical_case import Resources, file_digest, write_json
from oxypanel.model import InputError
from oxypanel.solver_runner import execute


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=False)
    base = Strip()
    moment = 1.25 * base.yield_moment_Nmm
    cases = [('elastic-1mm', base, .5*base.yield_moment_Nmm),
             ('plastic-1mm', base, moment),
             ('reverse-1mm', base, -moment),
             ('elastic-3mm', Strip(thickness_mm=3), moment)]
    # Refine the length and the thickness. Width remains fixed: this is not a
    # claim of full 3-D convergence. v1's 4096-element mesh exceeded 360 s.
    meshes = [(4,2,4), (8,2,8), (16,2,16)]
    jobs = []
    for name, strip, load in cases:
        for level, mesh in enumerate(meshes,1):
            sub = folder/f'{name}-L{level}'
            sub.mkdir()
            text, topology = deck(strip, load, mesh)
            (sub/'panel.inp').write_text(text)
            write_json(sub/'topology.json', topology)
            jobs.append({'id': sub.name, 'case': name, 'level': level, 'mesh': mesh,
                         'strip': asdict(strip), 'moment_Nmm': load, 'reference': reference(strip,load),
                         'deck_sha256': file_digest(sub/'panel.inp'),
                         'topology_sha256': file_digest(sub/'topology.json')})
    protocol = {
        'schema_version': 1, 'id': 'PRO-6.3-BENDING-v2',
        'description': 'Bande fictive en flexion pure, charge puis décharge. Aucun panneau réel qualifié.',
        'material': 'fictitious elastic-perfectly-plastic; Poisson=0; small strain; no NLGEOM',
        'element': 'C3D20R', 'manual': 'https://www.dhondt.de/ccx_2.20.pdf',
        'limits': {'cpus': 2, 'memory_mb': 3072, 'timeout_seconds_per_run': 360, 'max_runs': 12},
        'acceptance': {'field_error_over_yield_deflection': .05,
                       'nonzero_residual_relative_error': .05,
                       'force_error_over_yield_moment_div_thickness': .01,
                       'moment_error_over_yield_moment': .01,
                       'finest_tip_change_over_yield_deflection': .01,
                       'max_tip_change_over_yield_deflection_between_signed_cases': .01},
        'qualification_status': 'not_evaluated',
        'source_sha256': {str(p.relative_to(Path(__file__).resolve().parents[1])): file_digest(p)
                          for p in [Path(__file__).resolve(),
                                    Path(__file__).resolve().parents[1]/'src/oxypanel/bending_reference.py',
                                    Path(__file__).resolve().parents[1]/'src/oxypanel/solver_runner.py']},
        'jobs': jobs,
    }
    write_json(folder/'protocol.json', protocol)
    return protocol


def run(folder, protocol):
    results = []
    for job in protocol['jobs']:
        sub = folder/job['id']
        print(job['id'], flush=True)
        result = {'id': job['id'], 'case': job['case'], 'level': job['level']}
        meta = execute(sub, 'calculix', Resources(cpus=2,memory_mb=3072,timeout_seconds=360))
        result['execution'] = meta
        if meta['completed_without_solver_error']:
            try:
                topology = json.loads((sub/'topology.json').read_text())
                topology['nodes'] = {int(n): xyz for n,xyz in topology['nodes'].items()}
                phases = read_phases((sub/'calculix/panel.dat').read_text(), topology)
                write_json(sub/'phases.json', phases)
                result['assessment'] = assess(Strip(**job['strip']),job['moment_Nmm'],phases,topology)
            except (InputError, OSError, ValueError) as exc:
                result['extraction_error'] = str(exc)
        results.append(result)
        write_json(folder/'progress.json', results)
        if meta['execution_status'] in ('cancelled','timed_out'):
            # A cancellation must stop the campaign, not start the next job.
            break
    for job in protocol['jobs'][len(results):]:
        results.append({'id':job['id'], 'case':job['case'], 'level':job['level'],
                        'execution': {'execution_status':'not_started', 'completed_without_solver_error':False,
                                      'reason':'Campagne arrêtée après annulation ou expiration'}})
    studies = []
    for name in dict.fromkeys(job['case'] for job in protocol['jobs']):
        rows = [r for r in results if r['case'] == name]
        ready = len(rows) == 3 and all('assessment' in r and r['assessment']['reference_and_balance_pass'] for r in rows)
        study = {'case': name, 'numerical_status': 'insufficient', 'qualification_status': 'not_evaluated'}
        if ready:
            a,b = [r['assessment'] for r in rows[-2:]]
            scale = b['reference']['yield_tip_scale_mm']
            changes = {key: abs(a[key]-b[key])/scale for key in ['loaded_tip_z_mm','residual_tip_z_mm']}
            study.update(finest_changes_over_yield=changes,
                         numerical_status='satisfactory' if max(changes.values()) <= .01 else 'not_converged')
        studies.append(study)
    signed = [next(r for r in results if r['case'] == name and r['level'] == 3)
              for name in ('plastic-1mm','reverse-1mm')]
    sign_check = None
    if all('assessment' in r for r in signed):
        a,b = [r['assessment'] for r in signed]
        sign_check = max(abs(a[key]+b[key])/a['reference']['yield_tip_scale_mm']
                         for key in ['loaded_tip_z_mm','residual_tip_z_mm']) <= .01
    summary = {'schema_version': 1, 'protocol_sha256': file_digest(folder/'protocol.json'),
               'results': results, 'studies': studies, 'sign_inversion_pass': sign_check,
               'numerical_status': 'satisfactory' if sign_check and all(
                   s['numerical_status'] == 'satisfactory' for s in studies) else 'insufficient',
               'qualification_status': 'not_evaluated'}
    write_json(folder/'summary.json', summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='Nouveau dossier exclusivement')
    parser.add_argument('--run', action='store_true', help='Lancer explicitement les douze calculs Docker')
    args = parser.parse_args()
    protocol = prepare(args.out)
    if args.run:
        summary = run(args.out, protocol)
        print(summary['numerical_status'])
        return 0 if summary['numerical_status'] == 'satisfactory' else 1
    print(f'Protocole et 12 jeux d’entrée préparés : {args.out}; aucun calcul lancé.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
