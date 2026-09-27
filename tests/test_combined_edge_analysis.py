import copy
import importlib.util
from pathlib import Path
import pytest
from oxypanel.model import InputError


def module():
    path = Path(__file__).resolve().parents[1]/'scripts/analyze_combined_edge_fields.py'
    spec = importlib.util.spec_from_file_location('edge_fields', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rows():
    result = []
    for x, y in ((9.96875, 0), (-9.96875, 0), (0, 9.96875), (0, -9.96875), (0, 0)):
        r = dict(zip(('x_mm', 'y_mm', 'z_mm'), (x, y, .5)))
        a = [0, 0, 1]
        b = [x/10000, y/10000, 1.02 if x or y else 1]
        r.update({'a_u'+axis+'_mm': v for axis, v in zip('xyz', a)})
        r.update({'b_u'+axis+'_mm': v for axis, v in zip('xyz', b)})
        result.append(r)
    return result


def test_edge_counts_do_not_hide_failed_nodes_or_use_local_scale():
    summary = module().nodal_summary(rows())
    assert summary['nodes'] == 5
    assert summary['nodes_above_1_percent'] == 4
    assert sum(b['nodes'] for b in summary['bands']) == 5
    assert summary['bands'][0]['nodes_above_1_percent'] == 4
    assert summary['exceedance_distance_range_mm'] == [.03125, .03125]
    assert summary['exceedance_abs_z_range_mm'] == [.5, .5]
    assert all(v == 0 for v in summary['error_symmetry_relative_to_phase_amplitude'].values())
    # Global amplitude is increased away from the edge: no local renormalization.
    data = rows()
    data[-1]['a_uz_mm'] = data[-1]['b_uz_mm'] = 10
    second = module().nodal_summary(data)
    assert second['vector_scale_mm'] == 10
    assert second['nodes_above_1_percent'] == 0


def test_symmetry_transforms_vector_components():
    data = rows()
    data[1]['b_ux_mm'] *= -1  # wrong parity on the opposite edge
    summary = module().nodal_summary(data)
    assert summary['error_symmetry_relative_to_phase_amplitude']['reflect_x'] > 0
    assert summary['error_symmetry_relative_to_phase_amplitude']['reflect_y'] == 0


@pytest.mark.parametrize('fault', ['missing', 'duplicate', 'nan', 'outside'])
def test_invalid_nodal_fields_are_rejected(fault):
    data = rows()
    if fault == 'missing': data.pop(0)
    if fault == 'duplicate': data.append(data[0])
    if fault == 'nan': data[0]['b_uz_mm'] = float('nan')
    if fault == 'outside': data[0]['x_mm'] = 11
    with pytest.raises(InputError): module().nodal_summary(data)


def fields():
    points = [dict(element=1, point=1, xyz_mm=[9.99, 0, .49], weight_mm3=2, peeq=.1),
              dict(element=2, point=1, xyz_mm=[0, 0, 0], weight_mm3=8, peeq=0)]
    new = copy.deepcopy(points)
    new[0]['peeq'] = .2
    new[1]['peeq'] = .025
    return [{'time': 1., 'points': points}, {'time': 2., 'points': new}]


def test_plasticity_is_weighted_and_compared_only_within_one_mesh():
    result = module().plastic_summary(fields())
    first, second = result['phases']
    assert sum(p['quadrature_volume_mm3'] for p in first['bands']) == 10
    assert sum(p['estimated_plastic_volume_mm3'] for p in first['bands']) == 2
    assert sum(p['estimated_plastic_volume_mm3'] for p in second['bands']) == 10
    u = result['unloading']
    assert u['points_with_peeq_increase'] == 2
    assert u['estimated_volume_with_peeq_increase_mm3'] == 10
    assert u['peeq_volume_integral_increase_mm3'] == pytest.approx(.4)
    assert u['points_with_decrease_beyond_tolerance'] == 0


def test_plasticity_decrease_is_reported():
    data = fields()
    data[1]['points'][0]['peeq'] = .09
    u = module().plastic_summary(data)['unloading']
    assert u['points_with_decrease_beyond_tolerance'] == 1
    assert u['min_peeq_increment'] == pytest.approx(-.01)


@pytest.mark.parametrize('fault', ['time', 'coordinate', 'identity', 'missing', 'duplicate', 'weight', 'nan'])
def test_invalid_gauss_points_are_rejected(fault):
    data = fields()
    if fault == 'time': data[1]['time'] = 1.5
    if fault == 'coordinate': data[1]['points'][0]['xyz_mm'][0] = 9.98
    if fault == 'identity': data[1]['points'][0]['element'] = 3
    if fault == 'missing': data[1]['points'].pop()
    if fault == 'duplicate':
        for phase in data: phase['points'].append(phase['points'][0])
    if fault == 'weight':
        for phase in data: phase['points'][0]['weight_mm3'] = -2
    if fault == 'nan': data[1]['points'][0]['peeq'] = float('nan')
    with pytest.raises(InputError): module().plastic_summary(data)


def test_band_bounds_are_upper_inclusive_and_cover_center():
    m = module()
    for i, upper in enumerate(m.EDGES):
        assert m.band((10-upper, 0, .5)) == (i, upper)


def test_band_volume_error_is_visible_even_when_total_volume_matches():
    data = fields()
    # Synthetic quadrature puts all 400 mm³ in two bands; total is right but local is wrong.
    for phase in data:
        phase['points'][0]['weight_mm3'] = 4
        phase['points'][1]['weight_mm3'] = 396
    bands = module().plastic_summary(data)['phases'][0]['bands']
    assert sum(b['quadrature_volume_mm3'] for b in bands) == 400
    assert sum(b['analytic_band_volume_mm3'] for b in bands) == 400
    assert bands[0]['analytic_band_volume_mm3'] == pytest.approx(2.49609375)
    assert bands[0]['relative_band_volume_error'] > .6
