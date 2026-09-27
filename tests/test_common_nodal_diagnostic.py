"""Synthetic fields exercise matching and probe-coverage failures, not mechanics."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import math
import pytest
from oxypanel.model import InputError
from oxypanel.plate_refinement import POINTS

path=Path(__file__).resolve().parents[1]/'scripts/analyze_common_nodal_fields.py'
spec=importlib.util.spec_from_file_location('nodal_diagnostic',path)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


def field():
    positions=[*POINTS,(5.,5.,.5)]
    t={'nodes':dict(enumerate(positions,1)),'material':{'name':'synthetic'},'pressure_MPa':4.}
    return t,{time:{n:[0.,0.,1.] for n in t['nodes']} for time in (1.,2.)}


def test_off_axis_error_is_detected_when_historical_probes_are_identical():
    a=field();b=deepcopy(a);b[1][2.][18][2]=1.02
    result,rows=module.compare(a,b);phase=result['phases'][1]
    assert phase['historical_17_probes']['relative_uz_delta']==0
    assert phase['all_common']['max_uz_delta_mm']==pytest.approx(.02)
    assert phase['all_common']['relative_vector_delta']==pytest.approx(.02/1.02)
    assert phase['all_common']['vector_position_mm']==(5.,5.,.5)
    assert phase['regions']['interior']['max_vector_delta_mm']==pytest.approx(.02)
    assert result['global_spatial_convergence_status']=='not_evaluated'
    assert len(rows)==36


def test_matching_uses_coordinates_not_node_ids_and_reports_partial_coverage():
    a=field();t,b=deepcopy(a)
    t['nodes']={n+100:p for n,p in reversed(list(t['nodes'].items()))}
    b={time:{n+100:v for n,v in rows.items()} for time,rows in b.items()}
    t['nodes'][999]=(1.,1.,0.)
    for rows in b.values():rows[999]=[0.,0.,1000.]
    result,_=module.compare(a,(t,b))
    assert result['common_nodes']==18 and result['second_nodes']==19
    assert result['first_coverage']==1 and result['second_coverage']==pytest.approx(18/19)
    assert all(p['all_common']['max_vector_delta_mm']==0 for p in result['phases'])


@pytest.mark.parametrize('fault',['missing','nan','duplicate','foreign','material'])
def test_invalid_or_incompatible_fields_are_refused(fault):
    a=field();t,b=deepcopy(a)
    if fault=='missing':del b[1.][1]
    if fault=='nan':b[1.][1][0]=math.nan
    if fault=='duplicate':t['nodes'][2]=t['nodes'][1]
    if fault=='foreign':b[2.][10000]=[0,0,0]
    if fault=='material':t['material']={'name':'other'}
    with pytest.raises(InputError):module.compare(a,(t,b))


def test_zero_fields_use_the_documented_nonzero_scale():
    t,b=field()
    for rows in b.values():
        for v in rows.values():v[:]=[0.,0.,0.]
    result,_=module.compare((t,b),(t,b))
    assert all(p['vector_scale_mm']==1e-6 and p['all_common']['relative_vector_delta']==0 for p in result['phases'])
