from copy import deepcopy
import numpy as np
import pytest
from oxypanel.view_loads import load_context
from oxypanel.model import InputError


def fixture(support='clamped_perimeter', pressure=.2, gravity=(0, -10, 0)):
    points=[[0,0,0],[10,0,0],[10,20,0],[0,20,0],[3,5,0],[7,5,0],[7,15,0],[3,15,0]]
    triangles=[[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]]
    mesh={'coordinates':'mechanical_y_up','nodes':{str(i):p for i,p in enumerate(points)},'triangles':triangles,
          'groups':{'bottom':[0,1],'exterior':[0,1,2,3],'cutouts':[4,5,6,7]}}
    case={'support':support,'width_mm':10,'height_mm':20,'loads':{'pressure_MPa':pressure,'gravity_m_s2':list(gravity)}}
    fixed=[0,1] if support=='clamped_bottom' else [0,1,2,3]
    constraints={str(n):[1,2,3,4,5,6] for n in fixed}
    if support=='simply_supported_perimeter':constraints={'0':[1,2,3],'1':[2,3],'2':[3],'3':[3]}
    record={'support':support,'aster_constraints':constraints,'calculix_constraints':deepcopy(constraints),
            'applied_force_N':(np.array([0,0,pressure*160])+2*np.array(gravity)).tolist()}
    return case,mesh,record


@pytest.mark.parametrize('support',['clamped_bottom','clamped_perimeter','simply_supported_perimeter'])
@pytest.mark.parametrize('solver',['aster','calculix'])
def test_recorded_outer_supports_and_signed_loads_preserve_holes(support,solver):
    case,mesh,record=fixture(support)
    value=load_context(case,mesh,record,solver,2)
    assert value['pressure_force_N']==pytest.approx([0,0,32])
    assert value['gravity_force_N']==[0,-20,0]
    assert len(value['support_segments_mm'])==(1 if support=='clamped_bottom' else 4)
    assert len(value['anchors'])==(2 if support=='simply_supported_perimeter' else 0)
    assert len(value['pressure_points_mm'])<=9
    # Every displayed pressure anchor is an actual triangle centroid, never in the hole.
    for x,y,z in value['pressure_points_mm']:
        assert not (3<x<7 and 5<y<15) and z==0
    assert value['centroid_mm']==pytest.approx([5,10,0])


def test_inverted_pressure_and_absent_gravity_are_not_reference_weight():
    case,mesh,record=fixture(pressure=-.2,gravity=(0,0,0))
    value=load_context(case,mesh,record,'aster',2)
    assert value['pressure_force_N']==pytest.approx([0,0,-32]) and value['gravity_force_N']==[0,0,0]
    case,mesh,record=fixture(pressure=0)
    assert load_context(case,mesh,record,'aster',2)['pressure_points_mm']==[]


@pytest.mark.parametrize('defect',['hole','empty','unknown_node','moved_support','missing_constraint','wrong_dof','force_mismatch'])
def test_bad_supports_or_loads_refused(defect):
    case,mesh,record=fixture()
    if defect=='hole':mesh['groups']['exterior']=[4,5,6,7]
    if defect=='empty':mesh['groups']['exterior']=[]
    if defect=='unknown_node':mesh['groups']['bottom'].append(99)
    if defect=='moved_support':mesh['nodes']['0'][0]=1
    if defect=='missing_constraint':record['aster_constraints'].pop('1')
    if defect=='wrong_dof':record['aster_constraints']['0']=[3]
    if defect=='force_mismatch':record['applied_force_N'][2]*=-1
    with pytest.raises(InputError):load_context(case,mesh,record,'aster',2)
