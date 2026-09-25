import importlib.util
import json
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('g2_campaign', ROOT / 'scripts/run_g2_campaign.py')
campaign = importlib.util.module_from_spec(spec)
spec.loader.exec_module(campaign)


def test_prepare_only_accepts_the_compatible_pair_and_writes_no_solver_output(tmp_path):
    destination = tmp_path / 'campaign'
    old = sys.argv
    sys.argv = ['run_g2_campaign.py', '--out', str(destination), '--prepare-only']
    try:
        campaign.main()
    finally:
        sys.argv = old
    checks = json.loads((destination / 'bounds.json').read_text())['checks']
    assert all(item['error'] is None for item in checks)
    areas = {item['id']: item['area_mm2'] for item in checks}
    assert areas['pleine-1'] == 180000
    assert areas['ajouree-1'] < 180000
    assert areas['if17-2'] == 8000
    assert not list(destination.glob('*/aster'))
    assert not list(destination.glob('*/calculix'))


def test_outer_rectangle_rejects_a_smaller_plate():
    from shapely import wkt
    geometry = wkt.loads(campaign.rectangle_wkt(200, 600))
    assert campaign.outer_rectangle_error(geometry, 300, 600)
    assert campaign.outer_rectangle_error(wkt.loads(campaign.rectangle_wkt(300, 600)), 300, 600) is None


def test_prepare_only_refuses_a_nonempty_directory(tmp_path):
    destination = tmp_path / 'campaign'
    destination.mkdir()
    (destination / 'existing').write_text('keep')
    old = sys.argv
    sys.argv = ['run_g2_campaign.py', '--out', str(destination), '--prepare-only']
    try:
        with pytest.raises(SystemExit):
            campaign.main()
    finally:
        sys.argv = old
    assert (destination / 'existing').read_text() == 'keep'


def test_prepare_without_git_keeps_code_provenance_and_never_runs_solvers(tmp_path, monkeypatch):
    monkeypatch.setenv('PATH', str(tmp_path/'no-executables'))
    monkeypatch.setattr(campaign, 'run_study', lambda *args, **kwargs: pytest.fail('Unexpected solver'))
    destination = tmp_path/'without-git'
    monkeypatch.setattr(sys, 'argv', ['run_g2_campaign.py', '--out', str(destination), '--prepare-only'])
    campaign.main()
    data = json.loads((destination/'bounds.json').read_text())
    assert data['commit'] is None
    proof = data['code_provenance']
    assert proof['git_status'] == 'git_not_installed'
    assert proof['script_sha256'] == campaign.file_digest(Path(campaign.__file__))
    assert proof['worker_files_sha256']['mechanical.py'] == campaign.file_digest(
        Path(campaign.oxypanel.__file__).parent/'mechanical.py')
    assert len(data['checks']) == 10
    assert all(item['error'] is None for item in data['checks'])
    assert not (destination/'summary.json').exists()


def test_provenance_without_a_checkout_retains_imported_code_hashes(tmp_path, monkeypatch):
    monkeypatch.setattr(campaign, 'ROOT', tmp_path)
    proof = campaign.code_provenance()
    assert proof['commit'] is None
    assert proof['git_status'] in ('head_unavailable', 'git_not_installed')
    assert proof['worker_files_sha256']['mechanical_case.py'] == campaign.file_digest(
        Path(campaign.oxypanel.__file__).parent/'mechanical_case.py')
