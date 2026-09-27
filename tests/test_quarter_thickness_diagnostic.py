import importlib.util
from pathlib import Path
import pytest
from oxypanel.mechanical_case import write_json
from oxypanel.model import InputError
from oxypanel.plate_fields import point_geometry


def module():
    path = Path(__file__).resolve().parents[1]/'scripts/run_quarter_thickness_diagnostic.py'
    spec = importlib.util.spec_from_file_location('quarter_thickness', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope='module')
def reference():
    module()  # scripts path
    from run_combined_diagnostic import topology
    from run_quarter_plate_diagnostic import quarter
    from run_quarter_edge_diagnostic import refined
    return refined(quarter(topology()))


def positions(t, members):
    return {tuple(t['nodes'][n]) for n in members}


def test_generator_reproduces_verified_coarse_quarter_by_physical_positions(reference):
    m = module()
    x, _, z = reference['grading']['vertex_axes_mm']
    new = m.mesh_axes(reference, x, z)
    for group in ('nodes', 'root', 'clamp', 'symmetry_x', 'symmetry_y', 'probes'):
        assert positions(new, new[group]) == positions(reference, reference[group])
    old_elements = {tuple(tuple(reference['nodes'][n]) for n in conn) for conn in reference['elements']}
    new_elements = {tuple(tuple(new['nodes'][n]) for n in conn) for conn in new['elements']}
    assert old_elements == new_elements
    old_force = {tuple(reference['nodes'][n]): f for n, f in reference['force_z_N'].items()}
    new_force = {tuple(new['nodes'][n]): f for n, f in new['force_z_N'].items()}
    assert old_force == new_force
    assert new['nodes'][new['center']] == list(reference['nodes'][reference['center']])


def test_refinement_is_nested_local_and_preserves_load_work(reference):
    m = module()
    t = m.refined(reference)
    assert t['mesh'] == [14, 14, 16] and len(t['elements']) == 3136
    x0, y0, z0 = reference['grading']['vertex_axes_mm']
    x, y, z = t['grading']['vertex_axes_mm']
    assert x == x0 and y == y0
    assert set(z0) <= set(z)
    assert all(b-a == .0625 for a,b in zip(z,z[1:]))
    assert len(t['nodes']) > len(reference['nodes'])
    assert positions(reference, reference['nodes']) <= positions(t, t['nodes'])
    assert 'full_element_ids' not in t
    assert sum(point_geometry(t, e, p)[1] for e in range(1, 3137) for p in range(1, 28)) == pytest.approx(100)
    assert sum(t['force_z_N'].values()) == pytest.approx(-400)
    for axis in (0, 1):
        assert sum(f*t['nodes'][n][axis] for n, f in t['force_z_N'].items()) == pytest.approx(-2000)
        assert sum(f*t['nodes'][n][axis]**2 for n, f in t['force_z_N'].items()) == pytest.approx(-400*100/3)
    text = m.fine_deck(m.quarter_deck(t))
    assert text.count('0.0125, 1, 0.00001, 0.0125') == 2
    assert 'ROOT, 1, 3' not in text


def test_reflection_reports_new_nodes_and_complete_common_coverage(reference):
    m = module()
    fine = m.refined(reference)
    def data(t):
        return {time: {n: [p[0]*.001, p[1]*.001, -time*.01] for n, p in t['nodes'].items()}
                for time in (1., 2.)}
    coarse = m.expand(reference, data(reference))
    expanded = m.expand(fine, data(fine))
    result, _ = m.compare(coarse, expanded)
    assert result['common_nodes'] == result['first_nodes'] == 28913
    assert result['second_nodes'] > 28913
    assert result['second_coverage'] == pytest.approx(28913/result['second_nodes'])
    assert all(p['all_common']['relative_vector_delta'] == 0 for p in result['phases'])


def test_reflection_refuses_motion_normal_to_symmetry_cut(reference):
    blocks = {time: {n: [0., 0., 0.] for n in reference['nodes']} for time in (1., 2.)}
    blocks[1.][reference['center']][0] = 1e-4
    with pytest.raises(InputError, match='symétrie'): module().expand(reference, blocks)


