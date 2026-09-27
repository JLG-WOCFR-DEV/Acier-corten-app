"""PRO113: repeat the exact PRO111 inputs once, with four explicit threads."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'scripts'))
from analyze_common_nodal_fields import read_reference, compare
from run_thickness_diagnostic import extract, check
from run_thread_diagnostic import ENVIRONMENT
from oxypanel.mechanical_case import file_digest, read_json, write_json, Resources
from oxypanel.model import InputError
from oxypanel.plate_surface import split_displacements
from oxypanel.solver_runner import execute

ID = 'PRO113-COMBINED-THREADS-v1'
LIMITS = {'cpus': 4, 'memory_mb': 6144, 'timeout_seconds': 1800}
PROTOCOL = ROOT/'docs/mechanics/PRO113_COMBINED_THREADS_PROTOCOL.md'
BASE = ROOT/'artifacts/pro111-combined-2026-09-27'
THREADS = ROOT/'artifacts/pro112-thread-diagnostic-2026-09-27'
PROOFS = [ROOT/'docs/verification'/name/'verification.json'
          for name in ('pro111-combined', 'pro112-thread-diagnostic')]
TOLERANCE = .01


def archive(folder, proof_path):
    """Anchor old evidence to its saved verification, not today's source hashes."""
    proof = read_json(proof_path)
    if file_digest(folder/'study.json') != proof['study_sha256']:
        raise InputError('Étude historique différente de sa preuve')
    study = read_json(folder/'study.json')
    paths = [proof_path, folder/'study.json', folder/'protocol.json']
    for name, sha in study['raw_artifacts_sha256'].items():
        path = folder/name
        if Path(name).is_absolute() or not path.resolve().is_relative_to(folder.resolve()):
            raise InputError('Artefact historique externe')
        if file_digest(path) != sha:
            raise InputError('Artefact historique modifié : '+name)
        paths.append(path)
    if study['protocol_sha256'] != file_digest(folder/'protocol.json'):
        raise InputError('Protocole historique modifié')
    return study, {str(p.relative_to(ROOT)): file_digest(p) for p in paths}


def prerequisites():
    old, old_hashes = archive(BASE, PROOFS[0])
    threads, thread_hashes = archive(THREADS, PROOFS[1])
    if (old['execution']['execution_status'] != 'timed_out'
            or old['extraction_status'] != 'not_evaluated'
            or threads['execution']['execution_status'] != 'completed'
            or threads['extraction_status'] != 'complete'
            or threads['comparison']['reproducibility_status'] != 'within_protocol_tolerance'
            or threads['execution']['solver_threads_requested'] != 4
            or threads['execution']['execution_environment'] != ENVIRONMENT
            or old['execution']['image_id'] != threads['execution']['image_id']):
        raise InputError('Prérequis PRO111/112 non satisfaits')
    return {**old_hashes, **thread_hashes}, old['execution']['image_id']


def prepare(folder):
    hashes, image = prerequisites()
    _, reference = read_reference('z8')
    if reference['image_id'] != image:
        raise InputError('Images des références différentes')
    old_protocol = read_json(BASE/'protocol.json')
    check(BASE/'interior', old_protocol['input_sha256'])
    folder.mkdir(parents=True, exist_ok=False)
    candidate = folder/'interior'
    candidate.mkdir()
    for name in ('panel.inp', 'topology.json'):
        shutil.copyfile(BASE/'interior'/name, candidate/name)
    sources = set(old_protocol['source_sha256']) | set(read_json(THREADS/'protocol.json')['source_sha256'])
    sources.update(('scripts/run_combined_threads_diagnostic.py',
        'scripts/verify_combined_threads_diagnostic.py', 'scripts/verify_interior_diagnostic.py',
        str(PROTOCOL.relative_to(ROOT))))
    protocol = {'schema_version': 1, 'id': ID, 'max_runs': 1, 'resources': LIMITS,
        'solver_threads': 4, 'environment': ENVIRONMENT, 'tolerance': TOLERANCE,
        'reference': reference, 'prerequisites_sha256': hashes,
        'source_sha256': {n: file_digest(ROOT/n) for n in sorted(sources)},
        'input_sha256': {n: file_digest(candidate/n) for n in ('panel.inp', 'topology.json')},
        'scope': 'same combined XY refinement as PRO111, fixed Z8, four threads; no global acceptance'}
    write_json(folder/'protocol.json', protocol)
    return protocol


