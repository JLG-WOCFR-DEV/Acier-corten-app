"""PRO116: one halved load-step calculation on the verified PRO115 quarter mesh."""
import argparse
import csv
import io
import json
import math
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'scripts'))
from run_quarter_plate_diagnostic import read, balances, mirrored_displacements, validate as validate_quarter
from run_thread_diagnostic import integration_changes, ENVIRONMENT
from run_thickness_diagnostic import check
from analyze_common_nodal_fields import compare
from oxypanel.mechanical_case import file_digest, read_json, write_json, Resources
from oxypanel.solid_plate_reference import load_topology
from oxypanel.solver_runner import execute
from oxypanel.model import InputError

ID = 'PRO116-QUARTER-TIME-v1'
BASE = ROOT/'artifacts/pro115-quarter-2026-09-27'
FULL = ROOT/'artifacts/pro113-combined-threads-2026-09-27/interior'
PROOF = ROOT/'docs/verification/pro115-quarter/verification.json'
PROTOCOL = ROOT/'docs/mechanics/PRO116_QUARTER_TIME_PROTOCOL.md'
LIMITS = {'cpus': 4, 'memory_mb': 3072, 'timeout_seconds': 600}
TOLERANCE = .01
OLD_STEP = '0.025, 1, 0.00001, 0.025'
NEW_STEP = '0.0125, 1, 0.00001, 0.0125'
CSV_HEADER = ['phase', 'x_mm', 'y_mm', 'z_mm', 'a_ux_mm', 'a_uy_mm', 'a_uz_mm',
              'b_ux_mm', 'b_uy_mm', 'b_uz_mm', 'delta_ux_mm', 'delta_uy_mm', 'delta_uz_mm', 'norm_delta_mm', 'region']


def fine_deck(text):
    if text.count(OLD_STEP) != 2 or NEW_STEP in text:
        raise InputError('Deux pas de référence attendus')
    return text.replace(OLD_STEP, NEW_STEP)


def baseline():
    p = read_json(BASE/'protocol.json')
    validate_quarter(BASE, p)
    proof = read_json(PROOF)
    if file_digest(BASE/'study.json') != proof['study_sha256']:
        raise InputError('Référence différente de sa preuve')
    s = read_json(BASE/'study.json')
    check(BASE, s['raw_artifacts_sha256'])
    if (not s['execution']['completed_without_solver_error'] or s['extraction_status'] != 'complete'
            or s['comparison']['equivalence_status'] != 'within_protocol_tolerance'):
        raise InputError('Quart non vérifié')
    return s, p


def prepare(folder):
    s, old = baseline()
    folder.mkdir(parents=True, exist_ok=False)
    candidate = folder/'fine-step'
    candidate.mkdir()
    shutil.copyfile(BASE/'quarter/topology.json', candidate/'topology.json')
    (candidate/'panel.inp').write_text(fine_deck((BASE/'quarter/panel.inp').read_text()))
    sources = set(old['source_sha256']) | {'scripts/run_quarter_time_diagnostic.py',
                                          'docs/mechanics/PRO116_QUARTER_TIME_PROTOCOL.md'}
    p = {'id': ID, 'max_runs': 1, 'resources': LIMITS, 'solver_threads': 4, 'environment': ENVIRONMENT,
        'tolerance': TOLERANCE, 'step': .0125, 'increments': 160,
        'image_id': s['execution']['image_id'], 'reference_study_sha256': file_digest(BASE/'study.json'),
        'reference_proof_sha256': file_digest(PROOF),
        'source_sha256': {n: file_digest(ROOT/n) for n in sorted(sources)},
        'input_sha256': {n: file_digest(candidate/n) for n in ('panel.inp', 'topology.json')}}
    write_json(folder/'protocol.json', p)
    return p


