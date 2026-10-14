"""G6 — persisted documents, recovery, result binding, and bounded worker journals."""
import io
import json
import subprocess
import sys
import time

import pytest

from oxypanel import projects, recipe
from oxypanel.mechanical import manifest
from oxypanel.mechanical_case import digest, file_digest, read_json, write_json
from oxypanel.model import FutureSchema, InputError, Settings
from oxypanel.transport import drain_bounded, run_captured
from oxypanel.view3d import project_view


def source(tmp_path):
    path = tmp_path/'input.svg'
    path.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path fill-rule="evenodd" d="M0 0H100V200H0Z"/></svg>')
    return path


def opened(tmp_path):
    root = tmp_path/'project'
    projects.new_project(root, source(tmp_path), {'panel_width_mm': 100, 'panel_height_mm': 200})
    projects.analyze_project(root)
    return root


def test_boolean_is_not_a_number_and_schema_version_must_be_an_integer():
    with pytest.raises(InputError, match='invalide'):
        Settings(panel_width_mm=True)
    with pytest.raises(InputError, match='invalide'):
        Settings(thickness_mm=float('nan'))


def test_future_project_is_not_replaced_by_the_previous_copy(tmp_path):
    root = opened(tmp_path)
    previous = (root/'project.previous.json').read_bytes()
    current = read_json(root/'project.json')
    current['schema_version'] = 2
    write_json(root/'project.json', current)
    with pytest.raises(FutureSchema, match='future'):
        projects.load(root)
    with pytest.raises(FutureSchema, match='future'):
        projects.recover_project(root)
    assert read_json(root/'project.json')['schema_version'] == 2
    assert (root/'project.previous.json').read_bytes() == previous


def test_truncated_project_stays_until_an_explicit_validated_restore(tmp_path):
    root = opened(tmp_path)
    previous = read_json(root/'project.previous.json')
    (root/'project.json').write_text('{')
    with pytest.raises(InputError, match='recover_project'):
        projects.snapshot(root)
    assert (root/'project.json').read_text() == '{'
    restored = projects.recover_project(root)
    assert restored['project']['name'] == previous['name']
    assert restored['project']['active_revision'] == previous['active_revision']
    note = read_json(root/'recovery.json')
    assert note['kind'] == 'RecoveryNote'
    assert 'validée' in note['note']
    assert 'restaurée' in note['note']


def test_pending_write_is_not_applied_until_an_explicit_resume(tmp_path):
    root = opened(tmp_path)
    current = read_json(root/'project.json')
    assert projects.snapshot(root)['pending_save'] is None
    pending = json.loads(json.dumps(current))
    pending['name'] = 'reprise'
    write_json(root/'project.pending.json', pending)
    opened_again = projects.snapshot(root)
    assert opened_again['project']['name'] == current['name']
    assert 'resume_pending_project' in opened_again['pending_save']
    resumed = projects.resume_pending(root)
    assert resumed['project']['name'] == 'reprise'
    assert resumed['pending_save'] is None
    assert 'explicitement' in read_json(root/'recovery.json')['note']
    assert not (root/'project.pending.json').exists()


def test_a_future_or_partial_pending_file_does_not_replace_the_project(tmp_path):
    root = opened(tmp_path)
    name = read_json(root/'project.json')['name']
    (root/'project.pending.json').write_text('{"schema_version": 2}')
    assert 'future' in projects.snapshot(root)['pending_save']
    with pytest.raises(FutureSchema):
        projects.resume_pending(root)
    assert read_json(root/'project.json')['name'] == name
    (root/'project.pending.json').write_text('{')
    with pytest.raises(InputError, match='conservé'):
        projects.resume_pending(root)
    assert read_json(root/'project.json')['name'] == name


def test_future_recipe_is_not_silently_downgraded(tmp_path):
    root = opened(tmp_path)
    adopted = recipe.adopt(root)
    directory = root/'recipes'/adopted['recipe']['id']
    previous = (directory/'recipe.previous.json').read_bytes()
    current = read_json(directory/'recipe.json')
    current['schema_version'] = 2
    write_json(directory/'recipe.json', current)
    summary = recipe.public_summary(root)
    assert summary['status'] == 'future'
    assert 'steps' not in summary
    assert read_json(directory/'recipe.json')['schema_version'] == 2
    assert (directory/'recipe.previous.json').read_bytes() == previous


def test_unreadable_recipe_restores_only_a_validated_previous_copy(tmp_path):
    root = opened(tmp_path)
    adopted = recipe.adopt(root)
    directory = root/'recipes'/adopted['recipe']['id']
    (directory/'recipe.json').write_text('{')
    (directory/'recipe.previous.json').write_text('{')
    refused = recipe.public_summary(root)
    assert refused['status'] == 'unreadable'
    assert (directory/'recipe.json').read_text() == '{'
    other = tmp_path/'second'
    projects.new_project(other, source(tmp_path), {'panel_width_mm': 100, 'panel_height_mm': 200})
    projects.analyze_project(other)
    adopted = recipe.adopt(other)
    directory = other/'recipes'/adopted['recipe']['id']
    (directory/'recipe.json').write_text('{')
    refused = recipe.public_summary(other)
    assert refused['status'] == 'unreadable'
    assert (directory/'recipe.json').read_text() == '{'
    restored = recipe.recover(other)
    assert len(restored['recipe']['steps']) == 1
    assert read_json(directory/'recipe.json')['schema_version'] == 1


