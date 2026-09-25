import json
import importlib.util
from pathlib import Path
import pytest

from oxypanel.bending_fields import field_deck, read_fields, field_summary
from oxypanel.bending_reference import Strip
from oxypanel.model import InputError


def dat_fixture():
    topology={'nodes':{1:(0,0,0),2:(1,0,0)},'root':[1],'probes':[1,2],'field_elements':[1]}
    lines=[]
    for t in (1,2):
        lines += [f'displacements (vx,vy,vz) for set PROBES and time {t}','1 0 0 0','2 0 0 0',
                  f'forces (fx,fy,fz) for set ROOT and time {t}','1 0 0 0',
                  f'stresses (elem, integ.pnt.,sxx,syy,szz,sxy,sxz,syz) for set CENTRAL and time {t}']
        lines += [f'1 {p} 100 0 0 0 0 0' for p in range(1,9)]
        # Exact 2.20 header observed in the real output: `pe`, no separating space.
        lines += [f'equivalent plastic strain (elem, integ.pnt.,pe)for set CENTRAL and time {t}']
        lines += [f'1 {p} 0.001' for p in range(1,9)]
    return '\n'.join(lines)+'\n',topology


def test_fields_are_complete_signed_components_and_dimensionless_plastic_strain():
    text,topology=dat_fixture()
    phases,fields=read_fields(text,topology)
    assert len(phases)==2 and len(fields)==2
    result=field_summary(fields)['phases'][0]
    assert result['points']==8 and result['max_von_mises_MPa']==100
    assert result['max_peeq']==.001 and result['points_with_peeq_above_1e_10']==8
    hydro=text.replace('100 0 0 0 0 0','100 100 100 0 0 0')
    _,fields=read_fields(hydro,topology)
    assert field_summary(fields)['phases'][0]['max_von_mises_MPa']==0


@pytest.mark.parametrize('fault',['missing','duplicate','nan','truncated','component_order','negative_peeq','wrong_time'])
def test_broken_integration_point_output_is_refused(fault):
    text,topology=dat_fixture()
    row='1 8 100 0 0 0 0 0\n'
    if fault=='missing':text=text.replace(row,'',1)
    if fault=='duplicate':text=text.replace(row,row+row,1)
    if fault=='nan':text=text.replace('100 0 0','nan 0 0',1)
    if fault=='truncated':text=text.replace(row,'1 8 100\n',1)
    if fault=='component_order':text=text.replace('sxx,syy','syy,sxx',1)
    if fault=='negative_peeq':text=text.replace('0.001','-0.001',1)
    if fault=='wrong_time':text=text.replace('CENTRAL and time 2','CENTRAL and time 1.5')
    with pytest.raises(InputError):read_fields(text,topology)


def test_instrumentation_selects_two_central_columns_and_preserves_steps():
    text,topology=field_deck(Strip(),100)
    assert len(topology['field_elements'])==64
    assert text.count('*STEP, INC=200')==2
    assert text.count('*EL PRINT, ELSET=CENTRAL, GLOBAL=YES, FREQUENCY=1')==2
    for element in topology['field_elements']:
        assert (element-1)%16 in (7,8)


def test_real_220_header_and_data_are_read_without_reinterpreting_pe_as_a_stress():
    fixture=json.loads((Path(__file__).parent/'fixtures/bending-field-excerpt.json').read_text())
    topology=fixture['topology']
    topology['nodes']={int(n):xyz for n,xyz in topology['nodes'].items()}
    phases,fields=read_fields(fixture['dat'],topology)
    assert [p['time'] for p in phases]==[1.,2.]
    summary=field_summary(fields)
    peak,unloaded=summary['phases']
    assert peak['points']==8
    assert peak['max_von_mises_MPa']==pytest.approx(250,abs=.001)
    assert 0 < peak['max_peeq'] < .001
    assert unloaded['max_peeq']==peak['max_peeq']
    assert unloaded['max_von_mises_MPa'] < peak['max_von_mises_MPa']


def test_rereading_existing_failures_never_launches_a_solver(tmp_path,monkeypatch):
    path=Path(__file__).resolve().parents[1]/'scripts/run_bending_fields.py'
    spec=importlib.util.spec_from_file_location('bending_field_run',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    folder=tmp_path/'prepared';protocol=module.prepare(folder)
    for job in protocol['jobs']:
        dest=folder/job['id']/'calculix';dest.mkdir()
        (dest/'run.json').write_text(json.dumps({'execution_status':'failed','completed_without_solver_error':False}))
    monkeypatch.setattr(module,'execute',lambda *a,**kw: pytest.fail('Rereading must never solve'))
    summary=module.run(folder,protocol,read_existing=True)
    assert not summary['execution_complete'] and summary['read_existing']
    assert all('assessment' not in row for row in summary['results'])
