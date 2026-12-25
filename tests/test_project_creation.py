"""Real native creation repetitions, preserved preparations and process interruption."""
from copy import deepcopy
import json
from pathlib import Path
import signal
import subprocess
import sys

import pytest

from oxypanel import composition_library, composition_variants, projects, project_creation as creation, project_backup, review_journal as journal
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError
from oxypanel.worker_commands import run
from oxypanel.motif_catalog import read_catalog


@pytest.fixture
def creation_request(tmp_path):
    source = tmp_path/'source.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    return {'operation':'new_project','path':str(tmp_path/'created'),'source':str(source),
            'settings':{'panel_width_mm':100,'panel_height_mm':200}}


def destination(creation_request):
    return Path(creation_request.get('destination',creation_request.get('path')))


def call(creation_request, identifier='creation-one'):
    frame = {'protocol_version':1,'request_id':identifier,'payload':creation_request}
    result = subprocess.run([sys.executable,'-I','-m','oxypanel.desktop_worker'],input=json.dumps(frame),
                            text=True,capture_output=True,timeout=30)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    return result,events[-1]['data']


def bytes_in(root):
    return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file() and p.name not in ('.writer.lock','.running.lock')}


def kept_composition(tmp_path):
    svg = tmp_path/'base.svg'
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="900mm" height="1800mm" viewBox="0 0 900 1800">'
                   '<path fill-rule="evenodd" d="M0 0H900V1800H0Z M45 95H855V1685H45Z"/></svg>',encoding='utf8')
    root = tmp_path/'composed'
    projects.new_project(root,svg,{'panel_width_mm':900,'panel_height_mm':1800,'thickness_mm':3})
    projects.analyze_project(root)
    card = composition_variants.propose_composition_variants(root,1,family='bamboo',base_seed=1,cane_count=4)['variants'][0]
    library = tmp_path/'library'
    entry = composition_library.save_entry(root,1,title='Bambous',parameters=card['parameters'],
                                           provenance={'source':'atelier','rights':'internal_project'},library_dir=library)
    return library,entry['id']


@pytest.mark.parametrize('operation',sorted(creation.OPERATIONS-creation.MANAGED))
def test_native_creations_and_restore_replay_one_receipt_without_a_second_project(creation_request,operation,tmp_path):
    creation_request['operation'] = operation
    if operation == 'restore_project':
        original = tmp_path/'original'
        projects.new_project(original,creation_request['source'],creation_request['settings'])
        projects.analyze_project(original)
        original_state = journal.inspect(original)
        archive = tmp_path/'archive.zip'
        project_backup.backup_project(original,archive)
        creation_request = {'operation':operation,'archive':str(archive),'destination':creation_request['path']}
    elif operation == 'create_project_from_composition':
        library,entry = kept_composition(tmp_path)
        creation_request = {'operation':operation,'entry_id':entry,'destination':creation_request['path'],
                            'title':'Bambous repris','library_dir':str(library)}
    elif operation != 'new_project':
        rows = read_catalog()['entries']
        key = {'new_project_from_motif':'motif','new_project_from_trial':'trial','new_project_from_preset':'preset'}[operation]
        row = rows[0] if key=='motif' else next(row for row in rows if row.get('legacy',{}).get('kind')==key)
        creation_request = {'operation':operation,'path':creation_request['path'],key:row['id'] if key=='motif' else row['legacy']['id']}
    result,response = call(creation_request)
    assert result.returncode == 0,result.stderr+' '+str(response)
    root = destination(creation_request)
    history = creation._read(root)
    assert [event['action'] for event in history['events']] == ['begin','prepared','published']
    assert creation.inspect(root)['creation']['state']=='published'
    assert journal.inspect(root)['authorizes_export'] is False
    snapshot = projects.snapshot(root)
    if operation=='restore_project':
        assert response['directory']==str(root) and Path(response['preserved_directory']).is_dir()
        assert response['review_status']=='revalidation_required'
        assert response['review_epochs']=={k:v+1 for k,v in original_state['epochs'].items()}
    else:
        assert response == snapshot
    before = bytes_in(root.parent)
    result,repeated = call(creation_request)
    assert result.returncode == 0,result.stderr+' '+str(repeated)
    assert repeated == response and bytes_in(root.parent)==before
    assert history==creation._read(root)


