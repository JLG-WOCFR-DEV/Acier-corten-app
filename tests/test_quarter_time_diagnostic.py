import importlib.util
from pathlib import Path
import pytest
from oxypanel.mechanical_case import write_json
from oxypanel.model import InputError


def module():
    path = Path(__file__).resolve().parents[1]/'scripts/run_quarter_time_diagnostic.py'
    spec = importlib.util.spec_from_file_location('quarter_time', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_only_two_step_lines_change():
    m = module()
    text = 'header\n'+m.OLD_STEP+'\nloads unchanged\n'+m.OLD_STEP+'\nend\n'
    fine = m.fine_deck(text)
    assert fine.replace(m.NEW_STEP, m.OLD_STEP) == text
    assert fine.count(m.NEW_STEP) == 2
    for invalid in (text.replace(m.OLD_STEP, '', 1), fine, text+'\n'+m.OLD_STEP):
        with pytest.raises(InputError): m.fine_deck(invalid)


def metrics():
    nodes = {'phases': [{'phase': name, 'all_common': {'relative_vector_delta': .005}}
                        for name in ('loaded', 'unloaded')]}
    fields = [{'time': t, 'max_relative_peeq_delta': .005, 'max_stress_component_delta_over_yield': .02}
              for t in (1., 2.)]
    return nodes, fields


def test_displacements_and_plastic_strain_are_both_required():
    m = module()
    n, f = metrics()
    assert m.temporal_status(n, f) == 'endpoint_temporal_criterion_met'
    f[1]['max_relative_peeq_delta'] = .011
    assert m.temporal_status(n, f) == 'insufficient'
    n, f = metrics()
    n['phases'][0]['all_common']['relative_vector_delta'] = .011
    assert m.temporal_status(n, f) == 'insufficient'


@pytest.mark.parametrize('fault', ['phase', 'time', 'nan', 'negative', 'stress_nan'])
def test_invalid_summary_never_receives_favorable_status(fault):
    n, f = metrics()
    if fault == 'phase': n['phases'].pop()
    if fault == 'time': f[1]['time'] = 1.5
    if fault == 'nan': f[1]['max_relative_peeq_delta'] = float('nan')
    if fault == 'negative': n['phases'][0]['all_common']['relative_vector_delta'] = -1
    if fault == 'stress_nan': f[0]['max_stress_component_delta_over_yield'] = float('nan')
    with pytest.raises(InputError): module().temporal_status(n, f)


def test_timeout_retained_without_retry(tmp_path, monkeypatch):
    m = module()
    write_json(tmp_path/'protocol.json', {'fixture': True})
    (tmp_path/'fine-step').mkdir()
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
    assert calls == [(600, {'solver_threads': 4})]


@pytest.mark.parametrize('field,value', [('step', .00625), ('increments', 80), ('tolerance', .02), ('solver_threads', 1), ('resources', {})])
def test_changed_protocol_refused_before_solver(tmp_path, monkeypatch, field, value):
    m = module()
    p = {'id': m.ID, 'max_runs': 1, 'resources': m.LIMITS, 'solver_threads': 4,
        'environment': m.ENVIRONMENT, 'tolerance': m.TOLERANCE, 'step': .0125, 'increments': 160}
    p[field] = value
    write_json(tmp_path/'protocol.json', p)
    monkeypatch.setattr(m, 'execute', lambda *a, **k: pytest.fail('must not run'))
    with pytest.raises(InputError, match='Protocole'): m.run(tmp_path)
