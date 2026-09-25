from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
from oxypanel import drafts, projects
from oxypanel.model import InputError


def test_two_simultaneous_copies_are_independent_and_reopenable(tmp_path):
    with ThreadPoolExecutor(max_workers=2) as pool:
        copies = list(pool.map(lambda _: drafts.create_draft('preset-rounds', root=tmp_path), range(2)))
    assert copies[0]['path'] != copies[1]['path']
    for copy in copies:
        assert projects.snapshot(copy['path'])['project'] == copy['project']
        assert copy['project']['name'] == 'Trous ronds'
        assert not copy['panels'] and not copy['runs']
    assert len(drafts.list_drafts(root=tmp_path)['drafts']) == 2


def test_interrupted_publish_keeps_a_discoverable_valid_project(tmp_path, monkeypatch):
    real_rename = Path.rename
    def fail_publish(path, target):
        if path.name.startswith('.creating-'):
            raise OSError('interruption simulée')
        return real_rename(path, target)
    monkeypatch.setattr(Path, 'rename', fail_publish)
    with pytest.raises(InputError, match='Données conservées'):
        drafts.create_draft('preset-rounds', root=tmp_path)
    rows = drafts.list_drafts(root=tmp_path)['drafts']
    assert len(rows) == 1 and rows[0]['state'] == 'recoverable'
    assert projects.snapshot(rows[0]['path'])['project']['source']['catalog']['id'] == 'preset-rounds'


def test_bad_storage_and_partial_projects_are_explained(tmp_path):
    occupied = tmp_path / 'file'
    occupied.write_text('ne pas remplacer')
    with pytest.raises(InputError, match='Création du brouillon interrompue'):
        drafts.create_draft('preset-rounds', root=occupied)
    assert occupied.read_text() == 'ne pas remplacer'
    (tmp_path / '.creating-partial').mkdir()
    rows = drafts.list_drafts(root=tmp_path)['drafts']
    assert len(rows) == 1 and rows[0]['state'] == 'incomplete' and rows[0]['error']


def test_xdg_storage_is_absolute_and_unknown_motifs_create_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(drafts.sys, 'platform', 'linux')
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path))
    assert drafts.library_root() == tmp_path / 'acier-corten-app/projects'
    monkeypatch.setenv('XDG_DATA_HOME', 'relative')
    assert drafts.library_root().is_absolute()
    with pytest.raises(InputError):
        drafts.create_draft('absent', root=tmp_path / 'untouched')
    assert not (tmp_path / 'untouched').exists()


def test_gallery_choices_survive_worker_creation_and_reopening(tmp_path, monkeypatch):
    from oxypanel.desktop_worker import dispatch
    monkeypatch.setattr(drafts, 'library_root', lambda: tmp_path)
    copy = dispatch({'operation': 'create_motif_draft', 'motif': 'atelier-canopee',
                     'options': {'thickness_mm': 1.5, 'density_kg_m3': 8000}})
    project = projects.snapshot(copy['path'])['project']
    assert project['settings']['thickness_mm'] == 1.5
    assert project['settings']['density_kg_m3'] == 8000
    assert project['mechanical']['material']['density_kg_m3'] == 8000
    assert project['mechanical']['material']['yield_strength_MPa'] is None
    assert project['settings']['panels'] == 3
    assert not copy['panels'] and not copy['runs']
    assert project['source']['catalog']['id'] == 'atelier-canopee'


@pytest.mark.parametrize('options', [False, [], {}, {'thickness_mm': 1},
    {'thickness_mm': 1, 'density_kg_m3': 7850, 'extra': 1},
    {'thickness_mm': True, 'density_kg_m3': 7850},
    {'thickness_mm': 0, 'density_kg_m3': 7850},
    {'thickness_mm': 1, 'density_kg_m3': float('nan')},
    {'thickness_mm': 1, 'density_kg_m3': '7850'}])
def test_invalid_gallery_choices_create_no_files(tmp_path, options):
    destination = tmp_path / 'untouched'
    with pytest.raises(InputError):
        drafts.create_draft('atelier-canopee', root=destination, options=options)
    assert not destination.exists()