@pytest.mark.parametrize('phase',['creation_intent_staged','creation_started','intent','creation_result_staged',
                                  'creation_prepared','creation_before_publication','creation_published','creation_finished'])
def test_sigkill_creation_never_reexecutes_domain_and_prepared_copy_finishes_explicitly(creation_request,phase):
    frame = {'protocol_version':1,'request_id':'creation-one','payload':creation_request}
    program = '''
import os,signal,sys
from oxypanel import desktop_worker,review_journal
phase=sys.argv[1]
def stop(value):
    if value==phase: os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
raise SystemExit(desktop_worker.main())
'''
    result = subprocess.run([sys.executable,'-I','-c',program,phase],input=json.dumps(frame),text=True,capture_output=True,timeout=30)
    assert result.returncode == -signal.SIGKILL,result.stderr
    root = destination(creation_request)
    before = bytes_in(root.parent)
    repeated,error = call(creation_request)
    if phase=='creation_finished':
        assert repeated.returncode == 0 and error['path']==str(root)
    else:
        assert repeated.returncode==2 and error['code']=='project_creation_pending'
    assert bytes_in(root.parent)==before
    state = creation.inspect(root)['creation']
    if phase=='creation_finished':
        assert state['state']=='published'
        return
    if phase in ('creation_intent_staged','creation_started','intent'):
        assert not state['can_finish'] and state['can_abandon']
        preserved = bytes_in(creation._folder(root))
        resolved = creation.resolve(str(root),state['context_sha256'],'abandon')
        assert resolved['state']=='abandoned' and not root.exists()
        assert all(creation._folder(root).joinpath(name).read_bytes()==data for name,data in preserved.items())
        result,error = call(creation_request)
        assert result.returncode==2 and error['code']=='review_request_conflict'
    else:
        assert state['can_finish']
        finished = creation.resolve(str(root),state['context_sha256'],'finish')
        assert finished['path']==str(root) and journal.inspect(root)['state']=='current'
        result,response = call(creation_request)
        assert result.returncode==0 and response==finished


def test_creation_identity_body_and_changed_destination_are_refused(creation_request):
    result,_ = call(creation_request)
    assert result.returncode==0
    before = bytes_in(destination(creation_request).parent)
    changed = deepcopy(creation_request)
    changed['settings']['panel_width_mm'] = 120
    result,error = call(changed)
    assert result.returncode==2 and error['code']=='review_request_conflict'
    changed['path'] += '-other'
    result,error = call(changed)
    assert result.returncode==2 and error['code']=='review_request_conflict'
    assert bytes_in(destination(creation_request).parent)==before
    (destination(creation_request)/'user-note.txt').write_text('New user content')
    before = bytes_in(destination(creation_request).parent)
    result,error = call(creation_request)
    assert result.returncode==2 and error['code']=='review_request_conflict'
    assert bytes_in(destination(creation_request).parent)==before


@pytest.mark.parametrize('race',['empty_directory','file','symlink'])
def test_atomic_publication_never_replaces_a_concurrent_destination(creation_request,monkeypatch,race,tmp_path):
    root = destination(creation_request)
    outside = tmp_path/'outside.txt'
    outside.write_text('private sentinel')
    def stop(phase):
        if phase=='creation_before_publication':
            if race=='empty_directory':
                root.mkdir()
            elif race=='file':
                root.write_text('foreign content')
            else:
                root.symlink_to(outside)
    monkeypatch.setattr(journal,'_checkpoint',stop)
    with pytest.raises(OSError):
        run(creation_request,'race-one',None,dispatch)
    if race=='empty_directory':
        assert root.is_dir() and not list(root.iterdir())
    elif race=='file':
        assert root.read_text()=='foreign content'
    else:
        assert root.is_symlink() and outside.read_text()=='private sentinel'
    assert creation._folder(root).joinpath('project','project.json').is_file()


