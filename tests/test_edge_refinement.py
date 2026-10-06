import importlib.util
import json
from pathlib import Path
import pytest
from oxypanel.graded_plate import edge_refined_topology,graded_topology
from oxypanel.solid_plate_reference import mesh_and_load,calculix_deck
from oxypanel.plate_fields import point_geometry
from oxypanel.plate_refinement import POINTS
from oxypanel.model import InputError


def test_baseline_edge_mesh_preserves_previous_deck():
    assert calculix_deck(edge_refined_topology(0))==calculix_deck(graded_topology('xy'))


@pytest.mark.parametrize('level,number,outer',[(1,1176,.25),(2,1536,.125)])
def test_refinement_is_nested_and_retains_inner_mesh_and_physical_load(level,number,outer):
    coarse=edge_refined_topology(level-1);fine=edge_refined_topology(level)
    a,b=coarse['grading']['vertex_axes_mm'],fine['grading']['vertex_axes_mm']
    assert len(fine['elements'])==number
    assert set(a[0])<set(b[0]) and a[2]==b[2]
    assert [x for x in a[0] if abs(x)<=9.5]==[x for x in b[0] if abs(x)<=9.5]
    assert b[0][1]-b[0][0]==outer
    f=fine['force_z_N'];nodes=fine['nodes']
    assert sum(f.values())==pytest.approx(-1600)
    for d in (0,1):assert sum(value*nodes[n][d]**2 for n,value in f.items())==pytest.approx(-1600*100/3)
    assert sum(point_geometry(fine,e,p)[1] for e in range(1,number+1) for p in range(1,28))==pytest.approx(400)
    assert set(POINTS)<=set(tuple(round(x,9) for x in nodes[n]) for n in fine['probes'])


def test_resource_extension_is_explicit_and_bounded():
    with pytest.raises(InputError):mesh_and_load((16,16,6),4.)
    assert len(mesh_and_load((16,16,6),4.,element_limit=1536)['elements'])==1536
    # The combined diagnostic permits an explicit 5,408-element budget; the
    # default remains bounded separately above, and a larger budget is refused.
    assert len(mesh_and_load((4,4,2),4.,element_limit=5408)['elements'])==32
    for bad in (True,0,5409,1000000):
        with pytest.raises(InputError):mesh_and_load((4,4,2),4.,element_limit=bad)
    for bad in (-1,3,True):
        with pytest.raises(InputError):edge_refined_topology(bad)


def runner():
    p=Path(__file__).resolve().parents[1]/'scripts/run_edge_refinement.py'
    s=importlib.util.spec_from_file_location('edge_runner',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m


def test_missing_refinement_cannot_receive_convergence_status(tmp_path,monkeypatch):
    m=runner();(tmp_path/'protocol.json').write_text('{}')
    monkeypatch.setattr(m,'run_diagnostics',lambda *a,**kw:{'execution_complete':False,'results':[]})
    report=m.run(tmp_path,{'baseline_assessment':{}})
    assert report['curve'] is None and report['convergence_status']=='not_evaluated'


def test_local_criterion_never_becomes_global_or_physical_qualification(tmp_path,monkeypatch):
    m=runner();(tmp_path/'protocol.json').write_text('{}');rows=[];baseline=None
    for level in (0,1,2):
        t=edge_refined_topology(level)
        u=[-(1-(t['nodes'][n][0]/10)**2)*(1-(t['nodes'][n][1]/10)**2) for n in t['probes']]
        a={'loaded_probe_z_mm':u,'residual_probe_z_mm':[v*.1 for v in u],
           'center_loaded_z_mm':-1.,'center_residual_z_mm':-.1,'balance_pass':True}
        if level==0:baseline=a;continue
        sub=tmp_path/f'edge-{level}';sub.mkdir();(sub/'topology.json').write_text(json.dumps(t))
        (sub/'fields.json').write_text(json.dumps([{'points':[{'element':1,'point':1,'peeq':.01}]}]*2))
        rows.append({'id':f'edge-{level}','assessment':a,'fields':{}})
    monkeypatch.setattr(m,'run_diagnostics',lambda *a,**kw:{'execution_complete':True,'results':rows})
    study=m.run(tmp_path,{'baseline_assessment':baseline})
    assert study['convergence_status']=='edge_displacement_criterion_met'
    assert study['qualification_status']=='not_evaluated' and 'no global convergence' in study['scope']
