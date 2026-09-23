from pathlib import Path
import pytest
from oxypanel import projects
from oxypanel.mechanical_case import read_json,write_json
from oxypanel.model import InputError


def source(tmp_path):
    p=tmp_path/'input.svg';p.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path fill-rule="evenodd" d="M0 0H100V200H0Z M40 50H60V150H40Z"/></svg>');return p


def test_project_reopens_without_original_and_preserves_revisions(tmp_path):
    src=source(tmp_path);root=tmp_path/'project'
    first=projects.new_project(root,src,{'panel_width_mm':100,'panel_height_mm':200})
    src.unlink()
    assert first['project']['dirty']
    with pytest.raises(InputError):projects.calculate_project(root,1,'aster')
    analyzed=projects.analyze_project(root)
    assert not analyzed['project']['dirty'];assert analyzed['panels'][0]['metrics']['holes']==1
    reopened=projects.snapshot(root);assert reopened['project']==analyzed['project']
    p=reopened['project'];p['settings']['thickness_mm']=4
    changed=projects.configure(root,p['settings'],p['mechanical'],p['raster'])
    assert changed['project']['dirty'];assert changed['project']['revisions'][0]['settings']['thickness_mm']==3
    again=projects.analyze_project(root);assert len(again['project']['revisions'])==2
    target=tmp_path/'review';projects.export_review(root,target)
    assert (target/'panel-01.dxf').is_file();assert read_json(target/'review.json')['purpose'].startswith('review_only')
    with pytest.raises(InputError):projects.export_review(root,target)


def test_project_detects_changed_artifacts_and_path_escape(tmp_path):
    root=tmp_path/'project';projects.new_project(root,source(tmp_path),{'panel_width_mm':100,'panel_height_mm':200})
    snapshot=projects.analyze_project(root);revision=root/snapshot['project']['revisions'][0]['directory']
    (revision/'panel-01.wkt').write_text('tampered')
    with pytest.raises(InputError,match='modifié'):projects.export_review(root,tmp_path/'export')
    with pytest.raises(InputError,match='hors'):projects.local_file(root,'../private.txt')


@pytest.mark.docker
def test_project_complete_calculation_and_invalidated_history(tmp_path):
    root=tmp_path/'project';projects.new_project(root,source(tmp_path),{'panel_width_mm':100,'panel_height_mm':200})
    projects.analyze_project(root)
    result=projects.calculate_project(root,1,'calculix',study=False)
    assert result['runs'][0]['execution_status']=='completed';assert result['runs'][0]['current']
    projects.export_review(root,tmp_path/'calculated-review')
    p=result['project'];p['mechanical']['loads']['pressure_MPa']*=2
    changed=projects.configure(root,p['settings'],p['mechanical'],p['raster'])
    assert not changed['runs'][0]['current']
    assert (Path(result['runs'][0]['report_path'])).is_file()


@pytest.mark.docker
def test_worker_cancellation_preserves_project(tmp_path):
    import json,signal,subprocess,sys,time
    root=tmp_path/'project';projects.new_project(root,source(tmp_path),{'panel_width_mm':100,'panel_height_mm':200})
    projects.analyze_project(root)
    child=subprocess.Popen([sys.executable,'-m','oxypanel.desktop_worker'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    child.stdin.write(json.dumps({'operation':'calculate','path':str(root),'panel':1,'solver':'aster','study':True})+'\n');child.stdin.flush()
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        paths=list(root.glob('calculations/*/result/level-*/decks/aster/run.json'))
        if paths and read_json(paths[0])['execution_status']=='running':break
        time.sleep(.05)
    child.send_signal(signal.SIGINT)
    stdout,stderr=child.communicate(timeout=25)
    assert child.returncode==0,(stdout,stderr)
    snapshot=projects.snapshot(root)
    assert snapshot['runs'][0]['execution_status']=='cancelled'
    assert snapshot['runs'][0]['numerical_status']!='satisfactory'
    assert Path(snapshot['runs'][0]['report_path']).is_file()