@pytest.mark.parametrize('damage',['result','manifest','event','linked_stage'])
def test_prepared_creation_damage_refuses_publication_and_keeps_files(creation_request,monkeypatch,damage,tmp_path):
    root = destination(creation_request)
    def stop(phase):
        if phase=='creation_prepared':
            raise RuntimeError('Owned interruption')
    with monkeypatch.context() as owned:
        owned.setattr(journal,'_checkpoint',stop)
        with pytest.raises(RuntimeError):
            run(creation_request,'damage-one',None,dispatch)
    state = creation.inspect(root)['creation']
    folder = creation._folder(root)
    if damage=='linked_stage':
        outside = tmp_path/'outside-project'
        (folder/'project').rename(outside)
        (folder/'project').symlink_to(outside,target_is_directory=True)
    else:
        path = folder/'result.json' if damage=='result' else folder/'prepared.json' if damage=='manifest' else sorted((folder/'events').glob('*.json'))[0]
        path.write_text('{')
    with pytest.raises(InputError):
        creation.resolve(str(root),state['context_sha256'],'finish')
    assert not root.exists() and folder.exists()


def test_creation_source_change_during_preparation_is_not_published(creation_request,monkeypatch):
    root = destination(creation_request)
    def mutate(payload):
        result = dispatch(payload)
        Path(creation_request['source']).write_text('Changed source')
        return result
    with pytest.raises(InputError,match='source a changé'):
        run(creation_request,'changed-source',None,mutate)
    assert not root.exists() and creation._folder(root).joinpath('project','project.json').exists()


@pytest.mark.parametrize('phase',['intent','creation_prepared','creation_published'])
def test_interrupted_restore_preserves_archive_and_replaced_root_with_no_implicit_rerun(creation_request,tmp_path,phase):
    original = tmp_path/'original'
    projects.new_project(original,creation_request['source'],creation_request['settings'])
    projects.analyze_project(original)
    old = journal.inspect(original)
    old_project = (original/'project.json').read_bytes()
    archive = tmp_path/'archive.zip'
    project_backup.backup_project(original,archive)
    archive_bytes = archive.read_bytes()
    root = destination(creation_request)
    payload = {'operation':'restore_project','archive':str(archive),'destination':str(root)}
    frame = {'protocol_version':1,'request_id':'restore-one','payload':payload}
    program = '''
import os,signal,sys
from oxypanel import desktop_worker,review_journal
phase=sys.argv[1]
def stop(value):
    if value==phase: os.kill(os.getpid(),signal.SIGKILL)
review_journal._checkpoint=stop
raise SystemExit(desktop_worker.main())
'''
    result = subprocess.run([sys.executable,'-I','-c',program,phase],input=json.dumps(frame),text=True,capture_output=True,timeout=30)
    assert result.returncode == -signal.SIGKILL,result.stderr
    before = bytes_in(root.parent)
    result,error = call(payload,'restore-one')
    assert result.returncode == 2 and error['code']=='project_creation_pending'
    assert bytes_in(root.parent)==before and archive.read_bytes()==archive_bytes
    state = creation.inspect(root)['creation']
    if phase=='intent':
        assert not state['can_finish'] and state['can_abandon']
        creation.resolve(str(root),state['context_sha256'],'abandon')
        assert not root.exists()
        assert list(creation._folder(root).glob('.restoring-*'))
    else:
        assert state['can_finish']
        snapshot = creation.resolve(str(root),state['context_sha256'],'finish')
        assert snapshot['project']['review_journal']['epochs']=={k:v+1 for k,v in old['epochs'].items()}
        preserved = root/snapshot['project']['restoration']['preserved_directory']
        assert (preserved/'project.json').read_bytes()==old_project
        assert archive.read_bytes()==archive_bytes


def test_stale_resolution_and_third_version_of_prepared_files_cannot_publish(creation_request,monkeypatch):
    root = destination(creation_request)
    def stop(phase):
        if phase=='creation_prepared':
            raise RuntimeError('Owned interruption')
    with monkeypatch.context() as owned:
        owned.setattr(journal,'_checkpoint',stop)
        with pytest.raises(RuntimeError):
            run(creation_request,'stale-one',None,dispatch)
    state = creation.inspect(root)['creation']
    with pytest.raises(InputError,match='affichée a changé'):
        creation.resolve(str(root),'a'*64,'finish')
    stage = creation._folder(root)/'project'
    (stage/'sources'/'original.svg').write_text('Third content')
    before = bytes_in(stage)
    with pytest.raises(InputError,match='copie du projet a changé'):
        creation.resolve(str(root),state['context_sha256'],'finish')
    assert bytes_in(stage)==before and not root.exists()


