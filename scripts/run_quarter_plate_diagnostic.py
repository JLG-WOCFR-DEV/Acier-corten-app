"""PRO115: one quarter/full equivalence experiment, no convergence promotion."""
import argparse
import copy
import csv
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'scripts'))
from verify_combined_threads_diagnostic import verify_combined_threads
from run_thickness_diagnostic import check
from run_thread_diagnostic import ENVIRONMENT
from analyze_common_nodal_fields import compare, coordinates
from oxypanel.mechanical_case import file_digest, read_json, write_json, Resources
from oxypanel.model import InputError
from oxypanel.solid_plate_reference import load_topology, cross
from oxypanel.plate_spatial_followup import deck as full_deck
from oxypanel.plate_surface import split_displacements
from oxypanel.plate_fields import read_fields
from oxypanel.plate_thickness_diagnostic import accepted_steps
from oxypanel.solver_runner import execute

ID = 'PRO115-QUARTER-v1'
BASE = ROOT/'artifacts/pro113-combined-threads-2026-09-27'
PROOF = ROOT/'docs/verification/pro113-combined-threads/verification.json'
PROTOCOL = ROOT/'docs/mechanics/PRO115_QUARTER_PROTOCOL.md'
LIMITS = {'cpus': 4, 'memory_mb': 3072, 'timeout_seconds': 600}
TOLERANCE = 1e-4


def quarter(full):
    if (full['mesh'] != [26, 26, 8] or len(full['elements']) != 5408
            or (full['pressure_MPa'], full['young_MPa'], full['poisson'], full['yield_MPa']) != (4., 210000., 0., 250.)):
        raise InputError('Référence complète différente du protocole')
    elements, ids = [], []
    for eid, conn in enumerate(full['elements'], 1):
        if all(full['nodes'][n][0] >= 0 and full['nodes'][n][1] >= 0 for n in conn):
            elements.append(conn)
            ids.append(eid)
    if len(elements) != 1352:
        raise InputError('Quart non conforme au maillage complet')
    used = {n for conn in elements for n in conn}
    nodes = {n: xyz for n, xyz in full['nodes'].items() if n in used}
    clamp = [n for n, p in nodes.items() if p[0] == 10 or p[1] == 10]
    symx = [n for n, p in nodes.items() if p[0] == 0 and n not in clamp]
    symy = [n for n, p in nodes.items() if p[1] == 0 and n not in clamp]
    forces = {}
    for conn in elements:
        low, high = nodes[conn[0]], nodes[conn[6]]
        if high[2] == .5:
            area = (high[0]-low[0])*(high[1]-low[1])
            for index in (4, 5, 6, 7, 12, 13, 14, 15):
                weight = -area/12 if index < 8 else area/3
                node = conn[index]
                forces[node] = forces.get(node, 0.)-full['pressure_MPa']*weight
    t = copy.deepcopy(full)
    t.update(nodes=nodes, elements=elements, mesh=[13, 13, 8], force_z_N=forces,
        root=sorted(set(clamp+symx+symy)), probes=[n for n in full['probes'] if n in used],
        clamp=clamp, symmetry_x=symx, symmetry_y=symy, full_element_ids=ids,
        domain='quarter X>=0 Y>=0; full thickness; ROOT collects all constrained nodes',
        grading={'vertex_axes_mm': [[v for v in axis if v >= 0] if i < 2 else axis
            for i, axis in enumerate(full['grading']['vertex_axes_mm'])]})
    return t


def deck(t):
    text = full_deck(t)
    if text.count('*BOUNDARY\nROOT, 1, 3\n') != 1:
        raise InputError('Carte d’appui historique inattendue')
    groups = []
    for name, members in (('CLAMP', t['clamp']), ('SYMX', t['symmetry_x']), ('SYMY', t['symmetry_y'])):
        if not members:
            raise InputError('Groupe d’appui vide')
        groups.append('*NSET, NSET='+name)
        groups.extend(', '.join(map(str, members[i:i+12])) for i in range(0, len(members), 12))
    return text.replace('*BOUNDARY\nROOT, 1, 3\n', '\n'.join(groups)+
        '\n*BOUNDARY\nCLAMP, 1, 3\nSYMX, 1, 1\nSYMY, 2, 2\n')


def read(folder):
    t = load_topology(folder)
    text, blocks = split_displacements((folder/'calculix/panel.dat').read_text(), t)
    phases, fields = read_fields(text, t)
    steps = accepted_steps((folder/'calculix/panel.sta').read_text())
    return t, blocks, phases, fields, steps


