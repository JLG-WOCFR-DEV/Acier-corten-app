"""PRO112: one unchanged reference deck with four explicit CalculiX threads."""
import argparse
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'scripts'))
from analyze_common_nodal_fields import read_reference, compare
from run_thickness_diagnostic import extract, check
from oxypanel.mechanical_case import file_digest, read_json, write_json, Resources
from oxypanel.model import InputError
from oxypanel.plate_fields import read_fields
from oxypanel.plate_surface import split_displacements
from oxypanel.solver_runner import execute

ID = 'PRO112-THREADS-v1'
BASE = ROOT/'artifacts/pro88-spatial-followup-2026-09-27/edge-2'
PROTOCOL = ROOT/'docs/mechanics/PRO112_THREAD_PROTOCOL.md'
LIMITS = {'cpus': 4, 'memory_mb': 3072, 'timeout_seconds': 600}
TOLERANCE = 1e-4
ENVIRONMENT = {'OMP_NUM_THREADS': '4', 'OPENBLAS_NUM_THREADS': '1',
    'CCX_NPROC_STIFFNESS': '4', 'CCX_NPROC_EQUATION_SOLVER': '4', 'CCX_NPROC_RESULTS': '4'}


def integration_changes(a, b):
    if [p['time'] for p in a] != [1., 2.] or [p['time'] for p in b] != [1., 2.]:
        raise InputError('Phases d’intégration incompatibles')
    rows = []
    for old, new in zip(a, b):
        x, y = old['points'], new['points']
        identity = lambda points: [(p['element'], p['point'], p['xyz_mm']) for p in points]
        if not x or identity(x) != identity(y):
            raise InputError('Points d’intégration incompatibles')
        stress = max(abs(v-u) for p, q in zip(x, y) for u, v in zip(p['stress_MPa'], q['stress_MPa'])) / 250.
        peeq_scale = max(1e-10, max(p['peeq'] for p in x+y))
        peeq = max(abs(p['peeq']-q['peeq']) for p, q in zip(x, y)) / peeq_scale
        rows.append({'time': old['time'], 'points': len(x),
                     'max_stress_component_delta_over_yield': stress, 'max_relative_peeq_delta': peeq})
    return rows


def comparison(candidate):
    reference, _ = read_reference('edge2')
    old, _, _, _, old_steps = extract(BASE)
    new, assessment, _, _, steps = extract(candidate)
    if old != new or old_steps != steps:
        raise InputError('Topologie ou incréments différents de la référence')
    old_text, _ = split_displacements((BASE/'calculix/panel.dat').read_text(), old)
    new_text, blocks = split_displacements((candidate/'calculix/panel.dat').read_text(), new)
    _, old_fields = read_fields(old_text, old)
    _, new_fields = read_fields(new_text, new)
    nodes, _ = compare(reference, (new, blocks))
    fields = integration_changes(old_fields, new_fields)
    passed = (max(p['all_common']['relative_vector_delta'] for p in nodes['phases']) <= TOLERANCE
              and all(max(p['max_stress_component_delta_over_yield'], p['max_relative_peeq_delta']) <= TOLERANCE for p in fields))
    return {'nodes': nodes, 'integration': fields, 'assessment': assessment, 'increments': steps,
            'reproducibility_status': 'within_protocol_tolerance' if passed else 'insufficient',
            'historical_wall_seconds': read_json(BASE/'calculix/run.json')['wall_seconds_including_container']}


def prepare(folder):
    _, evidence = read_reference('edge2')
    folder.mkdir(parents=True, exist_ok=False)
    candidate = folder/'threads4'
    candidate.mkdir()
    for name in ('panel.inp', 'topology.json'):
        shutil.copyfile(BASE/name, candidate/name)
    names = ['scripts/run_thread_diagnostic.py', 'scripts/analyze_common_nodal_fields.py',
             'scripts/run_thickness_diagnostic.py', 'docs/mechanics/PRO112_THREAD_PROTOCOL.md']
    names += ['src/oxypanel/'+name+'.py' for name in ('solver_runner', 'mechanical_case', 'plate_fields',
        'plate_surface', 'plate_refinement', 'plate_thickness_diagnostic', 'solid_plate_reference', 'bending_reference')]
    protocol = {'id': ID, 'max_runs': 1, 'solver_threads': 4, 'resources': LIMITS, 'tolerance': TOLERANCE,
                'reference': evidence, 'source_sha256': {n: file_digest(ROOT/n) for n in names},
                'input_sha256': {n: file_digest(candidate/n) for n in ('panel.inp', 'topology.json')}}
    write_json(folder/'protocol.json', protocol)
    return protocol


