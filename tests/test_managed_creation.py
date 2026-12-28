"""Native managed copies retain one destination, source lock and recovery choices."""
from copy import deepcopy
from pathlib import Path
import json
import os
import signal
import subprocess
import sys

import pytest

from oxypanel import drafts, projects, project_creation as creation, review_journal as journal
from oxypanel.desktop_worker import dispatch
from oxypanel.worker_commands import run

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="200mm" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>'
SPEC = {'width_mm':100,'height_mm':200,'thickness_mm':3,'bridge_mm':4,'hole_mm':3,
        'border_mm':5,'tolerance_mm':.15,'process':'laser','material':'Acier','supplier':'À confirmer'}


def isolate_library(monkeypatch, base):
    # drafts.library_root() reads XDG_DATA_HOME only on Linux; macOS derives it from HOME and
    # Windows from LOCALAPPDATA. Redirect the variable the platform actually reads, so neither
    # this process nor its worker subprocesses ever touch the user's real library.
    if sys.platform == 'darwin':
        # Keep caches that also follow HOME (ezdxf's font cache) where they were, outside the
        # redirected home, which may be a project the test compares byte for byte.
        monkeypatch.setenv('XDG_CACHE_HOME',os.environ.get('XDG_CACHE_HOME') or str(Path.home()/'.cache'))
        monkeypatch.setenv('HOME',str(base))
    elif sys.platform == 'win32':
        monkeypatch.setenv('LOCALAPPDATA',str(base))
    else:
        monkeypatch.setenv('XDG_DATA_HOME',str(base))


@pytest.fixture
def managed(tmp_path, monkeypatch):
    isolate_library(monkeypatch,tmp_path/'data')
    source = tmp_path/'source.svg'
    source.write_text(SVG)
    root = tmp_path/'source-project'
    projects.new_project(root, source, {'panel_width_mm':100,'panel_height_mm':200})
    projects.analyze_project(root)
    expected = journal.inspect(root)['state_sha256']
    payloads = {'create_motif_draft':{'operation':'create_motif_draft','motif':'preset-rounds'},
                'create_generated_svg_draft':{'operation':'create_generated_svg_draft','svg':SVG,'spec':SPEC,'prompt':'Un motif'},
                'duplicate_project':{'operation':'duplicate_project','path':str(root),'expected_updated_utc':projects.load(root)[1]['updated_utc'],'name':'Essai'}}
    return root, expected, payloads


def bytes_in(root):
    return {str(path.relative_to(root)):path.read_bytes() for path in root.rglob('*') if path.is_file() and path.name not in ('.writer.lock','.running.lock')}


def frame(payload, expected=None, identifier='managed-one'):
    return {'protocol_version':1,'request_id':identifier,'payload':payload,**({'expected_context':expected} if expected else {})}


def call(value):
    result = subprocess.run([sys.executable,'-I','-m','oxypanel.desktop_worker'],input=json.dumps(value),text=True,capture_output=True,timeout=30)
    return result,[json.loads(line) for line in result.stdout.splitlines()][-1]['data']


@pytest.mark.parametrize('operation',sorted(creation.MANAGED))
def test_native_managed_creation_replays_one_copy_with_original_source_unchanged(managed,operation):
    source, expected, payloads = managed
    request = frame(payloads[operation],expected if operation=='duplicate_project' else None)
    before = bytes_in(source)
    state = journal.inspect(source)
    result,response = call(request)
    assert result.returncode == 0,result.stderr+' '+str(response)
    root = Path(response['path'])
    assert root.parent == drafts.library_root() and root.is_dir()
    assert response == projects.snapshot(root)
    assert bytes_in(source)==before and journal.inspect(source)==state
    assert journal.inspect(root)['state']=='current' and journal.inspect(root)['authorizes_export'] is False
    history = creation._read(root)
    assert [event['action'] for event in history['events']] == ['begin','prepared','published']
    if operation=='duplicate_project':
        assert history['intent']['expected_context']==expected
        assert response['project']['review_journal']['epochs']=={k:v+1 for k,v in state['epochs'].items()}
        assert response['project']['variant_origin']['project_sha256']==projects.file_digest(source/'project.json')
        assert (history['folder']/'source.acier.zip').is_file()
        origins = [json.loads(path.read_text())['origin'] for path in (root/'review-journal'/'transactions').glob('*/manifest.json')
                   if json.loads(path.read_text()).get('origin',{}).get('request_id')=='managed-one']
        assert sorted(row['publication_index'] for row in origins)==[1,2]
        assert all(row['expected_context']==expected and row['request_sha256']==history['intent']['request_sha256'] for row in origins)
    elif operation=='create_generated_svg_draft':
        assert response['project']['source']['original_name']=='motif-chatgpt.svg'
        assert response['project']['import_origin']['provenance']['provider_connected'] is False
        assert (root/'cutting-brief.json').is_file() and response['panels']
    frozen = bytes_in(drafts.library_root())
    result,repeated = call(request)
    assert result.returncode==0,result.stderr+' '+str(repeated)
    assert repeated==response and bytes_in(drafts.library_root())==frozen
    assert len(drafts.list_drafts()['drafts'])==1


