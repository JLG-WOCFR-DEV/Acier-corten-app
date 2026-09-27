import importlib.util
from pathlib import Path
import pytest
from oxypanel.mechanical_case import write_json,file_digest
from oxypanel.model import InputError


def runner():
    path=Path(__file__).resolve().parents[1]/'scripts/run_ramures_canonical.py'
    spec=importlib.util.spec_from_file_location('canonical_runner',path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def fixture(tmp_path,monkeypatch):
    m=runner();(tmp_path/'decks').mkdir();write_json(tmp_path/'mesh.json',{})
    write_json(tmp_path/'case.json',{})
    monkeypatch.setattr(m.MechanicalCase,'load',lambda *a:(None,None))
    p={'id':m.ID,'max_runs':1,'resources':m.LIMITS,'reference_sha256':{},'source_sha256':{},'input_sha256':{'mesh.json':file_digest(tmp_path/'mesh.json')}}
    write_json(tmp_path/'protocol.json',p)
    return m,p


def test_failed_attempt_is_preserved_never_retried_or_qualified(tmp_path,monkeypatch):
    m,p=fixture(tmp_path,monkeypatch);calls=[]
    def fail(folder,solver,resources):
        calls.append((solver,resources.timeout_seconds));(folder/'aster').mkdir()
        return {'completed_without_solver_error':False,'execution_status':'failed','reason':'FACTOR_57 fixture'}
    monkeypatch.setattr(m,'execute',fail)
    r=m.run(tmp_path)
    assert r['execution']['reason']=='FACTOR_57 fixture' and r['extraction_status']=='not_evaluated'
    assert r['convergence_status']==r['qualification_status']=='not_evaluated'
    with pytest.raises(InputError,match='conservé'):m.run(tmp_path)
    (tmp_path/'diagnostic.json').unlink()
    with pytest.raises(InputError,match='déjà tenté'):m.run(tmp_path)
    assert calls==[('aster',360)]


@pytest.mark.parametrize('kind',['budget','input','reference'])
def test_change_refused_before_any_solver_call(tmp_path,monkeypatch,kind):
    m,p=fixture(tmp_path,monkeypatch)
    monkeypatch.setattr(m,'execute',lambda *a:pytest.fail('must not execute'))
    if kind=='budget':p['resources']={**m.LIMITS,'timeout_seconds':361}
    elif kind=='input':write_json(tmp_path/'mesh.json',{'changed':True})
    else:
        p['reference_sha256']={str(tmp_path/'case.json'):'not-the-hash'}
    write_json(tmp_path/'protocol.json',p)
    with pytest.raises(InputError):m.run(tmp_path)
