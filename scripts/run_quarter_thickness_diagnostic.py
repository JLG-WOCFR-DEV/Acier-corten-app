"""PRO118: uniform thickness refinement of the final quarter, fixed XY and load step."""
import argparse
import copy
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'scripts'))
from run_quarter_time_diagnostic import fine_deck, csv_text
from run_quarter_edge_diagnostic import validate as validate_edge, expand
from run_quarter_plate_diagnostic import read, balances, deck as quarter_deck
from run_thread_diagnostic import ENVIRONMENT
from run_thickness_diagnostic import check
from analyze_common_nodal_fields import compare
from oxypanel.mechanical_case import file_digest, read_json, write_json, Resources
from oxypanel.bending_reference import OFFSETS
from oxypanel.plate_fields import summarize
from oxypanel.solid_plate_reference import load_topology
from oxypanel.solver_runner import execute
from oxypanel.model import InputError

ID = 'PRO118-QUARTER-THICKNESS-v1'
BASE = ROOT/'artifacts/pro117-quarter-edge-2026-09-27'
PROOF = ROOT/'docs/verification/pro117-quarter-edge/verification.json'
PROTOCOL = ROOT/'docs/mechanics/PRO118_QUARTER_THICKNESS_PROTOCOL.md'
LIMITS = {'cpus': 4, 'memory_mb': 6144, 'timeout_seconds': 1800}
TOLERANCE = .01


def mesh_axes(reference, x, z):
    """Bounded structured quarter; do not change the full-model mesher's limits."""
    if (len(x) != 15 or len(z) not in (9, 17) or x[0] != 0 or x[-1] != 10
            or z != [i/(len(z)-1)-.5 for i in range(len(z))]
            or any(not math.isfinite(v) for v in x+z)
            or any(b <= a for a, b in zip(x, x[1:]))):
        raise InputError('Axes hors du protocole de quart borné')
    nx, nz = len(x)-1, len(z)-1
    if nx*nx*nz > 3136:
        raise InputError('Budget de 3 136 éléments dépassé')
    doubled = lambda a: [v for lo, hi in zip(a, a[1:]) for v in (lo, (lo+hi)/2)]+[a[-1]]
    xx, zz = doubled(x), doubled(z)
    keys, nodes, elements, forces = {}, {}, [], {}
    for k in range(nz):
        for j in range(nx):
            for i in range(nx):
                conn = []
                for dx, dy, dz in OFFSETS:
                    key = (2*i+dx, 2*j+dy, 2*k+dz)
                    if key not in keys:
                        n = len(keys)+1
                        keys[key] = n
                        nodes[n] = [xx[key[0]], xx[key[1]], zz[key[2]]]
                    conn.append(keys[key])
                elements.append(conn)
                if k == nz-1:
                    area = (x[i+1]-x[i])*(x[j+1]-x[j])
                    for index in (4, 5, 6, 7, 12, 13, 14, 15):
                        weight = -area/12 if index < 8 else area/3
                        n = conn[index]
                        forces[n] = forces.get(n, 0.)-reference['pressure_MPa']*weight
    clamp = [n for n, p in nodes.items() if p[0] == 10 or p[1] == 10]
    symx = [n for n, p in nodes.items() if p[0] == 0 and n not in clamp]
    symy = [n for n, p in nodes.items() if p[1] == 0 and n not in clamp]
    t = copy.deepcopy(reference)
    t.pop('full_element_ids', None)  # no legacy full-element IDs on a refined grid
    t.update(nodes=nodes, elements=elements, force_z_N=forces, mesh=[nx, nx, nz],
        center=keys[(0, 0, nz)], root=sorted(set(clamp+symx+symy)), clamp=clamp,
        symmetry_x=symx, symmetry_y=symy,
        probes=[n for n, p in nodes.items() if p[2] == 0 and (p[0] == 0 or p[1] == 0)],
        grading={'vertex_axes_mm': [x, x, z], 'profile': 'quarter-structured-bounded'})
    return t


