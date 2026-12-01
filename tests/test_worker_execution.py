"""Native provenance reaches the durable journal without polluting domain JSON."""
from copy import deepcopy
import io
import json
from pathlib import Path
import signal
import subprocess
import sys

import pytest

from oxypanel import desktop_worker, projects, recipe, review_journal
from oxypanel.mechanical_case import digest, read_json
from oxypanel.model import InputError
from oxypanel.worker_execution import execution, publication_id, unwrap


@pytest.fixture
def root(tmp_path):
    source = tmp_path/'source.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    root = tmp_path/'project'
    projects.new_project(root, source, {'panel_width_mm': 100, 'panel_height_mm': 200})
    projects.analyze_project(root)
    return root


def framed(payload, identifier='native-request-A'):
    value = {'protocol_version': 1, 'request_id': identifier, 'payload': payload}
    if isinstance(payload.get('path'), str) and (Path(payload['path'])/'project.json').is_file():
        value['expected_context'] = review_journal.inspect(payload['path'])['state_sha256']
    return value


def call_worker(value):
    result = subprocess.run([sys.executable, '-I', '-m', 'oxypanel.desktop_worker'], input=json.dumps(value),
                            text=True, capture_output=True, cwd=Path(__file__).parents[1], timeout=30)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    return result, events


def origins(root, identifier):
    result = []
    for path in (root/'review-journal'/'transactions').glob('*/manifest.json'):
        value = read_json(path)
        if value.get('origin', {}).get('request_id') == identifier:
            result.append(value)
    return sorted(result, key=lambda row: row['origin']['publication_index'])


def test_native_worker_can_open_the_analyzed_3d_view(root):
    payload = {'operation': 'view_3d', 'path': str(root), 'panel': 1}
    result, events = call_worker(framed(payload))
    assert result.returncode == 0, events[-1]
    assert events[-1]['event'] == 'result'
    assert events[-1]['data']['kind'] == 'geometry'
    assert events[-1]['data']['panel'] == 1


def test_real_framed_worker_publishes_the_native_id_and_payload_fingerprint(root):
    project = projects.load(root)[1]
    settings = {**project['settings'], 'panel_width_mm': 110}
    payload = {'operation': 'configure', 'path': str(root), 'settings': settings,
               'mechanical': project['mechanical'], 'raster': project['raster']}
    before = review_journal.inspect(root)
    result, events = call_worker(framed(payload))
    assert result.returncode == 0, result.stderr
    final = next(event['data'] for event in events if event['event'] == 'result')
    assert final['project']['settings']['panel_width_mm'] == 110
    plans = origins(root, 'native-request-A')
    assert len(plans) == 1 and plans[0]['request_id'] == 'native-request-A'
    assert plans[0]['origin'] == {'schema_version': 1, 'kind': 'NativeRequestOrigin', 'request_id': 'native-request-A',
                                 'request_sha256': digest({**payload, 'expected_context': before['state_sha256']}),
                                 'expected_context': before['state_sha256'], 'operation': 'configure', 'publication_index': 1}
    assert review_journal.inspect(root)['sequence'] == before['sequence'] + 4
    assert all(key not in final['project'] for key in ('request_id', 'protocol_version'))


def test_multiple_publications_keep_one_origin_and_distinct_bounded_ids(root):
    recipe.adopt(root)
    identifier = 'x'*128
    payload = {'operation': 'apply_recipe', 'path': str(root)}
    frame = framed(payload, identifier)
    result, _ = call_worker(frame)
    assert result.returncode == 0, result.stderr
    plans = origins(root, identifier)
    assert len(plans) >= 2
    assert [row['origin']['publication_index'] for row in plans] == list(range(1, len(plans)+1))
    assert len({row['request_id'] for row in plans}) == len(plans)
    for index, row in enumerate(plans, 1):
        assert row['request_id'] == publication_id(identifier, index) and len(row['request_id']) <= 128
        assert row['origin']['request_sha256'] == digest({**payload, 'expected_context': frame['expected_context']})
    assert review_journal.inspect(root)['state'] == 'current'