def validate(folder, p):
    if (p['id'] != ID or p['max_runs'] != 1 or p['resources'] != LIMITS or p['solver_threads'] != 4
            or p['environment'] != ENVIRONMENT or p['tolerance'] != TOLERANCE
            or p['step'] != .0125 or p['increments'] != 160):
        raise InputError('Protocole temporel modifié')
    check(ROOT, p['source_sha256'])
    check(folder/'fine-step', p['input_sha256'])
    if (file_digest(BASE/'study.json') != p['reference_study_sha256']
            or file_digest(PROOF) != p['reference_proof_sha256']):
        raise InputError('Référence temporelle modifiée')
    baseline()
    if ((folder/'fine-step/topology.json').read_bytes() != (BASE/'quarter/topology.json').read_bytes()
            or (folder/'fine-step/panel.inp').read_text() != fine_deck((BASE/'quarter/panel.inp').read_text())):
        raise InputError('Seul le pas doit changer')


def temporal_status(nodes, fields):
    if [p['phase'] for p in nodes['phases']] != ['loaded', 'unloaded'] or [p['time'] for p in fields] != [1., 2.]:
        raise InputError('Phases temporelles incomplètes')
    values = [p['all_common']['relative_vector_delta'] for p in nodes['phases']]
    values += [p['max_relative_peeq_delta'] for p in fields]
    stress = [p['max_stress_component_delta_over_yield'] for p in fields]
    if not all(math.isfinite(v) and v >= 0 for v in values+stress):
        raise InputError('Écart temporel non fini ou négatif')
    return 'endpoint_temporal_criterion_met' if max(values) <= TOLERANCE else 'insufficient'


def analyze(candidate):
    t0, u0, _, f0, steps0 = read(BASE/'quarter')
    t1, u1, phases, f1, steps1 = read(candidate)
    if t0 != t1:
        raise InputError('Maillage ou physique différents')
    if (steps0 != {'count': 80, 'max_actual_step': .025}
            or steps1 != {'count': 160, 'max_actual_step': .0125}):
        raise InputError('Incréments différents des pas prévus')
    balance = balances(t1, phases, u1)
    full = load_topology(FULL)
    nodes, rows = compare((full, mirrored_displacements(full, t0, u0)),
                          (full, mirrored_displacements(full, t1, u1)))
    fields = integration_changes(f0, f1)
    return {'nodes': nodes, 'integration': fields, 'balance': balance, 'increments': steps1,
        'temporal_status': temporal_status(nodes, fields),
        'scope': 'two endpoint states; identical quarter mesh; PEEQ at all quarter Gauss points'}, rows


def csv_text(rows):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(CSV_HEADER)
    writer.writerows(rows)
    return stream.getvalue()


def provenance(meta, p):
    if (meta['image_id'] != p['image_id'] or meta['resources'] != LIMITS
            or meta['solver_threads_requested'] != 4 or meta['execution_environment'] != ENVIRONMENT
            or meta['input_sha256'] != {'panel.inp': p['input_sha256']['panel.inp']}):
        raise InputError('Provenance temporelle incompatible')


def run(folder):
    p = read_json(folder/'protocol.json')
    validate(folder, p)
    candidate = folder/'fine-step'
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
    meta = read_json(folder/'fine-step/calculix/run.json')
    provenance(meta, p)
    if (study['id'] != ID or study['protocol_sha256'] != file_digest(folder/'protocol.json')
            or study['execution'] != meta or study['global_spatial_convergence_status'] != 'not_evaluated'
            or study['qualification_status'] != 'not_evaluated' or study['full_reference_pair_status'] != 'above_1_percent'):
        raise InputError('Résumé ou statut incompatible')
    if study['extraction_status'] == 'complete':
        if not meta['completed_without_solver_error']:
            raise InputError('Calcul non terminé')
        comparison, rows = analyze(folder/'fine-step')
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
        'temporal_status': result.get('comparison', {}).get('temporal_status')}, indent=2))
    if args.run_prepared and (result['extraction_status'] != 'complete'
            or result['comparison']['temporal_status'] != 'endpoint_temporal_criterion_met'):
        sys.exit(1)
