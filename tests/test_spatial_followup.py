import importlib.util
import json
from pathlib import Path
import pytest
from oxypanel.plate_spatial_followup import topology, deck
from oxypanel.graded_plate import edge_refined_topology
from oxypanel.solid_plate_reference import mesh_and_load
from oxypanel.plate_fields import field_deck, point_geometry
from oxypanel.plate_refinement import POINTS
from oxypanel.model import InputError


def test_extension_preserves_inner_cells_load_work_and_volume():
    a, b = topology(2), topology(3)
    assert a == edge_refined_topology(2)
    assert len(b['elements']) == 1944
    old, new = a['grading']['vertex_axes_mm'], b['grading']['vertex_axes_mm']
    assert set(old[0]) < set(new[0]) and old[2] == new[2]
    assert [x for x in old[0] if abs(x)<=9.5] == [x for x in new[0] if abs(x)<=9.5]
    assert new[0][1]-new[0][0] == .0625
    assert sum(b['force_z_N'].values()) == pytest.approx(-1600)
    for axis in (0,1):
        assert sum(f*b['nodes'][n][axis]**2 for n,f in b['force_z_N'].items()) == pytest.approx(-1600*100/3)
    assert sum(point_geometry(b,e,p)[1] for e in range(1,1945) for p in range(1,28)) == pytest.approx(400)
    assert set(POINTS) <= {tuple(round(x,9) for x in b['nodes'][n]) for n in b['probes']}
    with pytest.raises(InputError):
        mesh_and_load((18,18,6),4.)  # No implicit increase of the default budget.


@pytest.mark.parametrize('level', [True,1,4,None])
def test_only_planned_levels_allowed(level):
    with pytest.raises(InputError):
        topology(level)


def test_input_only_changes_step_and_adds_endpoint_vectors():
    t = topology(2)
    text = deck(t)
    assert text.count('0.025, 1, 0.00001, 0.025') == 2
    start = text.index('*NSET, NSET=ALLNODES\n')
    end = text.index('*STEP',start)
    text = text[:start]+text[end:]
    text = text.replace('*NODE PRINT, NSET=ALLNODES, GLOBAL=YES, FREQUENCY=200\nU\n','')
    assert text.replace('0.025, 1, 0.00001, 0.025','0.05, 1, 0.00001, 0.05') == field_deck(t)


def runner():
    path=Path(__file__).resolve().parents[1]/'scripts/run_spatial_followup.py'
    spec=importlib.util.spec_from_file_location('spatial_followup_runner',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def protocol(module):
    return {'id':module.ID, 'reference_sha256':{}, 'source_sha256':{},
            'reference_assessment':{}, 'image_id':'test', 'scope':'local only',
            'jobs':[{'id':f'edge-{level}', 'level':level, 'timeout_seconds':timeout,
                     'input_sha256':{}} for level,timeout in ((2,480),(3,600))]}


def test_failed_run_stops_series_and_reread_never_relaunches(tmp_path, monkeypatch):
    m=runner();p=protocol(m);(tmp_path/'protocol.json').write_text(json.dumps(p))
    monkeypatch.setattr(m,'load_topology',lambda _: {})
    calls=[]
    def execute(sub,solver,resources):
        calls.append(resources.timeout_seconds)
        (sub/'calculix').mkdir(parents=True)
        meta={'completed_without_solver_error':False,'execution_status':'timed_out'}
        (sub/'calculix/run.json').write_text(json.dumps(meta))
        return meta
    monkeypatch.setattr(m,'execute',execute)
    result=m.run(tmp_path,p)
    assert calls == [480]
    assert result['not_started'] == ['edge-3']
    assert result['curve'] is None and result['edge_convergence_status'] == 'not_evaluated'
    with pytest.raises(InputError,match='déjà tentée'):
        m.run(tmp_path,p)
    m.run(tmp_path,p,read_existing=True)
    assert calls == [480]


def test_changed_budget_refused_before_launch(tmp_path,monkeypatch):
    m=runner();p=protocol(m);p['jobs'][0]['timeout_seconds']=481
    monkeypatch.setattr(m,'execute',lambda *args:pytest.fail('Unexpected solver'))
    with pytest.raises(InputError,match='budget'):
        m.run(tmp_path,p)
