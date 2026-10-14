"""Preserved damaged evidence, new lineage, and actual interrupted repair phases."""
import json
import signal
import subprocess
import sys

import pytest

from oxypanel import projects, review_journal as journal, journal_recovery as recovery
from oxypanel.mechanical_case import read_json
from oxypanel.model import FutureSchema, InputError
from oxypanel.review_context import cutting_context


@pytest.fixture
def root(tmp_path):
    source = tmp_path/'source.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    root = tmp_path/'project'
    projects.new_project(root, source, {'panel_width_mm': 100, 'panel_height_mm': 200})
    projects.analyze_project(root)
    return root


def corrupt(root):
    events = sorted((root/journal.FOLDER/'events').glob('*.json'))
    events[0].write_text('{')


def journal_bytes(root):
    return {str(p.relative_to(root/journal.FOLDER)): p.read_bytes() for p in (root/journal.FOLDER).rglob('*') if p.is_file()}


@pytest.mark.parametrize('damage', ['truncated', 'bad_hash', 'missing', 'orphan'])
def test_explicit_repair_preserves_raw_files_and_never_reinstalls_old_binding(root, damage):
    before = journal.inspect(root)
    context = cutting_context(root)
    if damage == 'missing':
        import shutil
        shutil.rmtree(root/journal.FOLDER)
    elif damage == 'orphan':
        folder = root/journal.FOLDER/'commands'/('0'*64)
        folder.mkdir(parents=True)
        (folder/'intent.json').write_text('{')
    elif damage == 'bad_hash':
        events = sorted((root/journal.FOLDER/'events').glob('*.json'))
        value = read_json(events[0])
        value['utc'] = 'modified'
        events[0].write_text(json.dumps(value))
    else:
        corrupt(root)
    raw = journal_bytes(root) if (root/journal.FOLDER).exists() else {}
    project_bytes = (root/'project.json').read_bytes()
    previous_bytes = (root/'project.previous.json').read_bytes()
    description = recovery.describe(root)
    assert description['state'] == 'needed' and description['can_current'] is True
    opened = projects.snapshot(root)
    assert opened['journal_recovery'] == description
    result = recovery.repair(root, description['context_sha256'])
    after = journal.inspect(root)
    assert after['state'] == 'current' and after['authorizes_export'] is False
    assert after['journal_id'] != before['journal_id']
    assert all(after['epochs'][key] > before['epochs'][key] for key in before['epochs'])
    preserved = root/result['project']['journal_recovery']['preserved_directory']
    assert (preserved/'project.json').read_bytes() == project_bytes
    assert (preserved/'project.previous.json').read_bytes() == previous_bytes
    assert all((preserved/'review-journal'/name).read_bytes() == data for name,data in raw.items())
    assert cutting_context(root) == context
    assert result['journal_recovery'] is None and result['pending_save'] is None
    assert result['project']['journal_recovery']['review_status'] == 'revalidation_required'
    old = (root/'project.json').read_bytes()
    again = recovery.repair(root, description['context_sha256'])
    assert again == result and (root/'project.json').read_bytes() == old


@pytest.mark.parametrize('phase', ['repair_intent', 'repair_original_preserved', 'repair_journal_installed', 'published:project.json', 'repair_completed'])
def test_repair_killed_at_owned_boundaries_resumes_without_overwriting_evidence(root, phase):
    before = journal.inspect(root)
    corrupt(root)
    raw = journal_bytes(root)
    description = recovery.describe(root)
    program = '''
import os,signal,sys
from oxypanel import journal_recovery,review_journal
phase=sys.argv[3]
def stop(value):
    if value == phase: os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
journal_recovery.repair(sys.argv[1],sys.argv[2])
'''
    result = subprocess.run([sys.executable,'-I','-c',program,str(root),description['context_sha256'],phase],capture_output=True,timeout=30)
    assert result.returncode == -signal.SIGKILL, result.stderr.decode()
    pending = recovery.describe(root)
    assert pending['state'] == 'interrupted'
    with pytest.raises(InputError,match='récupération'):
        projects.save(root,projects.load(root)[1])
    result = recovery.repair(root, pending['context_sha256'])
    assert result['journal_recovery'] is None
    after = journal.inspect(root)
    assert after['state'] == 'current' and after['epochs'] == {k:v+1 for k,v in before['epochs'].items()}
    preserved = root/result['project']['journal_recovery']['preserved_directory']/'review-journal'
    assert all((preserved/name).read_bytes()==value for name,value in raw.items())
    assert not (root/recovery.PENDING).exists()


def test_recovery_rejects_stale_context_and_future_project_or_journal(root):
    corrupt(root)
    description = recovery.describe(root)
    original = (root/'project.json').read_bytes()
    (root/journal.FOLDER/'changed.json').write_text('{}')
    with pytest.raises(InputError,match='contexte'):
        recovery.repair(root,description['context_sha256'])
    assert (root/'project.json').read_bytes() == original
    identity = read_json(root/journal.FOLDER/'identity.json')
    identity['schema_version'] = 2
    (root/journal.FOLDER/'identity.json').write_text(json.dumps(identity))
    description = recovery.describe(root)
    assert description is None or description['can_current'] is False
    with pytest.raises(FutureSchema):
        recovery._future_and_seed(root,projects.load(root)[1])
    project = read_json(root/'project.json')
    project['schema_version'] = 2
    (root/'project.json').write_text(json.dumps(project))
    with pytest.raises(FutureSchema):
        recovery.repair(root, 'a'*64, 'previous')