def validate(folder, protocol):
    if (protocol['id'] != ID or protocol['max_runs'] != 1 or protocol['resources'] != LIMITS
            or protocol['solver_threads'] != 4 or protocol['environment'] != ENVIRONMENT
            or protocol['tolerance'] != TOLERANCE):
        raise InputError('Protocole combiné, threads ou budget modifié')
    check(ROOT, protocol['source_sha256'])
    check(ROOT, protocol['prerequisites_sha256'])
    check(folder/'interior', protocol['input_sha256'])
    old = read_json(BASE/'protocol.json')
    if protocol['input_sha256'] != old['input_sha256']:
        raise InputError('Entrées différentes de PRO111')
    reference, evidence = read_reference('z8')
    if evidence != protocol['reference']:
        raise InputError('Référence modifiée')
    return reference


def provenance(meta, protocol):
    if (meta['image_id'] != protocol['reference']['image_id'] or meta['resources'] != LIMITS
            or meta['input_sha256'] != {'panel.inp': protocol['input_sha256']['panel.inp']}
            or meta['solver_threads_requested'] != 4 or meta['execution_environment'] != ENVIRONMENT):
        raise InputError('Provenance solveur incompatible')


def run(folder):
    protocol = read_json(folder/'protocol.json')
    reference = validate(folder, protocol)
    candidate = folder/'interior'
    if (folder/'study.json').exists() or (candidate/'calculix').exists():
        raise InputError('Diagnostic déjà tenté ; aucune relance')
    meta = execute(candidate, 'calculix', Resources(**LIMITS), solver_threads=4)
    result = {'schema_version': 1, 'id': ID, 'kind': 'CombinedMeshDiagnostic',
        'protocol_sha256': file_digest(folder/'protocol.json'), 'execution': meta,
        'extraction_status': 'not_evaluated', 'global_spatial_convergence_status': 'not_evaluated',
        'qualification_status': 'not_evaluated', 'reference_edge_status': 'not_converged',
        'scope': protocol['scope']}
    if meta['completed_without_solver_error']:
        try:
            validate(folder, protocol)
            provenance(meta, protocol)
            t, assessment, fields, scene, steps = extract(candidate)
            _, blocks = split_displacements((candidate/'calculix/panel.dat').read_text(), t)
            comparison, rows = compare(reference, (t, blocks))
            with (folder/'common-nodes.csv').open('w', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(['phase', 'x_mm', 'y_mm', 'z_mm', 'a_ux_mm', 'a_uy_mm', 'a_uz_mm',
                    'b_ux_mm', 'b_uy_mm', 'b_uz_mm', 'delta_ux_mm', 'delta_uy_mm', 'delta_uz_mm', 'norm_delta_mm', 'region'])
                writer.writerows(rows)
            write_json(candidate/'surface.json', scene)
            result.update(extraction_status='complete', comparison=comparison,
                displacement_sensitivity='within_1_percent' if max(p['all_common']['relative_vector_delta']
                    for p in comparison['phases']) <= TOLERANCE else 'above_1_percent',
                candidate={'assessment': assessment, 'fields': fields, 'increments': steps},
                surface_nodes=len(scene['surface']['node_ids']), surface_triangles=len(scene['surface']['triangles']))
        except (ValueError, OSError, KeyError) as exc:
            result.update(extraction_status='rejected', extraction_error=str(exc))
    result['raw_artifacts_sha256'] = {str(p.relative_to(folder)): file_digest(p)
        for p in sorted(folder.rglob('*')) if p.is_file()}
    write_json(folder/'study.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--run-prepared', action='store_true')
    args = parser.parse_args()
    folder = args.out.resolve()
    result = run(folder) if args.run_prepared else prepare(folder)
    print(json.dumps(result if not args.run_prepared else {k: result[k] for k in
        ('extraction_status', 'global_spatial_convergence_status')}, indent=2))
    if args.run_prepared and result['extraction_status'] != 'complete':
        sys.exit(1)
