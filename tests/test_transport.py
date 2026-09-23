from pathlib import Path
import io
import tarfile
import pytest
from oxypanel.transport import pack_case,archive,extract,validate_connection,remote_submit
from oxypanel.mechanical_case import MechanicalCase,read_json,write_json,Loads
from oxypanel.mechanical_study import verified_json
from oxypanel.model import InputError


def test_portable_case_has_no_external_dependency(tmp_path):
    source=Path('examples/mechanical/beam.json').resolve()
    packed=pack_case(source,tmp_path/'packet')
    moved=tmp_path/'moved';moved.mkdir();extract(archive(tmp_path/'packet'),moved)
    case,path=MechanicalCase.load(moved/'case.json')
    assert path.parent==moved
    assert case.source=='source.wkt'
    assert verified_json(moved,'case.json')['source_sha256']
    assert len(list(moved.iterdir()))==3


@pytest.mark.parametrize('name,link', [('../escaped',False),('/tmp/escaped',False),('link',True)])
def test_transport_rejects_traversal_and_links(tmp_path,name,link):
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode='w') as tar:
        item=tarfile.TarInfo(name)
        if link:item.type=tarfile.SYMTYPE;item.linkname='/tmp'
        tar.addfile(item)
    with pytest.raises(InputError):extract(buf.getvalue(),tmp_path)


@pytest.mark.parametrize('host',['-oProxyCommand=bad','host;bad','host\ncommand','',None])
def test_ssh_alias_is_not_a_command(host):
    with pytest.raises((InputError,TypeError)):validate_connection({'host':host,'python':'/opt/venv/bin/python'})


def test_interrupted_submission_keeps_recovery_id(tmp_path,monkeypatch):
    from oxypanel import transport
    connection=tmp_path/'connection.json';write_json(connection,{'host':'configured-linux','python':'/opt/venv/bin/python'})
    def fail(*a,**kw):raise OSError('connection interrupted')
    monkeypatch.setattr(transport,'ssh',fail)
    result=remote_submit('examples/mechanical/beam.json',connection,'aster',tmp_path/'job')
    assert result['execution_status']=='connection_interrupted_or_submission_unknown'
    assert len(result['id'])==32
    assert read_json(tmp_path/'job/remote.json')['id']==result['id']


@pytest.mark.docker
def test_detached_remote_protocol_on_local_linux(tmp_path,monkeypatch):
    import time
    from oxypanel.remote_worker import start,status
    monkeypatch.setenv('ACIER_CORTEN_JOB_ROOT',str(tmp_path/'jobs'))
    pack_case('examples/mechanical/beam.json',tmp_path/'packet')
    identifier='ab'*16
    launched=start(identifier,'calculix',archive(tmp_path/'packet'))
    deadline=time.monotonic()+40
    while time.monotonic()<deadline:
        state=status(identifier)
        if state['execution_status']!='running':break
        time.sleep(.1)
    assert state['execution_status']=='completed'
    result=verified_json(tmp_path/'jobs'/identifier/'result','study.json')
    assert result['numerical_status']=='satisfactory'
    assert result['physical_sha256']==launched['physical_sha256']
    destination=tmp_path/'retrieved';destination.mkdir()
    extract(archive(tmp_path/'jobs'/identifier/'result'),destination)
    assert verified_json(destination,'study.json')['physical_sha256']==launched['physical_sha256']