def _identity(source_sha, thickness):
    return {'width_mm': 100, 'height_mm': 200, 'thickness_mm': thickness, 'support': 'clamped_perimeter',
            'loads': {'gravity_m_s2': [0, 0, -9.81]}, 'material': {'name': 'essai', 'qualification': 'experimental'},
            'units': 'mm,N,MPa,s', 'source_coordinates': 'svg_y_down', 'source_sha256': source_sha}


def _record(root, project, case, execution='completed'):
    identifier = 'calculation-test'
    job = root/'calculations'/identifier
    result = job/'result'
    result.mkdir(parents=True)
    write_json(job/'input-case.json', case)
    payload = {'schema_version': 1, 'kind': 'MechanicalRun', 'execution_status': execution, 'solver': 'aster',
               'numerical_status': 'not_evaluated', 'qualification_status': 'not_evaluated', 'case': case,
               'results': {'mass_kg': 1.0, 'max_displacement_mm': 0.2, 'max_von_mises_MPa': 3.0}}
    write_json(result/'run.json', payload)
    manifest(result)
    project['history'].append({'id': identifier, 'directory': f'calculations/{identifier}', 'revision': project['active_revision'],
                                'panel': 1, 'solver': 'aster', 'study': False, 'created_utc': '2026-09-24T00:00:00+00:00',
                                'configuration_sha256': digest({'settings': project['settings'], 'mechanical': project['mechanical']}),
                                'execution_status': execution})
    projects.save(root, project)
    return identifier


def test_history_export_and_3d_refuse_a_different_case_and_a_partial_file(tmp_path):
    root = opened(tmp_path)
    project = read_json(root/'project.json')
    revision = next(item for item in project['revisions'] if item['id'] == project['active_revision'])
    source_sha = file_digest(root/revision['directory']/'panel-01.wkt')
    stored = _identity(source_sha, 3)
    shown = _identity(source_sha, 4)
    _record(root, project, stored)
    result = root/'calculations'/'calculation-test'/'result'
    payload = read_json(result/'run.json')
    payload['case'] = shown
    write_json(result/'run.json', payload)
    manifest(result)
    listed = projects.snapshot(root)['runs'][0]
    assert listed['results'] is None
    assert listed['execution_status'] == 'unreadable'
    assert 'autre cas' in listed['read_error']
    with pytest.raises(InputError, match='autre cas'):
        project_view(root, 1, 'calculation-test')
    exported = tmp_path/'revue'
    projects.export_review(root, exported)
    review = read_json(exported/'review.json')
    assert review['refused_results'][0]['id'] == 'calculation-test'
    assert not (exported/'calculation-test').exists()
    (result/'run.json').write_text('{')
    partial = projects.snapshot(root)['runs'][0]
    assert partial['results'] is None
    assert partial['execution_status'] == 'unreadable'
    with pytest.raises(InputError):
        project_view(root, 1, 'calculation-test')


def test_worker_schema_error_is_structured():
    completed = subprocess.run([sys.executable, '-m', 'oxypanel.desktop_worker'],
                               input=json.dumps({'operation': True}) + '\n', text=True, capture_output=True, check=False)
    assert completed.returncode == 2
    event = json.loads(completed.stdout.strip().splitlines()[-1])
    assert event['event'] == 'error'
    assert event['data']['code'] == 'schema'
    assert 'Opération' in event['data']['message']


def test_stderr_is_drained_to_the_end_with_a_bounded_tail():
    assert drain_bounded(io.BytesIO(b'abcdefghij'), 4) == b'ghij'
    stdout = run_captured([sys.executable, '-c', 'import sys; sys.stderr.write("Z"*300000); print("ok")'], timeout=10, stderr_limit=128)
    assert stdout.strip() == b'ok'
    with pytest.raises(InputError, match='Z') as raised:
        run_captured([sys.executable, '-c', 'import sys; sys.stderr.write("Z"*300000); sys.exit(3)'], timeout=10, stderr_limit=128)
    assert len(str(raised.value)) < 2500
    started = time.monotonic()
    with pytest.raises(InputError, match='arrêté'):
        run_captured([sys.executable, '-c', 'import time; time.sleep(30)'], timeout=0.4)
    assert time.monotonic() - started < 5


def test_boolean_project_version_is_refused_without_being_overwritten(tmp_path):
    root = opened(tmp_path)
    current = read_json(root/'project.json')
    current['schema_version'] = True
    write_json(root/'project.json', current)
    with pytest.raises(InputError, match='refusé'):
        projects.load(root)
    with pytest.raises(InputError, match='pas remplacé'):
        projects.recover_project(root)
    assert read_json(root/'project.json')['schema_version'] is True
