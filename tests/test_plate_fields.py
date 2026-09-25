import json
import importlib.util
from pathlib import Path
import pytest
from oxypanel.plate_fields import field_deck, point_geometry, read_fields, summarize, region
from oxypanel.solid_plate_reference import mesh_and_load, calculix_deck
from oxypanel.model import InputError


def fixture():
    t=mesh_and_load((4,4,2),4);lines=[]
    for time in (1,2):
        lines += [f'displacements (vx,vy,vz) for set PROBES and time {time}']
        lines += [f'{n} 0 0 0' for n in t['probes']]
        lines += [f'forces (fx,fy,fz) for set ROOT and time {time}']
        lines += [f'{n} 0 0 0' for n in t['root']]
        for title,kind in [('stresses (elem, integ.pnt.,sxx,syy,szz,sxy,sxz,syz)','S'),
                           ('equivalent plastic strain (elem, integ.pnt.,pe)','PEEQ'),
                           ('global coordinates (elem, integ.pnt.,x,y,z)','COORD')]:
            lines += [f'{title} for set PLATE and time {time}']
            for e in range(1,len(t['elements'])+1):
                for p in range(1,28):
                    data={'S':[250,0,0,0,0,0],'PEEQ':[.001], 'COORD':point_geometry(t,e,p)[0]}[kind]
                    lines += [f'{e} {p} '+ ' '.join(f'{v:.6e}' for v in data)]
    return '\n'.join(lines),t


def test_output_only_instrumentation_preserves_physical_deck():
    t=mesh_and_load((4,4,2),4);text=field_deck(t)
    addition='*EL PRINT, ELSET=PLATE, GLOBAL=YES, FREQUENCY=200\nS, PEEQ, COORD\n'
    assert text.count(addition)==2
    assert text.replace(addition,'')==calculix_deck(t)


def test_gauss_order_coordinates_and_volume_moments_are_independent():
    t=mesh_and_load((4,4,2),4)
    values=[point_geometry(t,e,p) for e in range(1,33) for p in range(1,28)]
    assert sum(w for xyz,w in values)==pytest.approx(400)
    assert sum(xyz[0]**2*w for xyz,w in values)==pytest.approx(400*100/3)
    assert sum(xyz[2]**2*w for xyz,w in values)==pytest.approx(400/12)
    assert point_geometry(t,1,14)[0]==[-7.5,-7.5,-.25]
    a=point_geometry(t,1,1)[0];b=point_geometry(t,1,2)[0];c=point_geometry(t,1,10)[0]
    assert b[0]>a[0] and b[1:]==a[1:]
    assert c[:2]==a[:2] and c[2]>a[2]


def test_global_tensor_and_plastic_volume_are_not_point_count_percentages():
    text,t=fixture();phases,fields=read_fields(text,t);summary=summarize(fields)
    assert len(phases)==2 and len(fields[0]['points'])==864
    whole=summary['phases'][0]['regions']['all']
    assert whole['max_von_mises_MPa']==250 and whole['max_peeq']==.001
    assert whole['estimated_plastic_volume_mm3']==pytest.approx(400)
    assert whole['peeq_volume_integral_mm3']==pytest.approx(.4)
    assert sum(v['quadrature_volume_mm3'] for k,v in summary['phases'][0]['regions'].items() if k!='all')==pytest.approx(400)
    assert summary['qualification_status']=='not_evaluated'


@pytest.mark.parametrize('fault',['missing','duplicate','nan','negative','coordinates','component_order','bad_time'])
def test_invalid_field_blocks_refused(fault):
    text,t=fixture()
    if fault=='missing':text=text.replace('1 27 2.500000e+02 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00\n','',1)
    if fault=='duplicate':text=text.replace('1 2 2.500000e+02','1 1 2.500000e+02',1)
    if fault=='nan':text=text.replace('2.500000e+02','nan',1)
    if fault=='negative':text=text.replace('1.000000e-03','-1.000000e-03',1)
    if fault=='coordinates':text=text.replace('-9.436492e+00','-8.436492e+00',1)
    if fault=='component_order':text=text.replace('sxx,syy','syy,sxx',1)
    if fault=='bad_time':text=text.replace('PLATE and time 1','PLATE and time .5',1)
    with pytest.raises(InputError):read_fields(text,t)


def test_regions_use_fixed_physical_boundaries():
    assert region((9,9,.4))=='corners'
    assert region((9,0,.4))=='edge_bands'
    assert region((0,0,.4))=='center'
    assert region((5,5,.4))=='interior'


def test_reread_failed_run_never_invokes_solver(tmp_path,monkeypatch):
    path=Path(__file__).resolve().parents[1]/'scripts/run_plate_fields.py'
    spec=importlib.util.spec_from_file_location('plate_field_run',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    (tmp_path/'case/calculix').mkdir(parents=True)
    (tmp_path/'case/calculix/run.json').write_text(json.dumps({'completed_without_solver_error':False}))
    (tmp_path/'protocol.json').write_text('{}')
    protocol={'jobs':[{'id':'case','mesh':[4,4,2],'input_sha256':{},'baseline_raw_sha256':{}}]}
    monkeypatch.setattr(module,'execute',lambda *a,**kw:pytest.fail('No solving during reread'))
    result=module.run(tmp_path,protocol,read_existing=True)
    assert not result['execution_complete'] and 'fields' not in result['results'][0]