@pytest.mark.parametrize('operation',sorted(creation.MANAGED))
@pytest.mark.parametrize('phase',['creation_started','intent','creation_prepared','creation_published'])
def test_sigkill_managed_creation_preserves_source_and_never_repeats_domain(managed,operation,phase):
    source,expected,payloads = managed
    payload = payloads[operation]
    request = frame(payload,expected if operation=='duplicate_project' else None)
    source_before = bytes_in(source)
    program = '''
import os,signal,sys
from oxypanel import desktop_worker,review_journal
phase=sys.argv[1]
def stop(value):
    if value==phase: os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
raise SystemExit(desktop_worker.main())
'''
    result = subprocess.run([sys.executable,'-I','-c',program,phase],input=json.dumps(request),text=True,capture_output=True,timeout=30)
    assert result.returncode==-signal.SIGKILL,result.stderr
    assert bytes_in(source)==source_before and journal.inspect(source)['state']=='current'
    destination = creation._destination(payload,'managed-one')
    before = bytes_in(drafts.library_root())
    result,error = call(request)
    assert result.returncode==2 and error['code']=='project_creation_pending'
    assert bytes_in(drafts.library_root())==before and bytes_in(source)==source_before
    state = creation.inspect(destination)['creation']
    if phase in ('creation_prepared','creation_published'):
        assert state['can_finish']
        finished = creation.resolve(str(destination),state['context_sha256'],'finish')
        assert finished['path']==str(destination) and journal.inspect(destination)['state']=='current'
        if operation=='duplicate_project':
            assert finished['project']['variant_origin']['name']==projects.load(source)[1]['name']
        if operation=='create_generated_svg_draft':
            assert finished['panels'] and (destination/'cutting-brief.json').is_file()
    else:
        assert not state['can_finish'] and state['can_abandon']
        preserved = bytes_in(creation._folder(destination))
        stopped = creation.resolve(str(destination),state['context_sha256'],'abandon')
        assert stopped['state']=='abandoned' and not destination.exists()
        assert all((creation._folder(destination)/name).read_bytes()==value for name,value in preserved.items())
    assert bytes_in(source)==source_before


def test_duplicate_stale_source_fails_before_library_or_receipt_effects(managed):
    source,expected,payloads = managed
    payload = payloads['duplicate_project']
    project = projects.load(source)[1]
    project['settings']['panel_width_mm']=120
    projects.save(source,project)
    before = bytes_in(source)
    result,error = call(frame(payload,expected))
    assert result.returncode==2 and error['code']=='review_journal_conflict'
    assert bytes_in(source)==before and not drafts.library_root().exists()


def test_new_native_id_cannot_start_the_same_managed_request_while_pending(managed,monkeypatch):
    source,expected,payloads = managed
    payload = payloads['create_motif_draft']
    def stop(phase):
        if phase=='creation_prepared':
            raise RuntimeError('Owned interruption')
    with monkeypatch.context() as owned:
        owned.setattr(journal,'_checkpoint',stop)
        with pytest.raises(RuntimeError):
            run(payload,'first-copy',None,dispatch)
    before = bytes_in(drafts.library_root())
    result,error = call(frame(payload,identifier='second-copy'))
    assert result.returncode==2 and error['code']=='project_creation_pending'
    assert bytes_in(drafts.library_root())==before
    first = creation._destination(payload,'first-copy')
    state = creation.inspect(first)['creation']
    creation.resolve(str(first),state['context_sha256'],'abandon')
    result,response = call(frame(payload,identifier='second-copy'))
    assert result.returncode==0 and response['path']!=str(first)


def test_duplicate_receipt_refuses_same_id_changed_body_or_changed_source(managed):
    source,expected,payloads = managed
    payload = payloads['duplicate_project']
    request = frame(payload,expected)
    result,response = call(request)
    assert result.returncode==0
    before = bytes_in(drafts.library_root())
    changed = deepcopy(request)
    changed['payload']['name']='Autre essai'
    result,error = call(changed)
    assert result.returncode==2 and error['code']=='review_request_conflict'
    assert bytes_in(drafts.library_root())==before
    (source/'note.txt').write_text('Un ajout au projet source')
    result,error = call(request)
    assert result.returncode==2 and error['code']=='review_request_conflict'
    assert bytes_in(drafts.library_root())==before
    source.rename(source.with_name('source-unavailable'))
    assert projects.snapshot(response['path'])['project']['name']=='Essai'


def test_path_shaped_variant_label_is_preserved_in_the_returned_snapshot(managed,monkeypatch):
    from tempfile import TemporaryDirectory
    from oxypanel import project_variants
    source,expected,payloads = managed
    payload = payloads['duplicate_project']
    # The label must stay within the 120-character name limit; macOS's per-user TMPDIR
    # (/var/folders/xx/.../T) or a long Linux TMPDIR alone can exceed 50 characters, so use /tmp when available.
    short_tmp = '/tmp' if sys.platform != 'win32' and Path('/tmp').is_dir() else None
    with TemporaryDirectory(prefix='ac-', dir=short_tmp) as temporary:
        library = Path(temporary)
        monkeypatch.setattr(drafts,'library_root',lambda:library)
        monkeypatch.setattr(project_variants,'library_root',lambda:library)
        destination = creation._destination(payload,'label-one')
        label = str(creation._folder(destination)/'project')
        assert len(label)<=120
        payload['name']=label
        response = run(payload,'label-one',expected,dispatch)
        assert response['project']['name']==label
        assert response==projects.snapshot(destination)


