import importlib.util
import json
from pathlib import Path
import pytest
from oxypanel.plate_thickness_diagnostic import topology,compare,accepted_steps
from oxypanel.plate_spatial_followup import topology as baseline
from oxypanel.plate_refinement import POINTS
from oxypanel.plate_fields import point_geometry
from oxypanel.solid_plate_reference import mesh_and_load
from oxypanel.mechanical_case import file_digest
from oxypanel.model import InputError


def test_only_thickness_mesh_changes_with_same_load_and_volume():
    old,new=baseline(3),topology()
    assert len(new['elements'])==2592
    assert old['grading']['vertex_axes_mm'][:2]==new['grading']['vertex_axes_mm'][:2]
    assert len(new['grading']['vertex_axes_mm'][2])==9
    assert sum(new['force_z_N'].values())==pytest.approx(-1600)
    for axis in (0,1):
        assert sum(f*new['nodes'][n][axis]**2 for n,f in new['force_z_N'].items())==pytest.approx(-1600*100/3)
    assert sum(point_geometry(new,e,p)[1] for e in range(1,2593) for p in range(1,28))==pytest.approx(400)
    assert set(POINTS)<={tuple(round(x,9) for x in new['nodes'][n]) for n in new['probes']}
    with pytest.raises(InputError):mesh_and_load((18,18,8),4.)
    with pytest.raises(InputError):mesh_and_load((18,18,10),4.,element_limit=2592)


def assessment(t,scale=1):
    values=[(1-(t['nodes'][n][0]/10)**2)*(1-(t['nodes'][n][1]/10)**2) for n in t['probes']]
    return {'balance_pass':True,'loaded_probe_z_mm':[-.05*v for v in values],
            'residual_probe_z_mm':[-.0035*v*scale for v in values]}


def test_small_change_is_a_sensitivity_result_never_convergence():
    old,new=baseline(3),topology()
    result=compare((old,assessment(old)),(new,assessment(new)))
    assert result['displacement_sensitivity']=='within_1_percent'
    assert result['convergence_status']=='not_evaluated'
    assert result['qualification_status']=='not_evaluated'
    assert compare((old,assessment(old)),(new,assessment(new,1.02)))['displacement_sensitivity']=='above_1_percent'
    with pytest.raises(InputError):compare((old,{**assessment(old),'balance_pass':False}),(new,assessment(new)))
    new['grading']['vertex_axes_mm'][0][1]+=.001
    with pytest.raises(InputError):compare((old,assessment(old)),(new,assessment(new)))


def history():
    return '\n'.join(f'{i//40+1} {i%40+1} 1 2 {(i+1)*.025:.6f} 0 .025' for i in range(80))


def test_missing_duplicate_or_excessive_steps_refused():
    text=history()
    assert accepted_steps(text)=={'count':80,'max_actual_step':.025}
    for bad in ('', '\n'.join(text.splitlines()[:-1]), text+'\n'+text.splitlines()[-1], text.replace('0 .025','0 .05'),text.replace('2.000000','nan')):
        with pytest.raises(InputError):accepted_steps(bad)


def runner():
    path=Path(__file__).resolve().parents[1]/'scripts/run_thickness_diagnostic.py'
    spec=importlib.util.spec_from_file_location('thickness_runner',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_failed_run_is_saved_and_never_restarted(tmp_path,monkeypatch):
    m=runner();proof=tmp_path/'proof.json';proof.write_text('{}')
    monkeypatch.setattr(m,'PROOF',proof)
    p={'id':m.ID,'max_runs':1,'resources':m.LIMITS,'reference_proof_sha256':file_digest(proof),
       'reference_sha256':{},'input_sha256':{},'source_sha256':{},'scope':'diagnostic only'}
    (tmp_path/'protocol.json').write_text(json.dumps(p));(tmp_path/'z8').mkdir()
    calls=[]
    def stopped(folder,solver,resources):
        calls.append(resources.timeout_seconds);(folder/'calculix').mkdir()
        return {'completed_without_solver_error':False,'execution_status':'timed_out'}
    monkeypatch.setattr(m,'execute',stopped)
    result=m.run(tmp_path,p)
    assert result['extraction_status']=='not_evaluated'
    assert result['global_spatial_convergence_status']=='not_evaluated'
    assert calls==[900]
    with pytest.raises(InputError,match='conservée'):m.run(tmp_path,p)
    (tmp_path/'study.json').unlink()  # Simulate interruption before study publication.
    with pytest.raises(InputError,match='déjà tenté'):m.run(tmp_path,p)
    assert calls==[900]


def test_changed_resource_limit_refused_before_any_io(tmp_path):
    m=runner()
    with pytest.raises(InputError,match='budget'):
        m.run(tmp_path,{'id':m.ID,'max_runs':1,'resources':{**m.LIMITS,'timeout_seconds':901}})
