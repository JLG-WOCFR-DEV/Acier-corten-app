import importlib.util
from pathlib import Path
import pytest
from oxypanel.plate_thickness_diagnostic import topology as reference_topology
from oxypanel.plate_fields import point_geometry
from oxypanel.plate_refinement import POINTS
from oxypanel.mechanical_case import file_digest,write_json
from oxypanel.model import InputError


def runner():
    path=Path(__file__).resolve().parents[1]/'scripts/run_combined_diagnostic.py'
    spec=importlib.util.spec_from_file_location('combined_runner',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_combined_refinement_is_nested_and_preserves_physics():
    m=runner();old=reference_topology();new=m.topology()
    x0,y0,z0=old['grading']['vertex_axes_mm'];x,y,z=new['grading']['vertex_axes_mm']
    assert new['mesh']==[26,26,8] and len(new['elements'])==5408
    assert z==z0 and x==y
    assert set(x0)<=set(x)
    assert x[1]-x[0] == .03125
    assert len(set(x)-set(x0)) == 8
    assert all(b-a==1.25 for a,b in zip(x,x[1:]) if -7.5<=a<b<=7.5)
    positions={tuple(round(v,9) for v in p) for p in new['nodes'].values()}
    assert {tuple(round(v,9) for v in p) for p in old['nodes'].values()}<=positions
    assert set(POINTS)<=positions
    assert set(new['root'])=={n for n,p in new['nodes'].items() if abs(p[0])==10 or abs(p[1])==10}
    assert sum(new['force_z_N'].values())==pytest.approx(-1600)
    for axis in (0,1):
        assert sum(f*new['nodes'][n][axis] for n,f in new['force_z_N'].items())==pytest.approx(0,abs=1e-10)
        assert sum(f*new['nodes'][n][axis]**2 for n,f in new['force_z_N'].items())==pytest.approx(-1600*100/3)
    assert sum(point_geometry(new,e,p)[1] for e in range(1,5409) for p in range(1,28))==pytest.approx(400)
    text=m.deck(new)
    assert text.count('0.025, 1, 0.00001, 0.025')==2
    assert text.count('*NODE PRINT, NSET=ALLNODES')==2


def prepared(tmp_path,monkeypatch):
    m=runner();protocol=tmp_path/'document.md';protocol.write_text('fixed protocol')
    monkeypatch.setattr(m,'PROTOCOL',protocol)
    monkeypatch.setattr(m,'read_reference',lambda name:(({},{}),{'image_id':'verified-image'}))
    candidate=tmp_path/'interior';candidate.mkdir()
    (candidate/'panel.inp').write_text('verified input')
    p={'id':m.ID,'max_runs':1,'resources':m.LIMITS,'protocol_sha256':file_digest(protocol),
       'reference':{'image_id':'verified-image'},'source_sha256':{},
       'input_sha256':{'panel.inp':file_digest(candidate/'panel.inp')},'scope':'test'}
    write_json(tmp_path/'protocol.json',p)
    return m,p,candidate


def test_timeout_is_preserved_without_retry_or_favorable_status(tmp_path,monkeypatch):
    m,p,candidate=prepared(tmp_path,monkeypatch);calls=[]
    def execute(folder,solver,resources):
        calls.append(resources.timeout_seconds);(folder/'calculix').mkdir()
        return {'completed_without_solver_error':False,'execution_status':'timed_out'}
    monkeypatch.setattr(m,'execute',execute)
    r=m.run(tmp_path,p)
    assert r['execution']['execution_status']=='timed_out'
    assert r['extraction_status']=='not_evaluated'
    assert r['global_spatial_convergence_status']=='not_evaluated'
    assert r['qualification_status']=='not_evaluated'
    with pytest.raises(InputError,match='conservée'):m.run(tmp_path,p)
    (tmp_path/'study.json').unlink()
    with pytest.raises(InputError,match='déjà tenté'):m.run(tmp_path,p)
    assert calls==[1800]


@pytest.mark.parametrize('mutation',['input','budget','reference','protocol'])
def test_changed_inputs_are_refused_before_execution(tmp_path,monkeypatch,mutation):
    m,p,candidate=prepared(tmp_path,monkeypatch)
    monkeypatch.setattr(m,'execute',lambda *a:pytest.fail('must not start a solver'))
    if mutation=='input':(candidate/'panel.inp').write_text('changed')
    if mutation=='budget':p['resources']={**m.LIMITS,'timeout_seconds':901}
    if mutation=='reference':p['reference']['image_id']='different'
    if mutation=='protocol':m.PROTOCOL.write_text('changed')
    with pytest.raises(InputError):m.run(tmp_path,p)


def test_default_budget_and_new_explicit_ceiling():
    from oxypanel.solid_plate_reference import mesh_and_load
    with pytest.raises(InputError):
        mesh_and_load((26,26,8),4)
    for limit in (5409, True, 5408.0, 0):
        with pytest.raises(InputError):
            mesh_and_load((2,2,2),4,element_limit=limit)
