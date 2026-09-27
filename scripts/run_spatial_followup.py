#!/usr/bin/env python3
"""PRO88: two predeclared runs, no retry and no global convergence claim."""
import argparse
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from oxypanel.mechanical_case import file_digest, write_json, Resources
from oxypanel.plate_spatial_followup import topology, deck
from oxypanel.plate_surface import split_displacements, payload
from oxypanel.plate_fields import read_fields, summarize
from oxypanel.plate_refinement import compare_levels
from oxypanel.solid_plate_reference import load_topology, assess
from oxypanel.solver_runner import execute
from oxypanel.model import InputError

BASE = ROOT/'artifacts/pro79-solid-surface-2026-09-25'
PROOF = ROOT/'docs/verification/pro79-solid-surface-2026-09-25/verification.json'
ID = 'PRO88-SPATIAL-STEP0025-v1'


def check(base, hashes):
    for name, expected in hashes.items():
        if file_digest(base/name) != expected:
            raise InputError(f'Empreinte incompatible : {name}')


def prepare(folder):
    recorded = json.loads(PROOF.read_text())['raw_artifacts_sha256']
    names = ('topology.json', 'panel.inp', 'protocol.json', 'summary.json',
             'calculix/run.json', 'calculix/panel.dat')
    reference = {str((BASE/n).relative_to(ROOT)): recorded[str((BASE/n).relative_to(ROOT))] for n in names}
    check(ROOT, reference)
    summary = json.loads((BASE/'summary.json').read_text())
    if summary['extraction_status'] != 'complete_compatible':
        raise InputError('Référence nodale incomplète')
    meta = json.loads((BASE/'calculix/run.json').read_text())
    t = load_topology(BASE)
    text, _ = split_displacements((BASE/'calculix/panel.dat').read_text(), t)
    selected = json.loads((BASE/'protocol.json').read_text())['selected_elements']
    phases, _ = read_fields(text, t, history=True, elements=selected, group='WATCH')
    folder.mkdir(parents=True, exist_ok=False)
    jobs = []
    for level, timeout in ((2, 480), (3, 600)):
        sub = folder/f'edge-{level}'
        sub.mkdir()
        t = topology(level)
        (sub/'panel.inp').write_text(deck(t))
        write_json(sub/'topology.json', t)
        jobs.append({'id': sub.name, 'level': level, 'elements': len(t['elements']),
                     'timeout_seconds': timeout,
                     'input_sha256': {n: file_digest(sub/n) for n in ('panel.inp','topology.json')}})
    source_names = ['scripts/run_spatial_followup.py']+['src/oxypanel/'+n+'.py' for n in
        ('plate_spatial_followup','graded_plate','plate_surface','plate_fields','plate_refinement',
         'solid_plate_reference','bending_reference','solver_runner','mechanical_case')]
    p = {'schema_version': 1, 'id': ID, 'reference_sha256': reference,
         'reference_assessment': assess(load_topology(BASE), phases), 'image_id': meta['image_id'],
         'source_sha256': {n:file_digest(ROOT/n) for n in source_names}, 'jobs': jobs,
         'limits': {'max_runs': 2, 'cpus': 2, 'memory_mb': 3072, 'total_timeout_seconds': 1080},
         'acceptance': {'loaded_and_residual_common_displacement': .01, 'balance': .01},
         'scope': 'outermost XY cells only, fixed inner cells and thickness mesh; no global convergence'}
    write_json(folder/'protocol.json', p)
    return p


def run(folder, p, *, read_existing=False):
    if p['id'] != ID or [(j['level'],j['timeout_seconds']) for j in p['jobs']] != [(2,480),(3,600)]:
        raise InputError('Protocole ou budget modifié')
    check(ROOT, p['reference_sha256'])
    if not read_existing:
        check(ROOT, p['source_sha256'])
        if any((folder/j['id']/'calculix').exists() for j in p['jobs']):
            raise InputError('Exécution déjà tentée ; utiliser uniquement --read-existing')
    rows = []
    levels = [(load_topology(BASE), p['reference_assessment'])]
    for job in p['jobs']:
        sub = folder/job['id']
        check(sub, job['input_sha256'])
        if read_existing and not (sub/'calculix/run.json').is_file():
            break
        print(job['id'], flush=True)
        meta = (json.loads((sub/'calculix/run.json').read_text()) if read_existing else
                execute(sub, 'calculix', Resources(cpus=2, memory_mb=3072, timeout_seconds=job['timeout_seconds'])))
        row = {'id':job['id'], 'execution':meta}
        if meta['completed_without_solver_error']:
            try:
                if meta['image_id'] != p['image_id'] or meta['input_sha256'] != {'panel.inp':job['input_sha256']['panel.inp']}:
                    raise InputError('Provenance solveur incompatible')
                t = load_topology(sub)
                text, blocks = split_displacements((sub/'calculix/panel.dat').read_text(), t)
                phases, fields = read_fields(text, t)
                a = assess(t, phases)
                if not a['balance_pass']:
                    raise InputError('Bilan mécanique insuffisant')
                scene = payload(t, phases, blocks, {'files_sha256':{n:file_digest(sub/n) for n in
                                 ('panel.inp','topology.json','calculix/run.json','calculix/panel.dat')}, 'image_id':meta['image_id']})
                write_json(sub/'surface.json', scene)
                write_json(sub/'phases.json', phases)
                row.update(assessment=a, fields=summarize(fields),
                           surface_sha256=file_digest(sub/'surface.json'),
                           surface_node_count=len(scene['surface']['node_ids']),
                           surface_triangles=len(scene['surface']['triangles']))
                levels.append((t,a))
            except (ValueError, OSError, KeyError) as exc:
                row['extraction_error'] = str(exc)
        rows.append(row)
        write_json(folder/'progress.json', rows)
        if 'assessment' not in row:
            break
    curve = compare_levels(levels) if len(levels) == 3 else None
    status = 'not_evaluated' if curve is None else ('edge_displacement_criterion_met'
        if curve['convergence_status'] == 'displacement_criterion_met' else 'not_converged')
    if curve:
        curve['convergence_status'] = status
    result = {'schema_version':1, 'protocol_sha256':file_digest(folder/'protocol.json'),
              'results':rows, 'not_started':[j['id'] for j in p['jobs'][len(rows):]],
              'curve':curve, 'edge_convergence_status':status,
              'global_spatial_convergence_status':'not_evaluated', 'qualification_status':'not_evaluated',
              'read_existing':read_existing, 'scope':p['scope']}
    write_json(folder/'study.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--run-prepared', action='store_true')
    mode.add_argument('--read-existing', action='store_true')
    a = parser.parse_args()
    if not (a.run_prepared or a.read_existing):
        prepare(a.out)
        print('Deux niveaux préparés, aucun solveur lancé.')
        return 0
    if (a.out/'study.json').exists():
        raise InputError('Étude déjà conservée ; aucune sortie écrasée')
    result = run(a.out, json.loads((a.out/'protocol.json').read_text()), read_existing=a.read_existing)
    return 0 if result['edge_convergence_status'] == 'edge_displacement_criterion_met' else 1


if __name__ == '__main__':
    raise SystemExit(main())