@pytest.mark.parametrize('change', [
    lambda row: row.update(protocol_version=True),
    lambda row: row.update(protocol_version=2),
    lambda row: row.update(request_id='bad id'),
    lambda row: row.update(request_id=''),
    lambda row: row.update(request_id='é'),
    lambda row: row.update(request_id='x'*129),
    lambda row: row.pop('request_id'),
    lambda row: row.pop('protocol_version'),
    lambda row: row.update(extra=True),
    lambda row: row.update(payload=[]),
    lambda row: row['payload'].update(request_id='forged'),
    lambda row: row['payload'].update(protocol_version=1),
    lambda row: row['payload'].update(unused=float('nan')),
])
def test_bad_native_boundary_never_reaches_dispatch(monkeypatch, capsys, change):
    value = framed({'operation': 'open_project', 'path': '/not-a-user-project'})
    change(value)
    monkeypatch.setattr(desktop_worker.sys, 'stdin', io.StringIO(json.dumps(value)))
    reached = []
    monkeypatch.setattr(desktop_worker, 'dispatch', lambda value: reached.append(value))
    assert desktop_worker.main() == 2
    assert reached == []
    assert json.loads(capsys.readouterr().out)['event'] == 'error'


def test_scope_is_released_after_error_and_independent_roots_keep_their_sequences(root, tmp_path):
    payload = {'operation': 'configure', 'path': str(root)}
    from oxypanel.worker_execution import publication
    with pytest.raises(RuntimeError):
        with execution('native-failed', payload):
            assert publication(root)[0] == 'native-failed'
            assert publication(tmp_path/'other')[0] == 'native-failed'
            assert publication(root)[0] == publication_id('native-failed', 2)
            raise RuntimeError('owned test interruption')
    assert publication(root) == (None, None)
    raw = {'operation': 'open_project', 'path': str(root)}
    assert unwrap(raw) == (raw, None)


def test_completed_single_publication_replay_reuses_the_journal_without_claiming_command_replay(root):
    payload = {'operation': 'configure', 'path': str(root)}
    project = projects.load(root)[1]
    project['name'] = 'Invocation test'
    with execution('native-repeat', payload):
        projects.save(root, project)
    before = review_journal.inspect(root)
    with execution('native-repeat', payload):
        projects.save(root, project)
    assert review_journal.inspect(root) == before
    with pytest.raises(InputError, match='autre demande'):
        with execution('native-repeat', {**payload, 'other': True}):
            projects.save(root, project)
    assert review_journal.inspect(root) == before


def test_origin_metadata_cannot_be_forged_or_override_the_owned_publication(root):
    project = projects.load(root)[1]
    before = review_journal.inspect(root)
    with pytest.raises(InputError):
        with execution('native-own', {'operation': 'configure', 'path': str(root)}):
            projects.save(root, project, request_id='different')
    from oxypanel.worker_execution import publication
    with execution('native-origin', {'operation': 'configure', 'path': str(root)}):
        identifier, origin = publication(root)
    bad = deepcopy(origin)
    bad['publication_index'] = True
    with pytest.raises(InputError):
        review_journal.write_project(root, project, request_id=identifier, origin=bad)
    assert review_journal.inspect(root) == before


def test_sigkill_after_native_intent_preserves_origin_during_explicit_resume(root):
    before = review_journal.inspect(root)
    program = '''
import json, os, signal, sys
from oxypanel import projects, review_journal
from oxypanel.worker_execution import execution
root, project = projects.load(sys.argv[1])
def stop(phase):
    if phase == 'intent': os.kill(os.getpid(), signal.SIGKILL)
review_journal._checkpoint = stop
with execution('native-killed', {'operation': 'configure', 'path': str(root)}):
    project['name'] = 'Interrupted native change'
    projects.save(root, project)
'''
    result = subprocess.run([sys.executable, '-I', '-c', program, str(root)], capture_output=True, timeout=30)
    assert result.returncode == -signal.SIGKILL, result.stderr.decode()
    assert review_journal.inspect(root)['state'] == 'pending'
    plan = origins(root, 'native-killed')[0]
    review_journal.resume(root)
    assert origins(root, 'native-killed')[0] == plan
    assert review_journal.inspect(root)['sequence'] == before['sequence'] + 2
    assert projects.load(root)[1]['name'] == 'Interrupted native change'


