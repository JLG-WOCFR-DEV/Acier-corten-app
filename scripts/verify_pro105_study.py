"""Re-extract PRO105 and independently recompute convergence; never run a solver."""
import json
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from oxypanel.mechanical_case import MechanicalCase, read_geometry, file_digest, write_json
from oxypanel.mechanical_results import normalize
from oxypanel.mechanical_study import verified_json, sample_fields, sample_positions


def verify():
    out = ROOT/'artifacts/pro105-ramures-canonical-study-2026-09-27'
    protocol = json.loads((out/'protocol.json').read_text())
    for group in ('sha256', 'reference_sha256'):
        for path, sha in protocol[group].items():
            assert file_digest(ROOT/path) == sha, path
    attempt = json.loads((out/'attempt.json').read_text())
    assert attempt['protocol_sha256'] == file_digest(out/'protocol.json')
    folder = out/'study'
    study = verified_json(folder, 'study.json')
    assert study['case']['mesh']['contour_order'] == 'canonical_v1'
    assert study['physical_sha256'] == protocol['physical_sha256']
    assert study['qualification_status'] == 'not_evaluated'
    assert study['tolerances']['convergence'] == .01
    assert len(study['runs']) <= protocol['max_solver_runs']
    rows, convergence, previous = [], [], None
    for index, entry in enumerate(study['runs']):
        path = folder/entry['directory']
        run = verified_json(path, 'run.json')
        case, source = MechanicalCase.load(path/'case.json')
        assert [case.mesh.size_mm, case.mesh.local_size_mm] == protocol['levels_global_local_mm'][index]
        assert case.mesh.contour_order == 'canonical_v1' and case.aster_postprocessing == 'force'
        assert case.to_dict()['resources'] == protocol['resources']
        assert run['physical_sha256'] == study['physical_sha256']
        assert run['qualification_status'] == 'not_evaluated'
        assert entry['execution_status'] == run['execution_status']
        if run['execution_status'] != 'completed':
            rows.append({'level':index+1, 'execution_status':run['execution_status'], 'reason':run.get('reason')})
            assert index == len(study['runs'])-1
            break
        execution = run['solver_execution']
        assert execution['image_id'] == protocol['image_id']
        assert execution['resources'] == protocol['resources']
        for relative, sha in execution['input_sha256'].items():
            assert file_digest(path/'decks'/relative) == sha
        mesh = json.loads((path/run['artifacts']['mesh']).read_text())
        assert mesh['quality']['contour_order']['policy'] == 'canonical_v1'
        assert mesh['quality']['passed_basic_checks']
        summary, fields = normalize(case, mesh, path/'decks', 'aster')
        assert summary == run['results'] == entry['results']
        assert json.loads(json.dumps(fields)) == json.loads((path/'fields.json').read_text())
        samples = sample_fields(mesh, fields, sample_positions(case, read_geometry(case, source)))
        assert samples == json.loads((path/'samples.json').read_text())
        if previous:
            old, old_samples = previous
            assert [s['xy_mm'] for s in samples] == [s['xy_mm'] for s in old_samples]
            a, b = (np.array([s['u_mm'] for s in data]) for data in (samples, old_samples))
            scale = max(np.linalg.norm(a, axis=1).max(), np.linalg.norm(b, axis=1).max())
            field = float(np.linalg.norm(a-b, axis=1).max()/scale) if scale else 0.
            u, v = summary['max_displacement_mm'], old['max_displacement_mm']
            characteristic = abs(u-v)/max(abs(u), abs(v)) if max(abs(u), abs(v)) else 0.
            convergence.append({'levels':[index,index+1], 'characteristic_relative_change':characteristic,
                                'field_relative_change':field, 'passed':max(characteristic,field)<=.01})
        previous = summary, samples
        rows.append({'level':index+1, 'execution_status':run['execution_status'],
                     'nodes':len(mesh['nodes']), 'triangles':len(mesh['triangles']),
                     'sample_count':len(samples), 'wall_seconds':execution['wall_seconds_including_container'],
                     'mesh_size_mm':case.mesh.size_mm, 'local_size_mm':case.mesh.local_size_mm,
                     'results':summary})
    assert convergence == study['convergence']
    if study['numerical_status'] == 'satisfactory':
        assert study['execution_status'] == 'completed' and len(rows) >= 3 and convergence[-1]['passed']
        assert all(row['results']['numerical_status'] == 'satisfactory' for row in rows)
    evidence = {'id':'PRO105-v1', 'new_solver_runs_during_verification':0,
                'execution_status':study['execution_status'], 'numerical_status':study['numerical_status'],
                'qualification_status':study['qualification_status'], 'runs':rows, 'convergence':convergence,
                'protocol_sha256':file_digest(out/'protocol.json'), 'study_manifest_sha256':file_digest(folder/'manifest.json'),
                'verifier_sha256':file_digest(Path(__file__)), 'all_manifests_and_frozen_inputs_verified':True,
                'fields_and_samples_reextracted_identically':True}
    write_json(ROOT/'docs/verification/pro105-ramures-canonical-study/verification.json', evidence)
    print(json.dumps({key:evidence[key] for key in ('execution_status','numerical_status','qualification_status','convergence')}, indent=2))


if __name__ == '__main__':
    verify()