def validate(folder, protocol):
    if (protocol['id'] != ID or protocol['max_runs'] != 1 or protocol['solver_threads'] != 4
            or protocol['resources'] != LIMITS or protocol['tolerance'] != TOLERANCE):
        raise InputError('Protocole de threads ou budget modifié')
    check(ROOT, protocol['source_sha256'])
    check(folder/'threads4', protocol['input_sha256'])
    _, evidence = read_reference('edge2')
    if evidence != protocol['reference']:
        raise InputError('Référence modifiée')


def run(folder):
    protocol = read_json(folder/'protocol.json')
    validate(folder, protocol)
    if (folder/'study.json').exists() or (folder/'threads4/calculix').exists():
        raise InputError('Diagnostic déjà tenté ; aucune relance')
    candidate = folder/'threads4'
    meta = execute(candidate, 'calculix', Resources(**LIMITS), solver_threads=4)
    data = {'id': ID, 'execution': meta, 'protocol_sha256': file_digest(folder/'protocol.json'),
            'extraction_status': 'not_evaluated', 'global_spatial_convergence_status': 'not_evaluated',
            'qualification_status': 'not_evaluated', 'scope': 'single threading diagnostic, unchanged reference deck'}
    if meta['completed_without_solver_error']:
        try:
            validate(folder, protocol)
            if (meta['image_id'] != protocol['reference']['image_id'] or meta['resources'] != LIMITS
                    or meta['input_sha256'] != {'panel.inp': protocol['input_sha256']['panel.inp']}
                    or meta['solver_threads_requested'] != 4 or meta['execution_environment'] != ENVIRONMENT):
                raise InputError('Provenance incompatible')
            result = comparison(candidate)
            data.update(extraction_status='complete', comparison=result,
                        historical_duration_ratio=meta['wall_seconds_including_container']/result['historical_wall_seconds'],
                        timing_scope='single historical comparison, system load not controlled')
        except (ValueError, OSError, KeyError) as exc:
            data.update(extraction_status='rejected', extraction_error=str(exc))
    data['raw_artifacts_sha256'] = {str(p.relative_to(folder)): file_digest(p)
        for p in folder.rglob('*') if p.is_file()}
    write_json(folder/'study.json', data)
    return data


def verify(folder):
    protocol = read_json(folder/'protocol.json')
    validate(folder, protocol)
    data = read_json(folder/'study.json')
    if (data['protocol_sha256'] != file_digest(folder/'protocol.json')
            or data['global_spatial_convergence_status'] != 'not_evaluated'
            or data['qualification_status'] != 'not_evaluated'):
        raise InputError('Protocole ou statuts incohérents')
    check(folder, data['raw_artifacts_sha256'])
    meta = read_json(folder/'threads4/calculix/run.json')
    if (meta != data['execution'] or meta['image_id'] != protocol['reference']['image_id']
            or meta['resources'] != LIMITS or meta['solver_threads_requested'] != 4
            or meta['execution_environment'] != ENVIRONMENT
            or meta['input_sha256'] != {'panel.inp': protocol['input_sha256']['panel.inp']}):
        raise InputError('Provenance de relecture incompatible')
    if data['extraction_status'] == 'complete':
        if not meta['completed_without_solver_error']:
            raise InputError('Exécution non réussie')
        expected = json.loads(json.dumps(comparison(folder/'threads4')))
        if expected != data['comparison']:
            raise InputError('Relecture différente du résumé conservé')
    return {'solver_runs': 0, 'execution_status': data['execution']['execution_status'],
            'extraction_status': data['extraction_status'], 'study_sha256': file_digest(folder/'study.json'),
            'recomputed': data['extraction_status'] == 'complete'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--run-prepared', action='store_true')
    mode.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    folder = args.out.resolve()
    result = verify(folder) if args.verify else run(folder) if args.run_prepared else prepare(folder)
    print(json.dumps(result, indent=2))
    if args.run_prepared and (result['extraction_status'] != 'complete'
            or result['comparison']['reproducibility_status'] != 'within_protocol_tolerance'):
        sys.exit(1)
