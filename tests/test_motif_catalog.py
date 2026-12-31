from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from oxypanel.motif_catalog import CATALOG_PATH, SOURCES, open_motif, read_catalog, validate_catalog
from oxypanel.model import InputError
from oxypanel.projects import load


@pytest.fixture
def catalog():
    return json.loads(CATALOG_PATH.read_text(encoding='utf-8'))


@pytest.mark.parametrize('key,value', [
    ('panelWidthMm', float('nan')), ('panelHeightMm', float('inf')),
    ('panelWidthMm', True), ('panels', True), ('panels', 1.5), ('version', False),
    ('version', 0), ('source', '../secret.svg'), ('source', 'a\\secret.svg'),
    ('thumbnail', '/secret.svg'), ('thumbnail', 'drawing.dxf'),
    ('polarity', 'filled_is_void'), ('sourceSha256', 'broken'),
    ('provenance', None), ('category', 'bestseller'),
])
def test_incoherent_metadata_is_refused_before_any_project_is_created(catalog, key, value):
    catalog['entries'][0][key] = value
    with pytest.raises(InputError):
        validate_catalog(catalog)


def test_missing_future_and_duplicate_entries_are_refused(catalog):
    bad = deepcopy(catalog)
    del bad['entries'][0]['sourceSha256']
    with pytest.raises(InputError):
        validate_catalog(bad)
    bad = deepcopy(catalog)
    bad['schemaVersion'] = 2
    with pytest.raises(InputError):
        validate_catalog(bad)
    bad = deepcopy(catalog)
    bad['entries'].append(deepcopy(bad['entries'][0]))
    with pytest.raises(InputError, match='dupliqué'):
        validate_catalog(bad)
    bad['entries'][-1] = deepcopy(next(x for x in bad['entries'] if 'legacy' in x))
    bad['entries'][-1]['id'] = 'another-id'
    with pytest.raises(InputError, match='alias'):
        validate_catalog(bad)


def test_missing_changed_or_escaped_assets_are_refused(catalog, tmp_path):
    catalog['entries'] = [catalog['entries'][0]]
    path = tmp_path/'catalog.json'
    path.write_text(json.dumps(catalog))
    sources = tmp_path/'sources'
    sources.mkdir()
    entry = catalog['entries'][0]
    with pytest.raises(InputError, match='introuvable'):
        read_catalog(path, sources)
    target = sources/entry['source']
    shutil.copyfile(SOURCES/entry['source'], target)
    assert read_catalog(path, sources)['entries'][0]['id'] == entry['id']
    target.write_text('<svg/>')
    with pytest.raises(InputError, match='empreinte'):
        read_catalog(path, sources)
    target.unlink()
    outside = tmp_path/'outside.svg'
    shutil.copyfile(SOURCES/entry['source'], outside)
    target.symlink_to(outside)
    with pytest.raises(InputError, match='hors de la bibliothèque'):
        read_catalog(path, sources)


def test_every_example_creates_an_independent_project_with_catalog_provenance(tmp_path):
    for entry in read_catalog()['entries']:
        snapshot = open_motif(tmp_path/entry['id'], entry['id'])
        project = snapshot['project']
        assert not project['revisions']
        assert not snapshot['runs']
        assert project['source']['sha256'] == entry['sourceSha256']
        assert project['source']['catalog']['id'] == entry['id']
        assert project['source']['catalog']['version'] == entry['version']
        root, reopened = load(snapshot['path'])
        assert reopened['source']['catalog']['polarity'] == 'filled_is_metal'
        assert (root/project['source']['path']).read_bytes() == (SOURCES/entry['source']).read_bytes()
    assert len({x['id'] for x in read_catalog()['entries']}) == 38


def test_catalog_origin_cannot_claim_a_different_source(tmp_path):
    snapshot = open_motif(tmp_path/'project', 'preset-solid')
    path = Path(snapshot['path'])/'project.json'
    value = json.loads(path.read_text())
    value['source']['catalog']['sourceSha256'] = '0'*64
    path.write_text(json.dumps(value))
    with pytest.raises(InputError, match='Provenance'):
        load(path.parent)


def test_worker_catalog_is_shared_with_the_packaged_metadata():
    completed = subprocess.run([sys.executable, '-m', 'oxypanel.desktop_worker'],
                               input=json.dumps({'operation': 'motif_catalog'})+'\n',
                               capture_output=True, text=True, check=True)
    payload = json.loads(completed.stdout.splitlines()[-1])
    assert payload['event'] == 'result'
    assert payload['data'] == read_catalog()


def test_project_preview_identifies_each_analysed_piece(tmp_path):
    from oxypanel.projects import analyze_project
    from oxypanel.mechanical_case import file_digest

    root = tmp_path / 'triptych'
    open_motif(root, 'preset-triptych')
    snapshot = analyze_project(root)
    folder = root / snapshot['project']['revisions'][-1]['directory']
    assert [p['geometry_sha256'] for p in snapshot['panels']] == [
        file_digest(folder / f'panel-{i:02d}.wkt') for i in range(1, 4)
    ]
