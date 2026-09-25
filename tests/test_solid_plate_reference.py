import ast
import json
import math
import importlib.util
from pathlib import Path
import pytest

from oxypanel.solid_plate_reference import mesh_and_load, calculix_deck, aster_decks, aster_rows, cross, SIDE
from oxypanel.model import InputError
from oxypanel.solid_plate_reference import read_solver


@pytest.mark.parametrize('mesh',[(4,4,2),(8,8,4)])
@pytest.mark.parametrize('pressure',[.2,4.,-4.])
def test_pressure_force_moments_and_full_perimeter(mesh,pressure):
    t=mesh_and_load(mesh,pressure)
    assert sum(t['force_z_N'].values())==pytest.approx(-pressure*SIDE**2)
    moments=[cross(t['nodes'][n],(0,0,f)) for n,f in t['force_z_N'].items()]
    assert [sum(m[i] for m in moments) for i in range(3)]==pytest.approx([0,0,0],abs=1e-9)
    assert t['nodes'][t['center']]==(0,0,0)
    assert set(t['root'])=={n for n,(x,y,z) in t['nodes'].items() if abs(x)==10 or abs(y)==10}
    assert all(t['nodes'][n][2]==.5 for n in t['force_z_N'])
    # Shared top-face nodes include loads on clamps; those must not disappear.
    assert set(t['root']) & set(t['force_z_N'])


def test_q8_consistent_weights_by_independent_gauss_integration():
    points=[(-math.sqrt(3/5),5/9),(0,8/9),(math.sqrt(3/5),5/9)]
    corner=sum(w*v*(1-x)*(1-y)*(-x-y-1)/4 for x,w in points for y,v in points)
    midside=sum(w*v*(1-x*x)*(1-y)/2 for x,w in points for y,v in points)
    assert corner/4==pytest.approx(-1/12)
    assert midside/4==pytest.approx(1/3)


def test_adapters_share_material_steps_and_loads():
    t=mesh_and_load((4,4,2),4)
    ccx=calculix_deck(t);mail,comm,export=aster_decks(t)
    assert 'TYPE=C3D20,' in ccx and 'C3D20R' not in ccx
    assert 'HEXA20' in mail and "MODELISATION='3D'" in comm
    assert max(map(len,mail.splitlines()))<=80
    assert 'NLGEOM' not in ccx and "DEFORMATION='PETIT'" in comm
    assert ccx.count('*STEP, INC=200')==2 and 'JUSQU_A=2.,NOMBRE=40' in comm
    assert 'SY=250.0,D_SIGM_EPSI=0.' in comm and '*PLASTIC\n250.0, 0' in ccx
    assert "('fort.80',disp)" in comm and "('fort.81',reac)" in comm
    assert 'F libr aster-displacements.txt R 80' in export
    assert 'F libr aster-reactions.txt R 81' in export
    ast.parse(comm)


def test_aster_midsides_are_on_the_correct_physical_edges():
    t=mesh_and_load((8,8,4),4)
    mail,_,_=aster_decks(t)
    assert max(map(len,mail.splitlines()))<=80
    records=mail.split('HEXA20\n',1)[1].split('\nFINSF',1)[0].splitlines()
    # Aster reference topology from R3.01.01, independent of the adapter map.
    edges=[(0,1),(1,2),(2,3),(3,0),(0,4),(1,5),(2,6),(3,7),(4,5),(5,6),(6,7),(7,4)]
    for i in range(0,len(records),2):
        words=(records[i]+' '+records[i+1]).split()
        assert len(words)==21
        xyz=[t['nodes'][int(w[1:])] for w in words[1:]]
        for p,(a,b) in enumerate(edges,8):
            assert xyz[p]==pytest.approx([(x+y)/2 for x,y in zip(xyz[a],xyz[b])])


@pytest.mark.parametrize('pressure',[True,0,float('nan'),float('inf'),6])
def test_invalid_case_refused(pressure):
    with pytest.raises(InputError):mesh_and_load((4,4,2),pressure)


