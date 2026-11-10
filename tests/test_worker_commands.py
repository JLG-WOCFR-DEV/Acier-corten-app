"""Lost responses replay receipts; crashes never replay domain mutations."""
from copy import deepcopy
import json
import signal
import subprocess
import sys

import pytest

from oxypanel import projects, recipe, review_journal as journal, worker_commands as commands
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import read_json
from oxypanel.model import InputError
from oxypanel.worker_execution import MUTATIONS


@pytest.fixture
def root(tmp_path):
    source = tmp_path/'source.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    root = tmp_path/'project'
    projects.new_project(root, source, {'panel_width_mm': 100, 'panel_height_mm': 200})
    projects.analyze_project(root)
    return root


def frame(root, operation='adopt_recipe', identifier='command-one', **fields):
    return {'protocol_version': 1, 'request_id': identifier, 'expected_context': journal.inspect(root)['state_sha256'],
            'payload': {'operation': operation, 'path': str(root), **fields}}


def call(value):
    result = subprocess.run([sys.executable, '-I', '-m', 'oxypanel.desktop_worker'], text=True,
                            input=json.dumps(value), capture_output=True, timeout=30)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    return result, events[-1]['data']


def test_duplicate_completed_native_request_returns_original_receipt_without_publication(root):
    request = frame(root)
    result, original = call(request)
    assert result.returncode == 0, result.stderr
    before = journal.inspect(root)
    files = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*.json')}
    result, repeated = call(request)
    assert result.returncode == 0, result.stderr
    assert repeated == original and journal.inspect(root) == before
    assert {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*.json')} == files
    assert journal.inspect(root)['state'] == 'current'
    assert original['pending_command'] is None
    assert original['journal_context_sha256'] == before['state_sha256']


def test_request_id_with_another_body_or_changed_project_cannot_replay(root):
    request = frame(root)
    result, _ = call(request)
    assert result.returncode == 0
    changed = deepcopy(request)
    changed['payload']['operation'] = 'analyze'
    before = journal.inspect(root)
    result, error = call(changed)
    assert result.returncode == 2 and error['code'] == 'review_request_conflict'
    assert journal.inspect(root) == before
    project = projects.load(root)[1]
    project['name'] = 'Changed after response'
    projects.save(root, project)
    before = journal.inspect(root)
    result, error = call(request)
    assert result.returncode == 2 and error['code'] == 'review_request_conflict'
    assert journal.inspect(root) == before


def test_multi_publication_recipe_application_is_replayed_as_one_command(root):
    recipe.adopt(root)
    request = frame(root, 'apply_recipe')
    result, original = call(request)
    assert result.returncode == 0, result.stderr
    revisions = len(original['project']['revisions'])
    versions = len(original['project']['source_versions'])
    before = journal.inspect(root)
    result, repeated = call(request)
    assert result.returncode == 0, result.stderr
    assert repeated == original and len(repeated['project']['revisions']) == revisions
    assert len(repeated['project']['source_versions']) == versions
    assert journal.inspect(root) == before


@pytest.mark.parametrize('phase', ['command_started', 'intent', 'published:project.json', 'command_result_staged', 'command_finished'])
def test_sigkill_at_command_boundaries_never_reruns_the_domain_action(root, phase):
    request = frame(root)
    program = '''
import json, os, signal, sys
from oxypanel import desktop_worker, review_journal
phase = sys.argv[1]
def stop(current):
    if current == phase: os.kill(os.getpid(), signal.SIGKILL)
review_journal._checkpoint = stop
raise SystemExit(desktop_worker.main())
'''
    result = subprocess.run([sys.executable, '-I', '-c', program, phase], input=json.dumps(request),
                            text=True, capture_output=True, timeout=30)
    assert result.returncode == -signal.SIGKILL, result.stderr
    before = journal.inspect(root)
    result, response = call(request)
    if phase == 'command_finished':
        assert result.returncode == 0 and response['recipe']['output_ready'] is True
        assert journal.inspect(root) == before
        return
    assert result.returncode == 2 and response['code'] == 'review_journal_pending'
    assert journal.inspect(root) == before
    result, _ = call(frame(root, 'analyze', identifier='another-command'))
    assert result.returncode == 2
    assert journal.inspect(root) == before
    if before['state'] == 'pending':
        journal.resume(root)
    summary = projects.snapshot(root)['pending_command']
    assert summary['request_id'] == 'command-one'
    if phase == 'command_result_staged':
        assert summary['can_finish'] is True
        finished = commands.resolve(root, 'command-one', 'finish')
        assert finished['recipe']['output_ready'] is True
        result, original = call(request)
        assert result.returncode == 0 and original['recipe']['id'] == finished['recipe']['id']
    else:
        epochs = journal.inspect(root)['epochs']
        recovered = commands.resolve(root, 'command-one', 'abandon')
        assert journal.inspect(root)['epochs'] == {k: v+1 for k, v in epochs.items()}
        assert recovered['pending_command'] is None
        result, response = call(request)
        assert result.returncode == 2 and response['code'] == 'review_request_conflict'
    assert journal.inspect(root)['state'] == 'current'


@pytest.mark.parametrize('damage', ['missing_result', 'changed_result', 'future_result', 'linked_intent'])
def test_damaged_command_receipt_is_not_ignored_or_rebuilt(root, tmp_path, damage):
    request = frame(root)
    result, _ = call(request)
    assert result.returncode == 0
    folder = commands._folder(root, 'command-one')
    path = folder/'result.json'
    if damage == 'missing_result':
        path.unlink()
    elif damage == 'changed_result':
        value = read_json(path)
        value['response']['project']['name'] = 'Forged'
        path.write_text(json.dumps(value))
    elif damage == 'future_result':
        value = read_json(path)
        value['schema_version'] = 2
        path.write_text(json.dumps(value))
    else:
        target = tmp_path/'intent-copy.json'
        target.write_bytes((folder/'intent.json').read_bytes())
        (folder/'intent.json').unlink()
        (folder/'intent.json').symlink_to(target)
    before = (root/'project.json').read_bytes()
    result, _ = call(request)
    assert result.returncode == 2 and (root/'project.json').read_bytes() == before
    with pytest.raises(InputError):
        journal.inspect(root)


def test_no_effect_failure_is_terminal_without_invalidating_the_loaded_project_context(root):
    expected = journal.inspect(root)['state_sha256']
    payload = {'operation': 'add_recipe_step', 'path': str(root), 'correction': 'bridge', 'panel': 1, 'parameters': {}}
    with pytest.raises(InputError):
        commands.run(payload, 'invalid-before-effects', expected, dispatch)
    after = journal.inspect(root)
    assert after['state'] == 'current' and after['state_sha256'] == expected
    with pytest.raises(InputError, match='arrêtée'):
        commands.run(payload, 'invalid-before-effects', expected, dispatch)
    assert journal.inspect(root) == after


def test_cancelled_analysis_leaves_no_pending_command_and_no_revision(root, monkeypatch):
    expected = journal.inspect(root)['state_sha256']
    folders = sorted(p.name for p in (root/'revisions').iterdir())
    real = projects.process
    def cancelled(source, target, *args, **kwargs):
        target.mkdir(parents=True)
        (target/'source-import.json').write_text('{}')
        raise KeyboardInterrupt
    monkeypatch.setattr(projects, 'process', cancelled)
    payload = {'operation': 'analyze', 'path': str(root)}
    with pytest.raises(KeyboardInterrupt):
        commands.run(payload, 'cancelled-analysis', expected, dispatch)
    after = journal.inspect(root)
    assert after['state'] == 'current' and after['state_sha256'] == expected
    assert sorted(p.name for p in (root/'revisions').iterdir()) == folders
    assert projects.snapshot(root)['pending_command'] is None
    # The next analysis runs without any resolution step.
    monkeypatch.setattr(projects, 'process', real)
    snapshot = commands.run(payload, 'next-analysis', expected, dispatch)
    assert snapshot['project']['active_revision'] not in folders


def test_legacy_dispatch_cannot_write_past_an_interrupted_native_command(root):
    expected = journal.inspect(root)['state_sha256']
    payload = {'operation': 'adopt_recipe', 'path': str(root)}
    def partially_write(request):
        recipe.adopt(root)
        raise RuntimeError('Owned interruption')
    with pytest.raises(RuntimeError):
        commands.run(payload, 'partial-command', expected, partially_write)
    assert journal.inspect(root)['state'] == 'command_pending'
    before = (root/'project.json').read_bytes()
    with pytest.raises(InputError, match='interrompue'):
        dispatch({'operation': 'analyze', 'path': str(root)})
    with pytest.raises(InputError):
        projects.save(root, projects.load(root)[1])
    assert (root/'project.json').read_bytes() == before
    assert 'adopt_recipe' in MUTATIONS


def test_unlinked_preparation_or_removed_command_events_never_bootstrap_a_repeat(root):
    request = frame(root)
    result, _ = call(request)
    assert result.returncode == 0
    events = sorted((root/'review-journal'/'events').glob('*.json'))
    # Removing the final end is an interrupted command, not permission to rerun.
    events[-1].unlink()
    before = (root/'project.json').read_bytes()
    result, response = call(request)
    assert result.returncode == 2 and response['code'] == 'review_journal_pending'
    assert (root/'project.json').read_bytes() == before
    # A detached preparation is refused by the single chain reader as well.
    folder = root/'review-journal'/'commands'/('0'*64)
    folder.mkdir()
    with pytest.raises(InputError, match='non reliée'):
        journal.inspect(root)


def test_crash_before_command_begin_keeps_unlinked_preparation_without_domain_effect(root):
    request = frame(root)
    before = (root/'project.json').read_bytes()
    program = """
import os,signal
from oxypanel import desktop_worker,review_journal
def stop(phase):
    if phase == 'command_intent_staged': os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
desktop_worker.main()
"""
    result = subprocess.run([sys.executable,'-I','-c',program],input=json.dumps(request),text=True,capture_output=True,timeout=30)
    assert result.returncode == -signal.SIGKILL
    assert (root/'project.json').read_bytes() == before and not (root/'recipes').exists()
    with pytest.raises(InputError,match='non reliée'):
        journal.inspect(root)
    result,_ = call(request)
    assert result.returncode == 2 and (root/'project.json').read_bytes() == before


def test_large_command_receipt_can_finish_and_replay_without_domain_execution(root):
    expected = journal.inspect(root)['state_sha256']
    payload = {'operation': 'adopt_recipe', 'path': str(root)}
    response = {'owned_storage_probe': 'x' * (9 * 1024**2)}
    calls = []
    def execute(request):
        calls.append(request)
        return response
    assert commands.run(payload, 'large-result', expected, execute) == response
    assert commands._folder(root, 'large-result').joinpath('result.json').stat().st_size > journal.MAX_JSON_BYTES
    before = journal.inspect(root)
    assert before['state'] == 'current'
    assert commands.run(payload, 'large-result', expected, execute) == response
    assert len(calls) == 1 and journal.inspect(root) == before


def test_oversized_command_result_stays_pending_without_reexecution(root):
    expected = journal.inspect(root)['state_sha256']
    payload = {'operation': 'adopt_recipe', 'path': str(root)}
    calls = []
    def execute(request):
        calls.append(request)
        return {'owned_storage_probe': 'x' * commands.MAX_RESULT_BYTES}
    with pytest.raises(InputError, match='volumineux'):
        commands.run(payload, 'oversized-result', expected, execute)
    before = journal.inspect(root)
    assert before['state'] == 'command_pending'
    assert not commands._folder(root, 'oversized-result').joinpath('result.json').exists()
    with pytest.raises(InputError, match='interrompue'):
        commands.run(payload, 'oversized-result', expected, execute)
    assert len(calls) == 1 and journal.inspect(root) == before
