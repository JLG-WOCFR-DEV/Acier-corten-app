import importlib.util
import json
from pathlib import Path

import pytest


def campaign_module():
    path = Path(__file__).resolve().parents[1]/'scripts/run_bending_reference.py'
    spec = importlib.util.spec_from_file_location('bending_campaign',path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_preparation_freezes_inputs_without_solver_and_refuses_reuse(tmp_path,monkeypatch):
    module = campaign_module()
    monkeypatch.setattr(module,'execute',lambda *a,**kw: pytest.fail('Preparation must not run a solver'))
    folder = tmp_path/'study'
    protocol = module.prepare(folder)
    assert len(protocol['jobs']) == 12
    assert protocol['qualification_status'] == 'not_evaluated'
    for job in protocol['jobs']:
        assert module.file_digest(folder/job['id']/'panel.inp') == job['deck_sha256']
        assert module.file_digest(folder/job['id']/'topology.json') == job['topology_sha256']
    before = (folder/'protocol.json').read_bytes()
    with pytest.raises(FileExistsError):
        module.prepare(folder)
    assert (folder/'protocol.json').read_bytes() == before


def test_failed_solver_never_gets_a_favorable_campaign_status(tmp_path,monkeypatch):
    module = campaign_module()
    protocol = module.prepare(tmp_path/'failed')
    monkeypatch.setattr(module,'execute',lambda *a,**kw: {
        'execution_status': 'failed', 'completed_without_solver_error': False,
        'reason': 'fixture: solver unavailable'})
    summary = module.run(tmp_path/'failed',protocol)
    assert summary['numerical_status'] == 'insufficient'
    assert summary['sign_inversion_pass'] is None
    assert all(s['numerical_status'] == 'insufficient' for s in summary['studies'])
    assert all('assessment' not in r for r in summary['results'])
    assert json.loads((tmp_path/'failed/summary.json').read_text()) == summary


@pytest.mark.parametrize('status',['cancelled','timed_out'])
def test_cancel_or_timeout_stops_remaining_jobs(tmp_path,monkeypatch,status):
    module = campaign_module()
    protocol = module.prepare(tmp_path/'stopped')
    calls = []
    def execute(*args,**kwargs):
        calls.append(args)
        return {'execution_status':status, 'completed_without_solver_error':False}
    monkeypatch.setattr(module,'execute',execute)
    summary = module.run(tmp_path/'stopped',protocol)
    assert len(calls) == 1
    assert len(summary['results']) == 12
    assert all(r['execution']['execution_status'] == 'not_started' for r in summary['results'][1:])
    assert summary['numerical_status'] == 'insufficient'