def test_aster_reader_demands_both_complete_end_steps(tmp_path):
    p=tmp_path/'table.json'
    data={'INST':[0.,1.,2.],'NOEUD':['N1                      ']*3,'DX':[0.]*3,'DY':[0.]*3,'DZ':[0.,-.1,-.01]}
    p.write_text(json.dumps(data));assert list(aster_rows(p,[1]))==[1.,2.]
    for bad in [dict(data,NOEUD=['N1','N1','N2']),dict(data,DZ=[0.,float('nan'),0.]),
                dict(data,INST=[0.,1.,1.]),dict(data,DZ=[0.,1.])]:
        p.write_text(json.dumps(bad))
        with pytest.raises(InputError):aster_rows(p,[1])


def test_actual_aster_numeric_labels_are_checked_against_physical_coordinates(tmp_path):
    p=tmp_path/'table.json'
    data={'INST':[1.,2.],'NOEUD':['23','23'],'DX':[0.,0.],'DY':[0.,0.],'DZ':[-.1,-.01],
          'COOR_X':[0.,0.],'COOR_Y':[-10.,-10.],'COOR_Z':[0.,0.]}
    p.write_text(json.dumps(data))
    assert aster_rows(p,[23],{23:(0,-10,0)})[2.][23][2]==-.01
    with pytest.raises(InputError,match='Coordonnées'):aster_rows(p,[23],{23:(0,10,0)})


def test_calculix_applied_support_load_is_removed_from_force_and_moment(tmp_path):
    dest=tmp_path/'calculix';dest.mkdir()
    t={'nodes':{1:(2,3,0)},'root':[1],'probes':[1],'force_z_N':{1:-4.}}
    lines=[]
    for time,fz in [(1,6),(2,0)]:
        lines += [f'displacements (vx,vy,vz) for set PROBES and time {time}','1 0 0 0',
                  f'forces (fx,fy,fz) for set ROOT and time {time}',f'1 0 0 {fz}']
    (dest/'panel.dat').write_text('\n'.join(lines))
    peak,end=read_solver(tmp_path,'calculix',t)
    assert peak['root_force_N']==[0,0,10]
    assert peak['root_moment_Nmm']==[30,-20,0]
    assert end['root_force_N']==end['root_moment_Nmm']==[0,0,0]


def runner():
    path=Path(__file__).resolve().parents[1]/'scripts/run_solid_plate_reference.py'
    spec=importlib.util.spec_from_file_location('plate_runner',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_resume_archives_each_previous_summary_without_overwriting(tmp_path):
    module=runner()
    for text in ['initial','second','third']:
        (tmp_path/'summary.json').write_text(text);module.archive_summary(tmp_path)
    assert (tmp_path/'summary-before-resume.json').read_text()=='initial'
    assert (tmp_path/'summary-before-resume-002.json').read_text()=='second'
    assert (tmp_path/'summary-before-resume-003.json').read_text()=='third'


@pytest.mark.parametrize('fault',[None,'inputs','metadata'])
def test_resume_never_relaunches_failed_execution_and_rejects_changed_inputs(tmp_path,monkeypatch,fault):
    module=runner();folder=tmp_path/'run';protocol=module.prepare(folder)
    job=protocol['jobs'][0];sub=folder/job['case'];dest=sub/job['solver'];dest.mkdir()
    meta={'solver':'calculix','input_sha256':{'panel.inp':job['input_sha256']['panel.inp']},
          'completed_without_solver_error':False,'execution_status':'failed'}
    if fault=='inputs':(sub/'panel.inp').write_text('modified')
    if fault=='metadata':meta['input_sha256']['panel.inp']='incorrect'
    (dest/'run.json').write_text(json.dumps(meta))
    monkeypatch.setattr(module,'execute',lambda *a,**kw:pytest.fail('Must not launch a solver'))
    if fault:
        with pytest.raises(ValueError):module.run(folder,protocol,resume=True)
    else:
        summary=module.run(folder,protocol,resume=True)
        assert summary['status']=='insufficient' and len(summary['not_started'])==7
        assert summary['results'][0]['reused_existing_execution']
        assert 'assessment' not in summary['results'][0]