def test_creation_receipts_do_not_appear_as_incomplete_projects_in_the_library(creation_request):
    from oxypanel.drafts import list_drafts
    result, snapshot = call(creation_request)
    assert result.returncode == 0
    listed = list_drafts(root=destination(creation_request).parent)
    assert [row['path'] for row in listed['drafts']]==[snapshot['path']]
    assert listed['drafts'][0]['state']=='ready'


def test_image_brief_creation_replays_against_the_original_png(tmp_path):
    from PIL import Image, ImageDraw
    from oxypanel import cutting_workflow
    from oxypanel.conformance import default_spec
    from oxypanel.mechanical_case import file_digest

    source = tmp_path / "masque.png"
    image = Image.new("L", (200, 200), color=0)
    ImageDraw.Draw(image).rectangle((40, 40, 160, 160), fill=255)
    image.save(source)
    root = tmp_path / "projet"
    mask = dict(spec=default_spec(), description="Cadre", prompt="Masque noir.", target=60, tolerance=5)
    request = dict(operation="new_project", path=str(root), source=str(source), image_brief=mask)
    first, _ = call(request)
    assert first.returncode == 0, first.stdout
    replay, _ = call(request)
    assert replay.returncode == 0, replay.stdout
    brief = cutting_workflow.load_project_brief(root)
    assert brief["image_mask"]["original_sha256"] == file_digest(source)
    assert brief["source_sha256"] == file_digest(root / "sources/masque.svg")


def test_a_repaired_mask_import_tells_what_the_repair_changed(tmp_path):
    from PIL import Image, ImageDraw
    from oxypanel.conformance import default_spec

    source = tmp_path / "masque.png"
    image = Image.new("L", (1600, 1600), color=255)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1599, 1599), outline=0, width=90)
    draw.ellipse((600, 600, 1000, 1000), fill=0)  # floating metal: the repair links it to the frame
    image.save(source)
    mask = dict(spec=default_spec(), description="Disque", prompt="Masque noir.", target=40, tolerance=20,
                local_attachments=True)
    done, _ = call(dict(operation="new_project", path=str(tmp_path / "projet"), source=str(source), image_brief=mask))
    assert done.returncode == 0, done.stdout
    assert "Raccords locaux appliqués : cadre déjà présent, 1 pont ajouté" in done.stdout


def test_a_mask_cleaned_before_its_trace_is_announced(tmp_path):
    from PIL import Image, ImageDraw
    from oxypanel.conformance import default_spec

    source = tmp_path / "masque.png"
    image = Image.new("L", (400, 400), color=0)
    draw = ImageDraw.Draw(image)
    draw.rectangle((60, 60, 199, 199), fill=255)
    draw.rectangle((200, 200, 339, 339), fill=255)  # two openings meeting by one corner: nothing to cut there
    image.save(source)
    mask = dict(spec=default_spec(), description="Coins", prompt="Masque noir.", target=75, tolerance=20)
    done, _ = call(dict(operation="new_project", path=str(tmp_path / "projet"), source=str(source), image_brief=mask))
    assert done.returncode == 0, done.stdout
    assert "Image nettoyée avant le tracé : les détails de moins de 3 mm" in done.stdout


def test_a_link_the_user_planted_on_the_destination_path_is_refused(tmp_path):
    real = tmp_path/'real'
    real.mkdir()
    (tmp_path/'linked').symlink_to(real, target_is_directory=True)
    with pytest.raises(InputError, match='Lien de destination refusé'):
        creation._destination({'operation': 'new_project', 'path': str(tmp_path/'linked'/'project')})


ROOT_LINK = next((p for p in (Path('/var'), Path('/tmp'), Path('/bin'), Path('/lib')) if p.is_symlink() and p.lstat().st_uid == 0), None)


@pytest.mark.skipif(ROOT_LINK is None, reason='no root-owned top-level link on this system')
def test_a_system_link_owned_by_root_does_not_block_a_destination():
    """macOS keeps temporary folders under `/var -> private/var`; refusing it blocked every creation there."""
    wanted = ROOT_LINK/'acier-corten-absent'/'project'
    assert creation._destination({'operation': 'new_project', 'path': str(wanted)}) == wanted.resolve()
