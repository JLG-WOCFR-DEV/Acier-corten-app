import subprocess
import pytest

from oxypanel.mechanical_case import Resources, read_json
from oxypanel.solver_runner import execute


@pytest.mark.parametrize('threads,cpus', [(1, 2), (4, 4), (1, .5)])
def test_thread_request_is_bounded_explicit_and_preserved_on_timeout(tmp_path, monkeypatch, threads, cpus):
    (tmp_path/'panel.inp').write_text('input')
    calls = []
    def fake(args, **kwargs):
        calls.append(args)
        if args[1] == 'run':
            raise subprocess.TimeoutExpired(args, 1, stderr=b'timeout')
        return subprocess.CompletedProcess(args, 0, stdout='image-id', stderr='')
    monkeypatch.setattr(subprocess, 'run', fake)
    kwargs = {} if threads == 1 else {'solver_threads': threads}
    result = execute(tmp_path, 'calculix', Resources(cpus=cpus, timeout_seconds=1), **kwargs)
    command = next(args for args in calls if args[1] == 'run')
    environment = dict(command[i+1].split('=', 1) for i, value in enumerate(command) if value == '--env')
    assert environment == result['execution_environment'] == {
        'OMP_NUM_THREADS': str(threads), 'OPENBLAS_NUM_THREADS': '1',
        'CCX_NPROC_STIFFNESS': str(threads), 'CCX_NPROC_EQUATION_SOLVER': str(threads),
        'CCX_NPROC_RESULTS': str(threads)}
    assert result['solver_threads_requested'] == threads
    assert result['execution_status'] == 'timed_out'
    assert result['numerical_status'] == 'not_evaluated'
    assert read_json(tmp_path/'calculix/run.json') == result
    assert any(args[1:3] == ['rm', '-f'] for args in calls)
    with pytest.raises(FileExistsError):
        execute(tmp_path, 'calculix', Resources(cpus=cpus), **kwargs)


@pytest.mark.parametrize('solver,threads,cpus', [
    ('calculix', True, 4), ('calculix', 4.0, 4), ('calculix', '4', 4),
    ('calculix', 0, 4), ('calculix', 5, 4), ('calculix', 3, 2.5), ('aster', 2, 4)])
def test_invalid_parallel_request_does_not_launch_or_create_outputs(tmp_path, monkeypatch, solver, threads, cpus):
    monkeypatch.setattr(subprocess, 'run', lambda *a, **k: pytest.fail('No Docker call expected'))
    with pytest.raises(ValueError):
        execute(tmp_path, solver, Resources(cpus=cpus), solver_threads=threads)
    assert not list(tmp_path.iterdir())
