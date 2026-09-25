import json
import importlib.util
from pathlib import Path
import pytest
from oxypanel.graded_plate import graded_topology,validate_axis,XY,Z,compare_reference
from oxypanel.solid_plate_reference import mesh_and_load,calculix_deck,cross
from oxypanel.plate_fields import point_geometry
from oxypanel.bending_reference import OFFSETS
from oxypanel.plate_refinement import POINTS,sample
from oxypanel.model import InputError


def test_uniform_profile_preserves_historical_input_bytes():
    assert calculix_deck(graded_topology('uniform'))==calculix_deck(mesh_and_load((12,12,6),4.))


@pytest.mark.parametrize('profile',['xy','z','xyz'])
def test_grading_preserves_geometry_quadrature_and_uniform_pressure_work(profile):
    t=graded_topology(profile)
    assert len(t['elements'])==864 and t['nodes'][t['center']]==(0.,0.,0.)
    forces=t['force_z_N']
    assert sum(forces.values())==pytest.approx(-1600)
    moments=[cross(t['nodes'][n],(0,0,f)) for n,f in forces.items()]
    assert [sum(m[i] for m in moments) for i in range(3)]==pytest.approx([0,0,0],abs=1e-9)
    for d in (0,1):
        assert sum(f*t['nodes'][n][d]**2 for n,f in forces.items())==pytest.approx(-4*400*100/3)
    assert sum(point_geometry(t,e,p)[1] for e in range(1,865) for p in range(1,28))==pytest.approx(400)
    assert set(t['root'])=={n for n,(x,y,z) in t['nodes'].items() if abs(x)==10 or abs(y)==10}
    assert all(any(all(abs(a-b)<1e-12 for a,b in zip(p,t['nodes'][n]))
                   for n in t['probes']) for p in POINTS)
    for conn in t['elements']:
        low=t['nodes'][conn[0]];high=t['nodes'][conn[6]]
        for n,offset in zip(conn,OFFSETS):
            assert t['nodes'][n]==pytest.approx([a+(b-a)*f/2 for a,b,f in zip(low,high,offset)])


def test_factors_change_only_the_prescribed_physical_axes():
    base=graded_topology('uniform');xy=graded_topology('xy');z=graded_topology('z');both=graded_topology('xyz')
    for n,(x0,y0,z0) in base['nodes'].items():
        assert xy['nodes'][n][2]==pytest.approx(z0)
        assert z['nodes'][n][:2]==pytest.approx((x0,y0))
        assert both['nodes'][n]==pytest.approx((*xy['nodes'][n][:2],z['nodes'][n][2]))
    assert both['grading']['maximum_cell_aspect_ratio']==pytest.approx(62.5)
    # A redistribution is not a convergence certificate, even for identical fields.
    a={'loaded_probe_z_mm':[0.]*len(base['probes']),'residual_probe_z_mm':[0.]*len(base['probes'])}
    assert compare_reference((base,a),both,a)['convergence_status']=='not_evaluated'


@pytest.mark.parametrize('axis',[[-1,0,1],[-10,-10,10],[-10,1,10],[-10,float('nan'),10]])
def test_invalid_axis_refused(axis):
    with pytest.raises(InputError):validate_axis(axis,2,10)


def test_missing_existing_result_is_left_not_started_without_solver(tmp_path,monkeypatch):
    path=Path(__file__).resolve().parents[1]/'scripts/run_local_plate_mesh.py'
    spec=importlib.util.spec_from_file_location('local_mesh_run',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    (tmp_path/'protocol.json').write_text('{}')
    p={'baseline_raw_sha256':{},'baseline_assessment':{},'jobs':[{'id':'xy','input_sha256':{}}]}
    monkeypatch.setattr(module,'execute',lambda *a,**kw:pytest.fail('No solver during reread'))
    result=module.run(tmp_path,p,read_existing=True)
    assert not result['execution_complete'] and result['not_started']==['xy'] and result['results']==[]
