import copy
import importlib.util
from pathlib import Path
import pytest
from oxypanel.mechanical_case import file_digest, write_json
from oxypanel.model import InputError


def runner():
    path = Path(__file__).resolve().parents[1]/'scripts/run_combined_threads_diagnostic.py'
    spec = importlib.util.spec_from_file_location('combined_threads', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture(tmp_path, monkeypatch):
    m = runner()
    monkeypatch.setattr(m, 'ROOT', tmp_path)
    base = tmp_path/'old'
    base.mkdir()
    monkeypatch.setattr(m, 'BASE', base)
    folder = tmp_path/'new'
    candidate = folder/'interior'
    candidate.mkdir(parents=True)
    (candidate/'panel.inp').write_text('exact archived deck')
    write_json(candidate/'topology.json', {'fixture': True})
    hashes = {n: file_digest(candidate/n) for n in ('panel.inp', 'topology.json')}
    write_json(base/'protocol.json', {'input_sha256': hashes})
    (tmp_path/'frozen.py').write_text('source')
    (tmp_path/'proof.json').write_text('proof')
    evidence = {'image_id': 'fixed-image'}
    monkeypatch.setattr(m, 'read_reference', lambda name: (({}, {}), evidence))
    p = {'id': m.ID, 'max_runs': 1, 'resources': m.LIMITS, 'solver_threads': 4,
        'environment': m.ENVIRONMENT, 'tolerance': m.TOLERANCE, 'reference': evidence,
        'source_sha256': {'frozen.py': file_digest(tmp_path/'frozen.py')},
        'prerequisites_sha256': {'proof.json': file_digest(tmp_path/'proof.json')},
        'input_sha256': hashes, 'scope': 'fixture'}
    write_json(folder/'protocol.json', p)
    return m, folder, candidate, p


@pytest.mark.parametrize('mutation', ['threads', 'budget', 'tolerance', 'environment',
    'source', 'proof', 'input', 'reference', 'old_input'])
def test_changes_rejected_before_solver(tmp_path, monkeypatch, mutation):
    m, folder, candidate, p = fixture(tmp_path, monkeypatch)
    if mutation == 'threads': p['solver_threads'] = 1
    if mutation == 'budget': p['resources'] = {**p['resources'], 'timeout_seconds': 3600}
    if mutation == 'tolerance': p['tolerance'] = .02
    if mutation == 'environment': p['environment'] = {**p['environment'], 'OMP_NUM_THREADS': '1'}
    if mutation == 'source': (tmp_path/'frozen.py').write_text('changed')
    if mutation == 'proof': (tmp_path/'proof.json').write_text('changed')
    if mutation == 'input': (candidate/'panel.inp').write_text('changed')
    if mutation == 'reference': p['reference'] = {'image_id': 'other'}
    if mutation == 'old_input': write_json(m.BASE/'protocol.json', {'input_sha256': {}})
    write_json(folder/'protocol.json', p)
    monkeypatch.setattr(m, 'execute', lambda *a, **k: pytest.fail('must not start solver'))
    with pytest.raises(InputError): m.run(folder)


def test_timeout_retained_and_no_retry_even_after_summary_removed(tmp_path, monkeypatch):
    m, folder, candidate, p = fixture(tmp_path, monkeypatch)
    calls = []
    def expired(out, solver, resources, **kwargs):
        calls.append((resources.timeout_seconds, kwargs))
        (out/solver).mkdir()
        return {'completed_without_solver_error': False, 'execution_status': 'timed_out'}
    monkeypatch.setattr(m, 'execute', expired)
    result = m.run(folder)
    assert result['execution']['execution_status'] == 'timed_out'
    assert result['extraction_status'] == result['global_spatial_convergence_status'] == result['qualification_status'] == 'not_evaluated'
    assert 'comparison' not in result
    with pytest.raises(InputError, match='déjà tenté'): m.run(folder)
    (folder/'study.json').unlink()
    with pytest.raises(InputError, match='déjà tenté'): m.run(folder)
    assert calls == [(1800, {'solver_threads': 4})]


@pytest.mark.parametrize('bad', ['threads', 'image', 'environment', 'truncated'])
def test_completed_solver_is_not_sufficient_for_acceptance(tmp_path, monkeypatch, bad):
    m, folder, candidate, p = fixture(tmp_path, monkeypatch)
    meta = {'completed_without_solver_error': True, 'execution_status': 'completed',
        'image_id': 'fixed-image', 'resources': m.LIMITS, 'solver_threads_requested': 4,
        'execution_environment': m.ENVIRONMENT, 'input_sha256': {'panel.inp': p['input_sha256']['panel.inp']}}
    if bad == 'threads': meta['solver_threads_requested'] = 1
    if bad == 'image': meta['image_id'] = 'different'
    if bad == 'environment': meta['execution_environment'] = {}
    monkeypatch.setattr(m, 'execute', lambda *a, **k: meta)
    def extract(*args):
        if bad != 'truncated': pytest.fail('wrong provenance must precede extraction')
        raise InputError('Charge ou décharge nodale absente')
    monkeypatch.setattr(m, 'extract', extract)
    result = m.run(folder)
    assert result['extraction_status'] == 'rejected'
    assert result['global_spatial_convergence_status'] == result['qualification_status'] == 'not_evaluated'
    assert 'comparison' not in result


@pytest.mark.parametrize('mutation', ['study', 'raw', 'external'])
def test_archived_proof_is_checked_without_using_current_sources(tmp_path, monkeypatch, mutation):
    m = runner()
    monkeypatch.setattr(m, 'ROOT', tmp_path)
    folder = tmp_path/'old'
    folder.mkdir()
    write_json(folder/'protocol.json', {'source_sha256': {'obsolete.py': 'historical-version'}})
    (folder/'panel.inp').write_text('unchanged')
    study = {'protocol_sha256': file_digest(folder/'protocol.json'),
        'raw_artifacts_sha256': {'panel.inp': file_digest(folder/'panel.inp')}}
    write_json(folder/'study.json', study)
    proof = tmp_path/'proof.json'
    write_json(proof, {'study_sha256': file_digest(folder/'study.json')})
    assert m.archive(folder, proof)[0] == study
    if mutation == 'study': write_json(folder/'study.json', {})
    if mutation == 'raw': (folder/'panel.inp').write_text('changed')
    if mutation == 'external':
        study['raw_artifacts_sha256'] = {'../external': 'no'}
        write_json(folder/'study.json', study)
        write_json(proof, {'study_sha256': file_digest(folder/'study.json')})
    with pytest.raises(InputError): m.archive(folder, proof)