def refined(reference):
    x, y, z = reference['grading']['vertex_axes_mm']
    if (reference['mesh'] != [14, 14, 8] or x != y
            or z != [i/8-.5 for i in range(9)]):
        raise InputError('Maillage de référence inattendu')
    return mesh_axes(reference, x, [i/16-.5 for i in range(17)])


def baseline():
    p = read_json(BASE/'protocol.json')
    validate_edge(BASE, p)
    proof = read_json(PROOF)
    if proof['study_sha256'] != file_digest(BASE/'study.json'):
        raise InputError('Référence différente de sa preuve')
    s = read_json(BASE/'study.json')
    check(BASE, s['raw_artifacts_sha256'])
    if (s['extraction_status'] != 'complete' or not s['execution']['completed_without_solver_error']
            or s['comparison']['edge_sensitivity_status'] != 'edge_displacement_criterion_met'):
        raise InputError('Référence de bord non vérifiée')
    return s, p


def prepare(folder):
    s, old = baseline()
    t = refined(load_topology(BASE/'edge'))
    folder.mkdir(parents=True, exist_ok=False)
    candidate = folder/'thickness'
    candidate.mkdir()
    write_json(candidate/'topology.json', t)
    (candidate/'panel.inp').write_text(fine_deck(quarter_deck(t)))
    sources = set(old['source_sha256']) | {'scripts/run_quarter_thickness_diagnostic.py',
                                          'docs/mechanics/PRO118_QUARTER_THICKNESS_PROTOCOL.md'}
    p = {'id': ID, 'max_runs': 1, 'resources': LIMITS, 'solver_threads': 4, 'environment': ENVIRONMENT,
        'tolerance': TOLERANCE, 'elements': 3136, 'step': .0125, 'increments': 160,
        'image_id': s['execution']['image_id'], 'reference_study_sha256': file_digest(BASE/'study.json'),
        'reference_proof_sha256': file_digest(PROOF),
        'source_sha256': {n: file_digest(ROOT/n) for n in sorted(sources)},
        'input_sha256': {n: file_digest(candidate/n) for n in ('panel.inp', 'topology.json')}}
    write_json(folder/'protocol.json', p)
    return p


def validate(folder, p):
    if (p['id'] != ID or p['max_runs'] != 1 or p['resources'] != LIMITS or p['solver_threads'] != 4
            or p['environment'] != ENVIRONMENT or p['tolerance'] != TOLERANCE
            or p['step'] != .0125 or p['increments'] != 160 or p['elements'] != 3136):
        raise InputError('Protocole d’épaisseur modifié')
    check(ROOT, p['source_sha256'])
    check(folder/'thickness', p['input_sha256'])
    if file_digest(BASE/'study.json') != p['reference_study_sha256'] or file_digest(PROOF) != p['reference_proof_sha256']:
        raise InputError('Référence d’épaisseur modifiée')
    baseline()
    expected = refined(load_topology(BASE/'edge'))
    if load_topology(folder/'thickness') != expected or (folder/'thickness/panel.inp').read_text() != fine_deck(quarter_deck(expected)):
        raise InputError('Candidat différent du raffinement prévu')


def thickness_status(nodes):
    phases = nodes['phases']
    if len(phases) != 2 or [p['time'] for p in phases] != [1., 2.]:
        raise InputError('Deux fins de phase requises')
    errors = [p['all_common']['relative_vector_delta'] for p in phases]
    if any(not math.isfinite(v) or v < 0 for v in errors):
        raise InputError('Écarts de déplacement invalides')
    return 'thickness_displacement_criterion_met' if max(errors) <= TOLERANCE else 'insufficient'


def analyze(candidate):
    t0, u0, _, f0, steps0 = read(BASE/'edge')
    t1, u1, phases, f1, steps1 = read(candidate)
    if t1 != refined(t0):
        raise InputError('Raffinement différent du protocole')
    if steps0 != steps1 or steps1 != {'count': 160, 'max_actual_step': .0125}:
        raise InputError('Historique temporel différent')
    balance = balances(t1, phases, u1)
    nodes, rows = compare(expand(t0, u0), expand(t1, u1))
    if nodes['first_nodes'] != nodes['common_nodes'] or nodes['common_nodes'] != 28913:
        raise InputError('Positions de référence non conservées')
    return {'nodes': nodes, 'balance': balance, 'increments': steps1,
        'reference_fields': summarize(f0), 'candidate_fields': summarize(f1),
        'thickness_sensitivity_status': thickness_status(nodes),
        'scope': 'uniform Z refinement from 8 to 16 layers, fixed XY/load step; integration summaries are not pointwise comparisons'}, rows


