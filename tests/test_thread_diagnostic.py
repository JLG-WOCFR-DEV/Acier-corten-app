import copy
import importlib.util
from pathlib import Path
import pytest

from oxypanel.mechanical_case import write_json
from oxypanel.model import InputError


def runner():
    path = Path(__file__).resolve().parents[1]/'scripts/run_thread_diagnostic.py'
    spec = importlib.util.spec_from_file_location('thread_diagnostic', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fields():
    return [{'time': t, 'points': [{'element': 1, 'point': 1, 'xyz_mm': [0, 0, 0],
        'stress_MPa': [250, 0, 0, 0, 0, 0], 'peeq': .01}]} for t in (1., 2.)]


def test_integration_comparison_detects_changes_without_averaging():
    old = fields()
    new = copy.deepcopy(old)
    new[1]['points'][0]['stress_MPa'][3] = 2.5
    new[1]['points'][0]['peeq'] = .02
    result = runner().integration_changes(old, new)
    assert result[0]['max_stress_component_delta_over_yield'] == 0
    assert result[1]['max_stress_component_delta_over_yield'] == pytest.approx(.01)
    assert result[1]['max_relative_peeq_delta'] == pytest.approx(.5)


@pytest.mark.parametrize('mutation', ['coordinate', 'time', 'point', 'missing'])
def test_integration_correspondence_cannot_be_assumed(mutation):
    old = fields()
    new = copy.deepcopy(old)
    if mutation == 'coordinate': new[0]['points'][0]['xyz_mm'][2] = .1
    if mutation == 'time': new[0]['time'] = .9
    if mutation == 'point': new[0]['points'][0]['point'] = 2
    if mutation == 'missing': new[0]['points'] = []
    with pytest.raises(InputError): runner().integration_changes(old, new)


def test_timeout_is_retained_without_retry(tmp_path, monkeypatch):
    module = runner()
    write_json(tmp_path/'protocol.json', {'fixture': True})
    monkeypatch.setattr(module, 'validate', lambda *a: None)
    calls = []
    def expired(folder, solver, resources, **kwargs):
        calls.append((solver, resources.timeout_seconds, kwargs))
        folder.mkdir()
        (folder/solver).mkdir()
        return {'completed_without_solver_error': False, 'execution_status': 'timed_out'}
    monkeypatch.setattr(module, 'execute', expired)
    result = module.run(tmp_path)
    assert result['execution']['execution_status'] == 'timed_out'
    assert result['extraction_status'] == result['qualification_status'] == 'not_evaluated'
    with pytest.raises(InputError, match='déjà tenté'): module.run(tmp_path)
    assert calls == [('calculix', 600, {'solver_threads': 4})]
