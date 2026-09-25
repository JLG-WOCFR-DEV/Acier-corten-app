import json
import subprocess
import sys

import pytest

from oxypanel import projects
from oxypanel.model import InputError
from oxypanel.motif_presets import EXAMPLES, load_catalog, open_preset, source_for


def test_a_default_preset_copies_the_shipped_drawing(tmp_path):
    opened = open_preset(tmp_path / 'projet', 'rounds')
    assert opened['project']['settings']['panel_width_mm'] == 900
    assert opened['project']['settings']['panels'] == 1
    assert opened['project']['source']['original_name'] == '02-round-holes.svg'
    triptych = open_preset(tmp_path / 'trois', 'triptych')
    assert triptych['project']['settings']['panels'] == 3
    analyzed = projects.analyze_project(tmp_path / 'projet')
    assert analyzed['panels'][0]['metrics']['holes'] > 0
    plain = projects.analyze_project(open_preset(tmp_path / 'plein', 'solid')['path'])
    assert plain['panels'][0]['metrics']['holes'] == 0


def test_every_shipped_preset_names_a_file_inside_examples():
    for preset, path in (source_for(row['id']) for row in load_catalog()):
        assert path.is_file()
        assert path.parent == EXAMPLES.resolve()
        assert preset['source'] == path.name


def test_an_unknown_preset_is_refused(tmp_path):
    with pytest.raises(InputError, match='inconnu'):
        open_preset(tmp_path / 'autre', '../private')


def test_a_boolean_panel_count_and_an_outside_link_are_refused(tmp_path):
    catalog = tmp_path / 'catalog.json'
    catalog.write_text(json.dumps([{'id': 'bad', 'source': 'a.svg', 'panels': True, 'panelWidthMm': 900, 'panelHeightMm': 1800}]))
    with pytest.raises(InputError, match='panneaux'):
        load_catalog(catalog)
    examples = tmp_path / 'examples'
    examples.mkdir()
    outside = tmp_path / 'secret.svg'
    outside.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    (examples / 'link.svg').symlink_to(outside)
    catalog.write_text(json.dumps([{'id': 'link', 'source': 'link.svg', 'panels': 1, 'panelWidthMm': 900, 'panelHeightMm': 1800}]))
    with pytest.raises(InputError, match='introuvable'):
        source_for('link', examples, catalog)


def test_worker_requires_a_preset_name():
    completed = subprocess.run(
        [sys.executable, '-m', 'oxypanel.desktop_worker'],
        input=json.dumps({'operation': 'new_project_from_preset', 'path': '/tmp/absent'}) + '\n',
        text=True, capture_output=True, check=False)
    assert completed.returncode == 2
    event = json.loads(completed.stdout.strip().splitlines()[-1])
    assert event['event'] == 'error'
    assert event['data']['code'] == 'schema'
    assert 'preset' in event['data']['message']