def provenance(meta, p):
    if (meta['image_id'] != p['image_id'] or meta['resources'] != LIMITS
            or meta['solver_threads_requested'] != 4 or meta['execution_environment'] != ENVIRONMENT
            or meta['input_sha256'] != {'panel.inp': p['input_sha256']['panel.inp']}):
        raise InputError('Provenance d’épaisseur incompatible')


def run(folder):
    p = read_json(folder/'protocol.json')
    validate(folder, p)
    candidate = folder/'thickness'
    if (folder/'study.json').exists() or (candidate/'calculix').exists():
        raise InputError('Calcul déjà tenté ; aucune relance')
    meta = execute(candidate, 'calculix', Resources(**LIMITS), solver_threads=4)
    result = {'id': ID, 'execution': meta, 'protocol_sha256': file_digest(folder/'protocol.json'),
        'extraction_status': 'not_evaluated', 'global_spatial_convergence_status': 'not_evaluated',
        'qualification_status': 'not_evaluated', 'historical_full_pair_status': 'above_1_percent'}
    if meta['completed_without_solver_error']:
        try:
            validate(folder, p)
            provenance(meta, p)
            comparison, rows = analyze(candidate)
            with (folder/'common-nodes.csv').open('w', newline='') as stream:
                stream.write(csv_text(rows))
            result.update(extraction_status='complete', comparison=comparison)
        except (ValueError, OSError, KeyError) as exc:
            result.update(extraction_status='rejected', extraction_error=str(exc))
    result['raw_artifacts_sha256'] = {str(path.relative_to(folder)): file_digest(path)
        for path in sorted(folder.rglob('*')) if path.is_file()}
    write_json(folder/'study.json', result)
    return result


def verify(folder):
    p = read_json(folder/'protocol.json')
    validate(folder, p)
    study = read_json(folder/'study.json')
    check(folder, study['raw_artifacts_sha256'])
    meta = read_json(folder/'thickness/calculix/run.json')
    provenance(meta, p)
    if (study['id'] != ID or study['protocol_sha256'] != file_digest(folder/'protocol.json')
            or study['execution'] != meta or study['global_spatial_convergence_status'] != 'not_evaluated'
            or study['qualification_status'] != 'not_evaluated' or study['historical_full_pair_status'] != 'above_1_percent'):
        raise InputError('Résumé ou statut incompatible')
    if study['extraction_status'] == 'complete':
        if not meta['completed_without_solver_error']:
            raise InputError('Calcul non terminé')
        comparison, rows = analyze(folder/'thickness')
        if json.loads(json.dumps(comparison)) != study['comparison']:
            raise InputError('Réextraction différente du résumé')
        with (folder/'common-nodes.csv').open(newline='') as stream:
            if stream.read() != csv_text(rows):
                raise InputError('CSV différent de la réextraction')
    return {'study_sha256': file_digest(folder/'study.json'), 'solver_runs': 0,
        'execution_status': meta['execution_status'], 'extraction_status': study['extraction_status'],
        'summary_and_csv_recomputed': study['extraction_status'] == 'complete'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--run-prepared', action='store_true')
    modes.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    folder = args.out.resolve()
    result = verify(folder) if args.verify else run(folder) if args.run_prepared else prepare(folder)
    print(json.dumps(result if not args.run_prepared else {'extraction_status': result['extraction_status'],
        'thickness_sensitivity_status': result.get('comparison', {}).get('thickness_sensitivity_status')}, indent=2))
    if args.run_prepared and (result['extraction_status'] != 'complete'
            or result['comparison']['thickness_sensitivity_status'] != 'thickness_displacement_criterion_met'):
        sys.exit(1)
