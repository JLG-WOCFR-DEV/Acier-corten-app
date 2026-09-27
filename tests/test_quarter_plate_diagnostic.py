import copy
import importlib.util
from pathlib import Path
import pytest
from oxypanel.mechanical_case import write_json
from oxypanel.model import InputError
from oxypanel.plate_fields import point_geometry


def module():
    path = Path(__file__).resolve().parents[1]/'scripts/run_quarter_plate_diagnostic.py'
    spec = importlib.util.spec_from_file_location('quarter_diagnostic', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope='module')
def topology():
    m = module()
    from run_combined_diagnostic import topology as complete
    full = complete()
    return full, m.quarter(full)


def test_quarter_keeps_elements_and_rebuilds_correct_face_loads(topology):
    full, t = topology
    assert len(t['elements']) == 1352 and t['mesh'] == [13, 13, 8]
    assert all(conn == full['elements'][eid-1] for conn, eid in zip(t['elements'], t['full_element_ids']))
    assert all(p == full['nodes'][n] and p[0] >= 0 and p[1] >= 0 for n, p in t['nodes'].items())
    assert sum(point_geometry(t, e, p)[1] for e in range(1, 1353) for p in range(1, 28)) == pytest.approx(100)
    assert sum(t['force_z_N'].values()) == pytest.approx(-400)
    for axis in (0, 1):
        assert sum(f*t['nodes'][n][axis] for n, f in t['force_z_N'].items()) == pytest.approx(-2000)
        assert sum(f*t['nodes'][n][axis]**2 for n, f in t['force_z_N'].items()) == pytest.approx(-400*100/3)
    # Forces on a symmetry plane are assembled from quarter faces, not copied from the full plate.
    assert any(t['force_z_N'][n] != full['force_z_N'][n] for n in t['force_z_N']
               if t['nodes'][n][0] == 0 or t['nodes'][n][1] == 0)


def test_support_groups_constrain_only_normal_dofs_on_cut_planes(topology):
    _, t = topology
    assert set(t['root']) == set(t['clamp']+t['symmetry_x']+t['symmetry_y'])
    assert not set(t['clamp']) & set(t['symmetry_x']+t['symmetry_y'])
    text = module().deck(t)
    assert 'ROOT, 1, 3' not in text
    assert '*BOUNDARY\nCLAMP, 1, 3\nSYMX, 1, 1\nSYMY, 2, 2\n' in text
    assert text.count('0.025, 1, 0.00001, 0.025') == 2


def test_balance_includes_pressure_moment_and_allows_free_symmetry_components(topology):
    _, t = topology
    m = module()
    blocks = {time: {n: [0., 0., 0.] for n in t['nodes']} for time in (1., 2.)}
    for time in blocks:
        blocks[time][t['center']][2] = -.01
    phases = [{'time': 1., 'root_force_N': [0, 0, 400], 'root_moment_Nmm': [2000, -2000, 0]},
              {'time': 2., 'root_force_N': [0, 0, 0], 'root_moment_Nmm': [0, 0, 0]}]
    assert max(p['moment_error'] for p in m.balances(t, phases, blocks)['phases']) < 1e-12
    bad = copy.deepcopy(phases)
    bad[0]['root_moment_Nmm'] = [0, 0, 0]
    with pytest.raises(InputError, match='Bilan'): m.balances(t, bad, blocks)
    blocks[1.][t['center']][0] = .01
    with pytest.raises(InputError, match='contraint'): m.balances(t, phases, blocks)


def test_reflected_vectors_cover_full_mesh_and_preserve_parity(topology):
    full, t = topology
    blocks = {time: {n: [p[0], p[1], -time] for n, p in t['nodes'].items()} for time in (1., 2.)}
    reflected = module().mirrored_displacements(full, t, blocks)
    for time, rows in reflected.items():
        assert len(rows) == len(full['nodes'])
        for n, vector in rows.items():
            assert vector == [full['nodes'][n][0], full['nodes'][n][1], -time]


def integration():
    q = {'xyz_mm': [1, 2, .25], 'stress_MPa': [1, 2, 3, 4, 5, 6], 'peeq': .1}
    full = []
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        full.append({'xyz_mm': [sx, sy*2, .25], 'stress_MPa': [1, 2, 3, sx*sy*4, sx*5, sy*6], 'peeq': .1})
    return ([{'time': t, 'points': copy.deepcopy(full)} for t in (1., 2.)],
            [{'time': t, 'points': [copy.deepcopy(q)]} for t in (1., 2.)])


def test_shear_stress_parity_is_required_for_equivalence():
    m = module()
    a, b = integration()
    assert all(p['max_stress_component_delta_over_yield'] == p['max_relative_peeq_delta'] == 0
               for p in m.compare_integration(a, b))
    a[1]['points'][1]['stress_MPa'][3] *= -1
    assert m.compare_integration(a, b)[1]['max_stress_component_delta_over_yield'] == pytest.approx(8/250)


@pytest.mark.parametrize('fault', ['phase', 'coordinate', 'missing', 'duplicate', 'nan'])
def test_incomplete_or_invalid_integration_is_refused(fault):
    a, b = integration()
    if fault == 'phase': b[1]['time'] = 1.5
    if fault == 'coordinate': a[0]['points'][0]['xyz_mm'][0] = 1.1
    if fault == 'missing': a[0]['points'].pop()
    if fault == 'duplicate': b[0]['points'].append(b[0]['points'][0])
    if fault == 'nan': a[0]['points'][0]['stress_MPa'][0] = float('nan')
    with pytest.raises(InputError): module().compare_integration(a, b)


def test_timeout_is_retained_without_retry(tmp_path, monkeypatch):
    m = module()
    write_json(tmp_path/'protocol.json', {'fixture': True})
    (tmp_path/'quarter').mkdir()
    monkeypatch.setattr(m, 'validate', lambda *a: None)
    calls = []
    def expired(folder, solver, resources, **kwargs):
        calls.append((resources.timeout_seconds, kwargs))
        (folder/solver).mkdir()
        return {'completed_without_solver_error': False, 'execution_status': 'timed_out'}
    monkeypatch.setattr(m, 'execute', expired)
    r = m.run(tmp_path)
    assert r['extraction_status'] == r['global_spatial_convergence_status'] == r['qualification_status'] == 'not_evaluated'
    with pytest.raises(InputError, match='déjà tenté'): m.run(tmp_path)
    (tmp_path/'study.json').unlink()
    with pytest.raises(InputError, match='déjà tenté'): m.run(tmp_path)
    assert calls == [(600, {'solver_threads': 4})]


@pytest.mark.parametrize('field,value', [('resources', {}), ('solver_threads', 1), ('tolerance', .01), ('environment', {})])
def test_protocol_changes_refused_before_execution(tmp_path, monkeypatch, field, value):
    m = module()
    p = {'id': m.ID, 'max_runs': 1, 'resources': m.LIMITS, 'solver_threads': 4,
         'environment': m.ENVIRONMENT, 'tolerance': m.TOLERANCE}
    p[field] = value
    write_json(tmp_path/'protocol.json', p)
    monkeypatch.setattr(m, 'execute', lambda *a, **k: pytest.fail('must not run'))
    with pytest.raises(InputError, match='Protocole'): m.run(tmp_path)
