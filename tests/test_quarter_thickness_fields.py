import copy
import importlib.util
import itertools
import math
from pathlib import Path
import pytest
from oxypanel.model import InputError


def module():
    path=Path(__file__).resolve().parents[1]/'scripts/analyze_quarter_thickness_fields.py'
    spec=importlib.util.spec_from_file_location('thickness_fields',path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m


def analytic_fields(layers):
    m=module();x=m.XY;z=tuple(i/layers-.5 for i in range(layers+1))
    t={'grading':{'vertex_axes_mm':[x,x,z]},'elements':[None]*(25*layers)}
    phases=[]
    # Independent tensor-product quadrature, synthetic polynomial fields.
    g=(-math.sqrt(.6),0.,math.sqrt(.6));w=(5/9,8/9,5/9)
    for time in (1.,2.):
        points=[]
        for e,(i,j,k) in enumerate(itertools.product(range(5),range(5),range(layers)),1):
            low=(x[i],x[j],z[k]);high=(x[i+1],x[j+1],z[k+1])
            for gp,indices in enumerate(itertools.product(range(3),repeat=3),1):
                xyz=[(a+b)/2+(b-a)/2*g[q] for a,b,q in zip(low,high,indices)]
                weight=math.prod((b-a)/2*w[q] for a,b,q in zip(low,high,indices))
                points.append({'element':e,'point':gp,'xyz_mm':xyz,'weight_mm3':weight,
                    'stress_MPa':[10*xyz[2],0.,0.,0.,0.,0.], 'peeq':xyz[2]**2+(time-1)*.02})
        phases.append({'time':time,'points':points})
    return t,phases


@pytest.fixture(scope='module')
def field8():return analytic_fields(8)


def test_fixed_bins_reproduce_analytic_volumes_stresses_and_plastic_integrals(field8):
    m=module();result=m.profiles(*field8)
    assert len(result)==2
    for phase in result:
        assert phase['total']['quadrature_volume_mm3']==pytest.approx(100)
        assert phase['total']['peeq_integral_mm3']==pytest.approx(100/12+(phase['time']-1)*2)
        for b in phase['bins']:
            lo,hi=b['z_limits_mm'];a,c=b['max_xy_limits_mm']
            volume=(hi-lo)*(c*c-a*a)
            assert b['quadrature_volume_mm3']==pytest.approx(volume)
            assert b['peeq_integral_mm3']==pytest.approx((c*c-a*a)*((hi**3-lo**3)/3+(phase['time']-1)*.02*(hi-lo)))
            assert b['mean_stress_MPa'][0]==pytest.approx(5*(lo+hi))
    assert result[1]['total']['unloading_peeq_integral_increase_mm3']==pytest.approx(2)
    assert result[1]['total']['unloading_active_volume_mm3']==pytest.approx(100)


def test_mesh_density_does_not_change_integrals_of_same_polynomial(field8):
    a=module().profiles(*field8);b=module().profiles(*analytic_fields(16))
    for pa,pb in zip(a,b):
        for ba,bb in zip(pa['bins'],pb['bins']):
            assert ba['points']*2==bb['points']
            for key in ('quadrature_volume_mm3','peeq_integral_mm3','plastic_volume_mm3'):
                assert ba[key]==pytest.approx(bb[key])


@pytest.mark.parametrize('fault',['missing','duplicate','nan','negative_weight','negative_peeq','decreasing_peeq','wrong_volume','moved_point','unaligned','phase'])
def test_incoherent_profiles_refused(field8,fault):
    t,fields=copy.deepcopy(field8)
    if fault=='missing':fields[0]['points'].pop()
    if fault=='duplicate':fields[0]['points'][1]=copy.deepcopy(fields[0]['points'][0])
    if fault=='nan':fields[0]['points'][0]['stress_MPa'][0]=float('nan')
    if fault=='negative_weight':fields[0]['points'][0]['weight_mm3']=-1
    if fault=='negative_peeq':fields[0]['points'][0]['peeq']=-1
    if fault=='decreasing_peeq':fields[1]['points'][0]['peeq']=0
    if fault=='wrong_volume':fields[0]['points'][0]['weight_mm3']*=2
    if fault=='moved_point':fields[1]['points'][0]['xyz_mm'][0]+=.001
    if fault=='unaligned':t['grading']['vertex_axes_mm'][2]=[0,.5]
    if fault=='phase':fields.pop()
    with pytest.raises(InputError):module().profiles(t,fields)


def central_rows():
    return [dict(phase=phase,x_mm=0,y_mm=0,z_mm=i/16-.5,
        a_ux_mm=0,a_uy_mm=0,a_uz_mm=-.003,b_ux_mm=0,b_uy_mm=0,b_uz_mm=-.00306)
        for phase in ('loaded','unloaded') for i in range(17)]


def test_complete_central_profile():
    result=module().center_profiles(central_rows())
    assert len(result)==2 and len(result[0]['points'])==17
    assert all(p['delta_u_mm'][2]==pytest.approx(-.00006) for p in result[1]['points'])


@pytest.mark.parametrize('fault',['missing','duplicate','nonfinite'])
def test_bad_central_profiles_rejected(fault):
    rows=central_rows()
    if fault=='missing':rows.pop()
    if fault=='duplicate':rows[1]=dict(rows[0])
    if fault=='nonfinite':rows[0]['b_uz_mm']='nan'
    with pytest.raises(InputError):module().center_profiles(rows)