def balances(t, phases, blocks):
    load = [0., 0., math.fsum(t['force_z_N'].values())]
    moments = [cross(t['nodes'][n], [0., 0., f]) for n, f in t['force_z_N'].items()]
    moment = [math.fsum(v[i] for v in moments) for i in range(3)]
    if not math.isclose(load[2], -400., abs_tol=1e-9):
        raise InputError('Résultante du quart différente de -400 N')
    errors = []
    for phase in phases:
        factor = 1. if phase['time'] == 1. else 0.
        u = blocks[phase['time']]
        for group, axes in (('clamp', (0, 1, 2)), ('symmetry_x', (0,)), ('symmetry_y', (1,))):
            if any(abs(u[n][a]) > 1e-12 for n in t[group] for a in axes):
                raise InputError('Déplacement sur un degré de liberté contraint')
        fe = math.hypot(*(a+factor*b for a, b in zip(phase['root_force_N'], load)))/400.
        me = math.hypot(*(a+factor*b for a, b in zip(phase['root_moment_Nmm'], moment)))/(400.*20.)
        if max(fe, me) > .01:
            raise InputError('Bilan du quart insuffisant')
        errors.append({'time': phase['time'], 'force_error': fe, 'moment_error': me})
    return {'load_force_N': load, 'load_moment_Nmm': moment, 'phases': errors}


def mirrored_displacements(full, t, blocks):
    index = coordinates(t, blocks)
    reflected = {}
    for time in (1., 2.):
        rows = {}
        for n, (x, y, z) in full['nodes'].items():
            key = tuple(round(v, 9) for v in (abs(x), abs(y), z))
            if key not in index:
                raise InputError('Nœud du modèle complet non couvert par le quart')
            ux, uy, uz = blocks[time][index[key]]
            rows[n] = [ux if x >= 0 else -ux, uy if y >= 0 else -uy, uz]
        reflected[time] = rows
    return reflected


def compare_integration(full_fields, quarter_fields):
    if [p['time'] for p in full_fields] != [1., 2.] or [p['time'] for p in quarter_fields] != [1., 2.]:
        raise InputError('Phases incompatibles')
    output = []
    for a, b in zip(full_fields, quarter_fields):
        index = {tuple(round(v, 9) for v in p['xyz_mm']): p for p in b['points']}
        if not index or len(index) != len(b['points']) or len(a['points']) != 4*len(index):
            raise InputError('Couverture des points de Gauss incompatible')
        stress_delta = peeq_delta = 0.
        peeq_scale = max(1e-10, max(p['peeq'] for p in a['points']+b['points']))
        hits = {}
        for p in a['points']:
            x, y, z = p['xyz_mm']
            key = tuple(round(v, 9) for v in (abs(x), abs(y), z))
            if key not in index:
                raise InputError('Point de Gauss non couvert par réflexion')
            q = index[key]
            hits[key] = hits.get(key, 0)+1
            sx, sy = (-1 if x < 0 else 1), (-1 if y < 0 else 1)
            reflected = [v*s for v, s in zip(q['stress_MPa'], (1, 1, 1, sx*sy, sx, sy))]
            if len(reflected) != 6 or len(p['stress_MPa']) != 6:
                raise InputError('Tenseur de contraintes incomplet')
            if not all(math.isfinite(v) for v in reflected+p['stress_MPa']+[p['peeq'], q['peeq']]):
                raise InputError('Champ non fini')
            stress_delta = max(stress_delta, max(abs(u-v) for u, v in zip(p['stress_MPa'], reflected)))
            peeq_delta = max(peeq_delta, abs(p['peeq']-q['peeq']))
        if set(hits) != set(index) or any(count != 4 for count in hits.values()):
            raise InputError('Réflexion des points de Gauss non bijective par quadrant')
        output.append({'time': a['time'], 'full_points': len(a['points']), 'quarter_points': len(index),
            'max_stress_component_delta_over_yield': stress_delta/250.,
            'max_relative_peeq_delta': peeq_delta/peeq_scale})
    return output


def baseline():
    proof = read_json(PROOF)
    if verify_combined_threads(BASE) != proof or proof['extraction_status'] != 'complete':
        raise InputError('Preuve PRO113 incompatible')
    return read_json(BASE/'study.json')


def prepare(folder):
    source = baseline()
    full = load_topology(BASE/'interior')
    t = quarter(full)
    folder.mkdir(parents=True, exist_ok=False)
    candidate = folder/'quarter'
    candidate.mkdir()
    write_json(candidate/'topology.json', t)
    (candidate/'panel.inp').write_text(deck(t))
    sources = set(read_json(BASE/'protocol.json')['source_sha256'])
    sources.update(('scripts/run_quarter_plate_diagnostic.py', 'docs/mechanics/PRO115_QUARTER_PROTOCOL.md'))
    sources.add('src/oxypanel/plate_time_history.py')
    p = {'id': ID, 'max_runs': 1, 'resources': LIMITS, 'solver_threads': 4,
        'environment': ENVIRONMENT, 'tolerance': TOLERANCE, 'image_id': source['execution']['image_id'],
        'full_study_sha256': file_digest(BASE/'study.json'), 'full_proof_sha256': file_digest(PROOF),
        'source_sha256': {n: file_digest(ROOT/n) for n in sorted(sources)},
        'input_sha256': {n: file_digest(candidate/n) for n in ('panel.inp', 'topology.json')}}
    write_json(folder/'protocol.json', p)
    return p


