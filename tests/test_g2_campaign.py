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
