import copy
from pathlib import Path
import uuid
import pytest
from oxypanel import projects, settings_drafts as drafts
from oxypanel.motif_catalog import open_motif
from oxypanel.model import InputError


@pytest.fixture
def project(tmp_path):
    root=tmp_path/'project';snapshot=open_motif(root,'preset-rounds')
    return root,snapshot


def editing(snapshot):
    result=copy.deepcopy(drafts.values(snapshot['project']))
    result['settings']['thickness_mm']=1
    return result


def test_crash_reopening_recovers_saisie_without_changing_saved_project(project):
    root,snapshot=project;before=(root/'project.json').read_bytes();identifier=str(uuid.uuid4())
    data=editing(snapshot);data['mechanical']['loads']['pressure_MPa']=None
    drafts.save_draft(root,identifier,1,snapshot['settings_base_sha256'],data)
    reopened=projects.snapshot(root)
    assert (root/'project.json').read_bytes()==before
    assert not reopened['runs'] and not reopened['project']['revisions']
    assert reopened['project']['settings']['thickness_mm']==3
    assert reopened['settings_drafts'][0]['values']==data
    assert reopened['settings_drafts'][0]['status']=='recoverable'
    with pytest.raises(InputError):projects.configure(root,**data)


def test_two_sessions_and_delayed_requests_never_overwrite_newer_values(project):
    root,snapshot=project;a,b=str(uuid.uuid4()),str(uuid.uuid4());data=editing(snapshot);base=snapshot['settings_base_sha256']
    drafts.save_draft(root,a,2,base,data)
    older=editing(snapshot);older['settings']['thickness_mm']=2
    assert drafts.save_draft(root,a,1,base,older)['saved'] is False
    drafts.save_draft(root,b,1,base,older)
    assert len(projects.snapshot(root)['settings_drafts'])==2
    assert next(row for row in drafts.list_drafts(root,snapshot['project']) if row['id']==a)['values']==data


def test_modified_project_conflict_and_explicit_save_resolution(project):
    root,snapshot=project;identifier=str(uuid.uuid4());data=editing(snapshot)
    drafts.save_draft(root,identifier,1,snapshot['settings_base_sha256'],data)
    changed=editing(snapshot);changed['settings']['thickness_mm']=2
    projects.configure(root,**changed)
    assert projects.snapshot(root)['settings_drafts'][0]['status']=='conflict'
    with pytest.raises(InputError,match='a changé'):drafts.save_draft(root,identifier,2,snapshot['settings_base_sha256'],data)
    projects.configure(root,**data)
    assert projects.snapshot(root)['settings_drafts']==[]


def test_dismissed_session_stays_closed_and_is_preserved(project):
    root,snapshot=project;identifier=str(uuid.uuid4());base=snapshot['settings_base_sha256']
    drafts.save_draft(root,identifier,1,base,editing(snapshot));drafts.dismiss(root,identifier)
    assert projects.snapshot(root)['settings_drafts']==[]
    assert (root/'editing-drafts'/f'{identifier}.json').is_file()
    with pytest.raises(InputError,match='fermée'):drafts.save_draft(root,identifier,2,base,editing(snapshot))


def test_interrupted_write_preserves_previous_recovery(project,monkeypatch):
    root,snapshot=project;identifier=str(uuid.uuid4());base=snapshot['settings_base_sha256'];data=editing(snapshot)
    drafts.save_draft(root,identifier,1,base,data)
    before=(root/'editing-drafts'/f'{identifier}.json').read_bytes();real=Path.replace
    def interrupt(path,dest):
        if str(dest).endswith(f'{identifier}.json'):raise OSError('interruption')
        return real(path,dest)
    monkeypatch.setattr(Path,'replace',interrupt)
    with pytest.raises(OSError):drafts.save_draft(root,identifier,2,base,data)
    assert (root/'editing-drafts'/f'{identifier}.json').read_bytes()==before


def test_malformed_and_future_drafts_are_reported_without_overwriting(project):
    root,snapshot=project;identifier=str(uuid.uuid4());folder=root/'editing-drafts';folder.mkdir();path=folder/f'{identifier}.json'
    path.write_text('{"schema_version":99}')
    assert projects.snapshot(root)['settings_drafts'][0]['status']=='unreadable'
    with pytest.raises(InputError):drafts.save_draft(root,identifier,1,snapshot['settings_base_sha256'],editing(snapshot))
    assert path.read_text()=='{"schema_version":99}'


@pytest.mark.parametrize('bad', [float('nan'),float('inf'),True,'1'])
def test_wrong_leaf_types_refused(project,bad):
    root,snapshot=project;data=editing(snapshot);data['settings']['thickness_mm']=bad
    with pytest.raises(InputError):drafts.save_draft(root,str(uuid.uuid4()),1,snapshot['settings_base_sha256'],data)
    assert not (root/'editing-drafts').exists()


def test_worker_process_restart_recovers_file(project):
    import json,subprocess,sys
    root,snapshot=project;data=editing(snapshot)
    command=[sys.executable,'-m','oxypanel.desktop_worker']
    def call(payload):
        result=subprocess.run(command,input=json.dumps(payload),text=True,capture_output=True,check=True)
        response=json.loads(result.stdout.splitlines()[-1]);assert response['event']=='result';return response['data']
    assert call({'operation':'save_settings_draft','path':str(root),'id':str(uuid.uuid4()),'sequence':1,
                 'base_sha256':snapshot['settings_base_sha256'],'values':data})['saved']
    assert call({'operation':'open_project','path':str(root)})['settings_drafts'][0]['values']==data


def test_optional_mechanical_modes_survive_reopening_and_explicit_apply(project):
    root,snapshot=project;before=(root/'project.json').read_bytes();data=editing(snapshot)
    data['mechanical']['mesh'].update(contour_order='canonical_v1',size_source_policy='background_field',local_size_mm=5)
    data['mechanical']['aster_postprocessing']='force'
    identifier=str(uuid.uuid4())
    drafts.save_draft(root,identifier,1,snapshot['settings_base_sha256'],data)
    reopened=projects.snapshot(root)
    assert reopened['settings_drafts'][0]['status']=='recoverable'
    assert reopened['settings_drafts'][0]['values']==data
    assert (root/'project.json').read_bytes()==before
    projects.configure(root,**data)
    assert projects.snapshot(root)['settings_drafts']==[]
    # A prior-form draft can explicitly return to omitted/default modes.
    updated=projects.snapshot(root);old=editing(snapshot)
    drafts.save_draft(root,str(uuid.uuid4()),1,updated['settings_base_sha256'],old)
    assert projects.snapshot(root)['settings_drafts'][0]['values']==old


@pytest.mark.parametrize('field,value',[
    ('contour_order','automatic'),('contour_order',None),('contour_order',True),
    ('contour_order',[]),('size_source_policy','unknown'),('unknown_option','canonical_v1'),
])
def test_optional_modes_do_not_allow_unknown_fields_or_values(project,field,value):
    root,snapshot=project;data=editing(snapshot);data['mechanical']['mesh'][field]=value
    with pytest.raises(InputError):
        drafts.save_draft(root,str(uuid.uuid4()),1,snapshot['settings_base_sha256'],data)
    assert not (root/'editing-drafts').exists()


def test_new_optional_mode_does_not_allow_removing_required_fields(project):
    root,snapshot=project;data=editing(snapshot)
    data['mechanical']['mesh']['contour_order']='canonical_v1'
    del data['mechanical']['mesh']['size_mm']
    with pytest.raises(InputError):
        drafts.save_draft(root,str(uuid.uuid4()),1,snapshot['settings_base_sha256'],data)
