import json
from pathlib import Path

import pytest

from oxypanel.geometry import analyze
from oxypanel.model import InputError, Settings
from oxypanel.privacy_trials import (
    CATALOG_PATH, CLOSE, EXAMPLES, TIGHT, build, catalog_entries, load_catalog, open_trial, source_for,
)
from oxypanel.svg import read_svg

ROOT = Path(__file__).resolve().parents[1]


def test_catalog_matches_the_shipped_drawings_and_their_geometry_status():
    catalog = load_catalog()
    assert [row['id'] for row in catalog] == [row['id'] for row in catalog_entries()]
    assert CATALOG_PATH.name == 'catalog.json'
    assert CATALOG_PATH.parent == EXAMPLES.parent
    settings = Settings()
    for trial in catalog:
        path = EXAMPLES / trial['source']
        assert path.is_file()
        geometry = read_svg(path, trial['panelWidthMm'], trial['panelHeightMm'])
        panel = analyze(geometry, settings)
        assert panel['geometry_status'] == trial['expectedGeometry']
        assert panel['metrics']['metal_components'] == (2 if trial['id'] == 'island' else 1)


def test_close_screen_is_the_pattern_the_generator_refuses(tmp_path):
    from oxypanel.patterns import cut_pattern
    from shapely.geometry import box
    drawn = build()
    plate = box(0, 0, 900, 1800)
    with pytest.raises(InputError, match='provisoire'):
        cut_pattern(plate, Settings(), CLOSE)
    _accepted, tight_report = cut_pattern(plate, Settings(), TIGHT)
    close_gaps = [item['evidence']['measured_gap_mm'] for item in analyze(drawn['close'], Settings())['findings'] if item['code'] == 'CLOSE_CUTS']
    assert close_gaps and max(close_gaps) < 8
    assert tight_report['minimum_gap_mm'] >= 8
    assert drawn['reports']['sparse']['minimum_gap_mm'] > tight_report['minimum_gap_mm']
    assert drawn['reports']['leaves']['open_area_percent_after'] > drawn['reports']['sparse']['open_area_percent_after']


def test_opening_a_trial_copies_the_svg_into_a_new_project(tmp_path):
    trial, source = source_for('fronds')
    snapshot = open_trial(tmp_path / 'projet', 'fronds')
    copied = Path(snapshot['path']) / snapshot['project']['source']['path']
    assert copied.read_bytes() == source.read_bytes()
    assert snapshot['project']['settings']['panels'] == trial['panels']
    assert snapshot['project']['settings']['panel_width_mm'] == 900
    with pytest.raises(InputError, match='inconnu'):
        open_trial(tmp_path / 'autre', 'absent')


def test_frontend_catalog_is_the_file_the_menu_imports():
    canonical = json.loads(CATALOG_PATH.read_text(encoding='utf-8'))
    menu = [{**row, 'id': row['legacy']['id']} for row in canonical['entries'] if row.get('legacy', {}).get('kind') == 'trial']
    assert [row['id'] for row in menu] == [row['id'] for row in catalog_entries()]
    for row in menu:
        assert row['title'] and row['summary'] and row['lookFor']
        assert (EXAMPLES / row['source']).is_file()