def test_invalid_publication_metadata_does_not_bootstrap_a_legacy_journal(root):
    import shutil
    project = projects.load(root)[1]
    project.pop('review_journal')
    shutil.rmtree(root/'review-journal')
    (root/'project.json').write_text(json.dumps(project))
    before = (root/'project.json').read_bytes()
    for identifier in ('', 'bad id'):
        with pytest.raises(InputError):
            projects.save(root, project, request_id=identifier)
    assert not (root/'review-journal').exists() and (root/'project.json').read_bytes() == before


def test_stale_native_context_is_refused_before_draft_artifacts_are_created(root):
    payload = {'operation': 'adopt_recipe', 'path': str(root)}
    stale = framed(payload)
    project = projects.load(root)[1]
    project['name'] = 'Changed since loading'
    projects.save(root, project)
    before = review_journal.inspect(root)
    result, events = call_worker(stale)
    assert result.returncode == 2
    assert events[-1]['data']['code'] == 'review_journal_conflict'
    assert not (root/'recipes').exists() and review_journal.inspect(root) == before
    fresh = framed(payload, 'fresh-native')
    result, _ = call_worker(fresh)
    assert result.returncode == 0, result.stderr
    assert origins(root, 'fresh-native')[0]['origin']['expected_context'] == fresh['expected_context']


def test_native_mutation_requires_current_context_but_legacy_cli_still_works(root):
    payload = {'operation': 'adopt_recipe', 'path': str(root)}
    missing = framed(payload)
    missing.pop('expected_context')
    result, events = call_worker(missing)
    assert result.returncode == 2 and events[-1]['data']['code'] == 'review_journal_conflict'
    assert not (root/'recipes').exists()
    result, _ = call_worker(payload)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('value', [True, None, '', 'bad', 'a'*63])
def test_native_context_has_an_exact_optional_boundary(value):
    frame = framed({'operation': 'open_project', 'path': '/unused'})
    frame['expected_context'] = value
    with pytest.raises(InputError, match='Contexte attendu'):
        unwrap(frame)


def test_native_execution_keeps_the_project_lock_between_publications(root):
    payload = {'operation': 'configure', 'path': str(root)}
    expected = review_journal.inspect(root)['state_sha256']
    with execution('locked-native', payload, expected):
        result = subprocess.run([sys.executable, '-I', '-c',
                                'from oxypanel import projects; import sys; projects.configure(sys.argv[1],{}, {}, {})',
                                str(root)], capture_output=True, text=True, timeout=10)
        assert result.returncode != 0 and 'écriture est déjà en cours' in result.stderr
    assert review_journal.inspect(root)['state_sha256'] == expected


def test_directory_move_keeps_one_invocation_and_monotonic_publication_ids(tmp_path):
    from oxypanel.worker_execution import moved_root
    source=tmp_path/'source.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    before,after=tmp_path/'before',tmp_path/'after'
    payload={'operation':'new_project','path':str(before),'source':str(source)}
    with execution('moving-project',payload):
        projects.new_project(before,source)
        before.rename(after)
        moved_root(before,after)
        project=projects.load(after)[1]
        project['name']='Copie déplacée'
        projects.save(after,project)
    plans=origins(after,'moving-project')
    assert [plan['origin']['publication_index'] for plan in plans]==[1,2]
    assert [plan['request_id'] for plan in plans]==['moving-project',publication_id('moving-project',2)]
    assert all(plan['origin']['request_sha256']==digest(payload) for plan in plans)
    assert review_journal.inspect(after)['state']=='current'
