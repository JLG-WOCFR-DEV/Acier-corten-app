import importlib.util
import json
from pathlib import Path
import pytest
from oxypanel.plate_time_history import history_deck,analyze
from oxypanel.plate_fields import read_fields,point_geometry
from oxypanel.solid_plate_reference import mesh_and_load,calculix_deck
from oxypanel.model import InputError


def history_fixture():
    t=mesh_and_load((4,4,2),4.);lines=[]
    for time in (.5,1.,1.5,2.):
        lines += [f'displacements (vx,vy,vz) for set PROBES and time {time}']+[f'{n} 0 0 0' for n in t['probes']]
        lines += [f'forces (fx,fy,fz) for set ROOT and time {time}']+[f'{n} 0 0 0' for n in t['root']]
        for title,kind in [('stresses (elem, integ.pnt.,sxx,syy,szz,sxy,sxz,syz)','S'),
                           ('equivalent plastic strain (elem, integ.pnt.,pe)','PEEQ'),
                           ('global coordinates (elem, integ.pnt.,x,y,z)','COORD')]:
            lines += [f'{title} for set WATCH and time {time}']
            for p in range(1,28):
                values={'S':[250.,0,0,0,0,0],'PEEQ':[.001*time], 'COORD':point_geometry(t,1,p)[0]}[kind]
                lines.append(f'1 {p} '+' '.join(f'{v:.6e}' for v in values))
    return '\n'.join(lines),t


def test_history_reader_keeps_actual_times_and_selected_complete_elements():
    text,t=history_fixture()
    phases,fields=read_fields(text,t,history=True,elements=[1],group='WATCH')
    assert [f['time'] for f in fields]==[.5,1.,1.5,2.]
    assert all(len(f['points'])==27 for f in fields)
    assert len(phases)==4
    with pytest.raises(InputError):read_fields(text,t,elements=[1],group='WATCH')
    with pytest.raises(InputError):read_fields(text,t,history=True,elements=[1,2],group='WATCH')
    with pytest.raises(InputError):read_fields(text,t,history=True,elements=[1,1],group='WATCH')
    with pytest.raises(InputError):read_fields(text.replace('WATCH and time 1.5','WATCH and time 1.6'),t,history=True,elements=[1],group='WATCH')


def test_deck_changes_only_step_size_and_instrumentation():
    t=mesh_and_load((4,4,2),4.);text=history_deck(t,[1,2])
    assert text.count('0.025, 1, 0.00001, 0.025')==2
    text=text.replace('0.025, 1, 0.00001, 0.025','0.05, 1, 0.00001, 0.05')
    text=text.replace('*ELSET, ELSET=WATCH\n1, 2\n','')
    text=text.replace('*EL PRINT, ELSET=WATCH, GLOBAL=YES, FREQUENCY=1\nS, PEEQ, COORD\n','')
    assert text==calculix_deck(t)
    for bad in ([],[2,1],[1,1],[9999]):
        with pytest.raises(InputError):history_deck(t,bad)


def analysis_fixture():
    t=mesh_and_load((4,4,2),4.)
    a={'balance_pass':True,'loaded_probe_z_mm':[-.1]*len(t['probes']),'residual_probe_z_mm':[-.01]*len(t['probes'])}
    phases=[];fields=[]
    for i in range(1,81):
        time=i/40;phases.append({'time':time})
        peeq=.001 if time<=1.5 else .001+(.0001 if time>1.5 else 0.)
        fields.append({'time':time,'points':[{'element':1,'point':1,'xyz_mm':[0,0,0],
            'stress_MPa':[250,0,0,0,0,0],'von_mises_MPa':250,'peeq':peeq}]})
    baseline=[f for f in fields if f['time'] in (1.,2.)]
    return t,a,phases,fields,baseline


def test_detected_plasticity_is_an_interval_and_never_global_qualification():
    t,a,phases,fields,base=analysis_fixture()
    result=analyze(t,a,phases,fields,a,base)
    assert result['first_detected_unload_plastic_interval']==[1.5,1.525]
    assert result['unload_points_with_detected_increase']==1
    assert result['temporal_status']=='sampled_temporal_criterion_met'
    assert result['qualification_status']=='not_evaluated'


@pytest.mark.parametrize('fault',['gap','decreasing_peeq','different_coords','large_displacement'])
def test_missing_history_and_failed_temporal_criteria_are_not_accepted(fault):
    t,a,phases,fields,base=analysis_fixture()
    if fault=='large_displacement':
        other=dict(a,residual_probe_z_mm=[-.02]*len(t['probes']))
        assert analyze(t,other,phases,fields,a,base)['temporal_status']=='insufficient';return
    if fault=='gap':phases.pop(0);fields.pop(0)
    if fault=='decreasing_peeq':fields[4]['points'][0]['peeq']=0.
    if fault=='different_coords':base=json.loads(json.dumps(base));base[0]['points'][0]['xyz_mm']=[1,0,0]
    with pytest.raises(InputError):analyze(t,a,phases,fields,a,base)


def test_reread_failure_never_launches_a_solver(tmp_path,monkeypatch):
    p=Path(__file__).resolve().parents[1]/'scripts/run_plate_time_step.py'
    spec=importlib.util.spec_from_file_location('time_runner',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    (tmp_path/'protocol.json').write_text('{}');(tmp_path/'calculix').mkdir()
    (tmp_path/'calculix/run.json').write_text(json.dumps({'completed_without_solver_error':False}))
    monkeypatch.setattr(m,'execute',lambda *a,**kw:pytest.fail('No solver during reread'))
    r=m.run(tmp_path,{'baseline_raw_sha256':{},'input_sha256':{}},read_existing=True)
    assert r['temporal_status']=='not_evaluated'