@pytest.mark.parametrize('fault', ['too_many', 'nonincreasing', 'nan', 'wrong_z'])
def test_unplanned_meshes_are_refused(reference, fault):
    x, _, z = reference['grading']['vertex_axes_mm']
    x, z = list(x), list(z)
    if fault == 'too_many': x = sorted(x+[9.98, 9.99])
    if fault == 'nonincreasing': x[1] = x[0]
    if fault == 'nan': x[1] = float('nan')
    if fault == 'wrong_z': z[1] = -.4
    with pytest.raises(InputError): module().mesh_axes(reference, x, z)


def test_timeout_preserves_failure_and_blocks_retry(tmp_path, monkeypatch):
    m = module()
    write_json(tmp_path/'protocol.json', {'fixture': True})
    (tmp_path/'thickness').mkdir()
    monkeypatch.setattr(m, 'validate', lambda *a: None)
    calls = []
    def expired(folder, solver, resources, **kwargs):
        calls.append((resources.timeout_seconds, kwargs))
        (folder/solver).mkdir()
        return {'completed_without_solver_error': False, 'execution_status': 'timed_out'}
    monkeypatch.setattr(m, 'execute', expired)
    result = m.run(tmp_path)
    assert result['extraction_status'] == result['global_spatial_convergence_status'] == result['qualification_status'] == 'not_evaluated'
    with pytest.raises(InputError, match='déjà tenté'): m.run(tmp_path)
    (tmp_path/'study.json').unlink()
    with pytest.raises(InputError, match='déjà tenté'): m.run(tmp_path)
    assert calls == [(1800, {'solver_threads': 4})]


@pytest.mark.parametrize('field,value', [('elements', 2000), ('step', .025), ('tolerance', .02), ('resources', {})])
def test_changed_budget_or_step_refused_before_solver(tmp_path, monkeypatch, field, value):
    m = module()
    p = {'id': m.ID, 'max_runs': 1, 'resources': m.LIMITS, 'solver_threads': 4,
        'environment': m.ENVIRONMENT, 'tolerance': m.TOLERANCE, 'step': .0125, 'increments': 160, 'elements': 3136}
    p[field] = value
    write_json(tmp_path/'protocol.json', p)
    monkeypatch.setattr(m, 'execute', lambda *a, **k: pytest.fail('must not run'))
    with pytest.raises(InputError, match='Protocole'): m.run(tmp_path)


def test_z_refinement_preserves_surface_loads_and_resolves_quadrature(reference):
    m = module()
    t = m.refined(reference)
    by_position = lambda t: {tuple(t['nodes'][n]): f for n,f in t['force_z_N'].items()}
    assert by_position(t) == by_position(reference)
    volume, z2 = 0., 0.
    for e in range(1, len(t['elements'])+1):
        for g in range(1, 28):
            xyz, weight = point_geometry(t, e, g)
            assert weight > 0
            volume += weight
            z2 += weight*xyz[2]**2
    assert volume == pytest.approx(100)
    assert z2 == pytest.approx(100/12)
    assert t['nodes'][t['center']] == [0., 0., 0.]
    for n in t['symmetry_x']: assert t['nodes'][n][0] == 0
    for n in t['symmetry_y']: assert t['nodes'][n][1] == 0
    assert not (set(t['clamp']) & (set(t['symmetry_x']) | set(t['symmetry_y'])))
    assert set(t['root']) == set(t['clamp']) | set(t['symmetry_x']) | set(t['symmetry_y'])


@pytest.mark.parametrize('errors,expected', [([.01,.01], 'thickness_displacement_criterion_met'),
    ([.001,.010001], 'insufficient'), ([.010001,.001], 'insufficient')])
def test_each_endpoint_must_meet_predeclared_tolerance(errors, expected):
    nodes = {'phases': [{'time': time, 'all_common': {'relative_vector_delta': error}}
                       for time,error in zip((1.,2.),errors)]}
    assert module().thickness_status(nodes) == expected


@pytest.mark.parametrize('error', [float('nan'), float('inf'), -.1])
def test_invalid_errors_never_get_favorable_status(error):
    nodes = {'phases': [{'time': time, 'all_common': {'relative_vector_delta': error}}
                       for time in (1.,2.)]}
    with pytest.raises(InputError): module().thickness_status(nodes)


def test_missing_phase_is_not_a_pass():
    with pytest.raises(InputError): module().thickness_status({'phases': []})