def validate(folder, p):
    if (p['id'] != ID or p['max_runs'] != 1 or p['resources'] != LIMITS or p['solver_threads'] != 4
            or p['environment'] != ENVIRONMENT or p['tolerance'] != TOLERANCE):
        raise InputError('Protocole du quart modifié')
    check(ROOT, p['source_sha256'])
    check(folder/'quarter', p['input_sha256'])
    if file_digest(BASE/'study.json') != p['full_study_sha256'] or file_digest(PROOF) != p['full_proof_sha256']:
        raise InputError('Référence complète modifiée')
    baseline()


def analyze(candidate):
    full, u0, _, f0, steps0 = read(BASE/'interior')
    t, u1, phases, f1, steps1 = read(candidate)
    if t != quarter(full):
        raise InputError('Quart différent des éléments de la référence')
    if steps0 != steps1:
        raise InputError('Historique d’incréments différent')
    balance = balances(t, phases, u1)
    reflected = mirrored_displacements(full, t, u1)
    nodes, csv_rows = compare((full, u0), (full, reflected))
    fields = compare_integration(f0, f1)
    passed = (max(p['all_common']['relative_vector_delta'] for p in nodes['phases']) <= TOLERANCE
        and all(max(p['max_stress_component_delta_over_yield'], p['max_relative_peeq_delta']) <= TOLERANCE for p in fields))
    return {'nodes': nodes, 'integration': fields, 'balance': balance, 'increments': steps1,
        'equivalence_status': 'within_protocol_tolerance' if passed else 'insufficient'}, csv_rows


def provenance(meta, p):
    if (meta['image_id'] != p['image_id'] or meta['resources'] != LIMITS
            or meta['solver_threads_requested'] != 4 or meta['execution_environment'] != ENVIRONMENT
            or meta['input_sha256'] != {'panel.inp': p['input_sha256']['panel.inp']}):
        raise InputError('Provenance du quart incompatible')


def run(folder):
    p = read_json(folder/'protocol.json')
    validate(folder, p)
    candidate = folder/'quarter'
    if (folder/'study.json').exists() or (candidate/'calculix').exists():
        raise InputError('Calcul déjà tenté ; aucune relance')
    meta = execute(candidate, 'calculix', Resources(**LIMITS), solver_threads=4)
    result = {'id': ID, 'execution': meta, 'protocol_sha256': file_digest(folder/'protocol.json'),
        'extraction_status': 'not_evaluated', 'global_spatial_convergence_status': 'not_evaluated',
        'qualification_status': 'not_evaluated', 'full_reference_pair_status': 'above_1_percent'}
    if meta['completed_without_solver_error']:
        try:
            validate(folder, p)
            provenance(meta, p)
            comparison, rows = analyze(candidate)
            with (folder/'common-nodes.csv').open('w', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(['phase', 'x_mm', 'y_mm', 'z_mm', 'a_ux_mm', 'a_uy_mm', 'a_uz_mm',
                    'b_ux_mm', 'b_uy_mm', 'b_uz_mm', 'delta_ux_mm', 'delta_uy_mm', 'delta_uz_mm', 'norm_delta_mm', 'region'])
                writer.writerows(rows)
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
    meta = read_json(folder/'quarter/calculix/run.json')
    provenance(meta, p)
    if (study['id'] != ID or study['protocol_sha256'] != file_digest(folder/'protocol.json')
            or study['execution'] != meta or study['global_spatial_convergence_status'] != 'not_evaluated'
            or study['qualification_status'] != 'not_evaluated' or study['full_reference_pair_status'] != 'above_1_percent'):
        raise InputError('Résumé ou statut incompatible')
    if study['extraction_status'] == 'complete':
        if not meta['completed_without_solver_error']:
            raise InputError('Calcul non terminé')
        comparison, _ = analyze(folder/'quarter')
        if json.loads(json.dumps(comparison)) != study['comparison']:
            raise InputError('Réextraction différente du résumé')
    return {'study_sha256': file_digest(folder/'study.json'), 'solver_runs': 0,
        'execution_status': meta['execution_status'], 'extraction_status': study['extraction_status'],
        'recomputed': study['extraction_status'] == 'complete'}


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
        'equivalence_status': result.get('comparison', {}).get('equivalence_status')}, indent=2))
    if args.run_prepared and (result['extraction_status'] != 'complete'
            or result['comparison']['equivalence_status'] != 'within_protocol_tolerance'):
        sys.exit(1)