@pytest.mark.parametrize('operation',sorted(creation.MANAGED))
def test_library_discovers_prepared_managed_copies_without_writing_or_exposing_receipt_folders(managed,monkeypatch,operation):
    source,expected,payloads = managed
    payload = payloads[operation]
    def stop(phase):
        if phase=='creation_prepared':
            raise RuntimeError('Owned interruption')
    with monkeypatch.context() as owned:
        owned.setattr(journal,'_checkpoint',stop)
        with pytest.raises(RuntimeError):
            run(payload,'library-one',expected if operation=='duplicate_project' else None,dispatch)
    before = bytes_in(drafts.library_root())
    listed = drafts.list_drafts()
    assert listed['drafts']==[] and listed['unreadable_creations']==[]
    assert len(listed['pending_creations'])==1
    row = listed['pending_creations'][0]
    assert row['creation']['state']=='prepared' and row['creation']['can_finish']
    assert row['path']==str(creation._destination(payload,'library-one'))
    assert row['name']=='Essai' if operation=='duplicate_project' else bool(row['name'])
    assert bytes_in(drafts.library_root())==before
    result,response = call(frame({'operation':'resolve_project_creation','path':row['path'],
                                  'expected_creation_context':row['creation']['context_sha256'],'mode':'finish'},identifier='resolve-library'))
    assert result.returncode==0,result.stderr+' '+str(response)
    assert drafts.list_drafts()['pending_creations']==[] and len(drafts.list_drafts()['drafts'])==1


@pytest.mark.parametrize('damage',['truncated','future','linked'])
def test_unreadable_parent_receipt_remains_discoverable_and_does_not_modify_or_follow_outside_files(managed,monkeypatch,damage,tmp_path):
    source,expected,payloads = managed
    payload = payloads['create_motif_draft']
    def stop(phase):
        if phase=='creation_started':
            raise RuntimeError('Owned interruption')
    with monkeypatch.context() as owned:
        owned.setattr(journal,'_checkpoint',stop)
        with pytest.raises(RuntimeError):
            run(payload,'damaged-library',None,dispatch)
    destination = creation._destination(payload,'damaged-library')
    path = creation._folder(destination)/'intent.json'
    if damage=='truncated':
        path.write_text('{')
    elif damage=='future':
        value = json.loads(path.read_text())
        value['schema_version']=2
        path.write_text(json.dumps(value))
    else:
        target = tmp_path/'outside.json'
        target.write_text('private sentinel')
        path.unlink()
        path.symlink_to(target)
    before = bytes_in(drafts.library_root())
    listed = drafts.list_drafts()
    assert listed['drafts']==[] and listed['pending_creations']==[]
    assert len(listed['unreadable_creations'])==1 and listed['unreadable_creations'][0]['reason']
    assert bytes_in(drafts.library_root())==before
    if damage=='linked':
        assert target.read_text()=='private sentinel'


def test_nested_managed_variant_library_is_refused_before_source_or_library_effects(managed,monkeypatch):
    source,expected,payloads = managed
    isolate_library(monkeypatch,source)
    before = bytes_in(source)
    result,error = call(frame(payloads['duplicate_project'],expected))
    assert result.returncode==2 and 'hors du projet' in error['message']
    assert bytes_in(source)==before and not drafts.library_root().exists()


def test_native_independent_variant_preserves_recorded_results_without_recalculation(managed,tmp_path,monkeypatch):
    from test_variant_study import runner
    from test_project_comparison import calculate
    from oxypanel import variant_study
    source = calculate(tmp_path/'numeric-source',monkeypatch,hole=True)
    batch = variant_study.create_from_project(source,1,'aster','run',[1,3])['variant_study_id']
    variant_study.launch_from_project(source,batch,runner=runner(lambda case,seen:None))
    original = projects.snapshot(source)
    before = bytes_in(source)
    def forbidden(*args,**kwargs):
        pytest.fail('Duplication must not launch a new calculation')
    monkeypatch.setattr(projects,'run_case',forbidden)
    monkeypatch.setattr(projects,'run_study',forbidden)
    copied = run({'operation':'duplicate_project','path':str(source),'expected_updated_utc':original['project']['updated_utc'],'name':'Copie calculée'},
                 'numeric-copy',journal.inspect(source)['state_sha256'],dispatch)
    assert copied['project']['history']==original['project']['history']
    assert copied['project']['active_revision']==original['project']['active_revision']
    assert copied['variant_studies'][0]['variants_verified']==2
    assert copied['runs'][0]['results']==original['runs'][0]['results']
    assert bytes_in(source)==before