def test_unreadable_live_project_can_use_only_an_explicit_validated_previous_copy(root):
    previous = read_json(root/'project.previous.json')
    corrupt(root)
    (root/'project.json').write_text('{')
    description = recovery.describe(root)
    assert not description['can_current'] and description['can_previous']
    result = recovery.repair(root,description['context_sha256'],'previous')
    assert result['project']['settings'] == previous['settings']
    assert result['project']['journal_recovery']['project_copy'] == 'previous'
    preserved = root/result['project']['journal_recovery']['preserved_directory']
    assert (preserved/'project.json').read_text() == '{'


def test_foreign_current_project_during_interrupted_repair_is_preserved(root, monkeypatch):
    corrupt(root)
    description = recovery.describe(root)
    def stop(phase):
        if phase == 'repair_intent':
            raise RuntimeError('Owned interruption')
    with monkeypatch.context() as owned:
        owned.setattr(journal, '_checkpoint', stop)
        with pytest.raises(RuntimeError):
            recovery.repair(root,description['context_sha256'])
    project = read_json(root/'project.json')
    project['name'] = 'Foreign edit'
    (root/'project.json').write_text(json.dumps(project))
    description = recovery.describe(root)
    with pytest.raises(InputError,match='projet a changé'):
        recovery.repair(root,description['context_sha256'])
    assert read_json(root/'project.json')['name'] == 'Foreign edit'


def test_linked_journal_is_never_followed_or_modified_by_recovery(root,tmp_path):
    target = tmp_path/'outside.json'
    target.write_text('private sentinel')
    path = sorted((root/journal.FOLDER/'events').glob('*.json'))[0]
    path.unlink()
    path.symlink_to(target)
    with pytest.raises(InputError,match='Lien'):
        recovery.describe(root)
    assert target.read_text() == 'private sentinel'


@pytest.mark.parametrize('target', ['preserved_project', 'preserved_journal', 'completion'])
def test_repair_resume_validates_preserved_evidence_and_terminal_record(root, monkeypatch, target):
    corrupt(root)
    description = recovery.describe(root)
    phase = 'repair_original_preserved' if target != 'completion' else 'repair_completed'
    def stop(current):
        if current == phase:
            raise RuntimeError('Owned interruption')
    with monkeypatch.context() as owned:
        owned.setattr(journal, '_checkpoint', stop)
        with pytest.raises(RuntimeError):
            recovery.repair(root,description['context_sha256'])
    plan, folder = recovery._plan(root)
    if target == 'preserved_project':
        (folder/'preserved'/'project.json').write_text('{}')
    elif target == 'preserved_journal':
        path = sorted((folder/'preserved'/'review-journal'/'events').glob('*.json'))[0]
        path.write_text('changed evidence')
    else:
        (folder/'complete.json').write_text('{}')
    before = (root/'project.json').read_bytes()
    description = recovery.describe(root)
    with pytest.raises(InputError,match='modifiée'):
        recovery.repair(root,description['context_sha256'])
    assert (root/'project.json').read_bytes() == before and (root/recovery.PENDING).exists()


@pytest.mark.parametrize('version', [2, 3])
def test_workshop_profile_supported_version_can_recover_but_future_is_preserved(root, version):
    from oxypanel import workshop_profile
    current = workshop_profile.load(root)
    current['profile']['rules']['finish']['value'] = 'Brut'
    workshop_profile.save(root, current['etag'], current['profile'])
    before = journal.inspect(root)
    corrupt(root)
    if version == 3:
        for path in (root/journal.FOLDER/'transactions').rglob('after-*.json'):
            value = read_json(path)
            if value.get('kind') == 'WorkshopProfile':
                value['schema_version'] = version
                path.write_text(json.dumps(value))
                break
        else:
            pytest.fail('Owned workshop publication not found')
    raw = journal_bytes(root)
    description = recovery.describe(root)
    if version == 3:
        assert not description['can_current'] and not description['can_previous']
        with pytest.raises(FutureSchema):
            recovery._future_and_seed(root, projects.load(root)[1])
        assert journal_bytes(root) == raw
    else:
        assert description['can_current']
        recovery.repair(root, description['context_sha256'])
        assert journal.inspect(root)['epochs'] == {k: v+1 for k,v in before['epochs'].items()}


def test_interrupted_repair_refuses_linked_candidate_without_touching_target(root, monkeypatch, tmp_path):
    corrupt(root)
    description = recovery.describe(root)
    def stop(phase):
        if phase == 'repair_intent':
            raise RuntimeError('Owned interruption')
    with monkeypatch.context() as owned:
        owned.setattr(journal, '_checkpoint', stop)
        with pytest.raises(RuntimeError):
            recovery.repair(root, description['context_sha256'])
    plan, folder = recovery._plan(root)
    candidate = folder/'new-journal'
    outside = tmp_path/'preserved-candidate'
    candidate.rename(outside)
    raw = {str(p.relative_to(outside)): p.read_bytes() for p in outside.rglob('*') if p.is_file()}
    candidate.symlink_to(outside, target_is_directory=True)
    before = (root/'project.json').read_bytes()
    pending = recovery.describe(root)
    with pytest.raises(InputError, match='Lien'):
        recovery.repair(root, pending['context_sha256'])
    assert (root/'project.json').read_bytes() == before
    assert {str(p.relative_to(outside)): p.read_bytes() for p in outside.rglob('*') if p.is_file()} == raw
