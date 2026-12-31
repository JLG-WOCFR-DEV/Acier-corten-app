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
    # A new project proposes S355J2W at its thickness, still to be confirmed with Oxymax.
    assert project['mechanical']['material']['yield_strength_MPa'] == 355
    assert project['mechanical']['material']['yield_strength_source'].startswith(projects.DEFAULT_GRADE_NOTE)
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


def test_library_summaries_show_saved_variant_settings_without_calculating(tmp_path, monkeypatch):
    from oxypanel.project_variants import duplicate_project
    library = tmp_path/'library'
    original = drafts.create_draft('preset-rounds', root=library)
    variant = duplicate_project(original['path'], original['project']['updated_utc'], root=library)
    config = variant['project']
    config['settings']['thickness_mm'] = 1
    config['mechanical']['material']['E_MPa'] = 180000
    projects.configure(variant['path'], config['settings'], config['mechanical'], config['raster'])
    before = {str(p):p.read_bytes() for p in library.rglob('*') if p.is_file()}
    def forbidden(*args, **kwargs):
        pytest.fail('Listing projects must not read results or launch analyses')
    for name in ('snapshot', 'run_case', 'run_study', 'analyze_project'):
        monkeypatch.setattr(projects, name, forbidden)
    rows = {row['path']:row for row in drafts.list_drafts(root=library)['drafts']}
    a, b = rows[original['path']]['summary'], rows[variant['path']]['summary']
    assert a['settings']['thickness_mm'] == 3 and b['settings']['thickness_mm'] == 1
    assert a['material']['E_MPa'] == 210000 and b['material']['E_MPa'] == 180000
    assert a['origin_name'] is None and b['origin_name'] == original['project']['name']
    assert b['dirty'] and b['revision'] is None
    assert b['source_sha256'] == a['source_sha256']
    assert b['updated_utc'] == projects.load(variant['path'])[1]['updated_utc']
    assert {str(p):p.read_bytes() for p in library.rglob('*') if p.is_file()} == before
    # Do not present parameters from a project whose source failed validation.
    root = Path(variant['path'])
    (root/config['source']['path']).write_text('modified source')
    broken = next(row for row in drafts.list_drafts(root=library)['drafts'] if row['path'] == str(root))
    assert broken['state'] == 'incomplete' and 'summary' not in broken


def test_projects_saved_in_the_projects_folder_are_listed_with_the_library(tmp_path, monkeypatch):
    # Recette of 17 December 2026 (D22): imports are saved in Documents/Acier Corten, which the library
    # never read, so an imported project was missing from "Vos projets".
    library, folder = tmp_path / 'library', tmp_path / 'Acier Corten'
    copy = drafts.create_draft('preset-rounds', root=library)
    imported = drafts.create_draft('preset-rounds', root=folder)
    (folder / 'notes').mkdir()
    (folder / '.hidden').mkdir()
    (folder / 'readme.txt').write_text('pas un projet')
    listed = drafts.list_drafts(root=library, folders=[str(folder)])
    assert sorted(row['path'] for row in listed['drafts']) == sorted([copy['path'], imported['path']])
    assert all(row['state'] == 'ready' for row in listed['drafts'])
    assert listed['directory'] == str(library)
    # The library itself, a relative path or a missing folder add nothing and refuse nothing.
    for extra in ([str(library)], ['Acier Corten'], [str(tmp_path / 'absent')]):
        assert [row['path'] for row in drafts.list_drafts(root=library, folders=extra)['drafts']] == [copy['path']]
    assert [row['path'] for row in drafts.list_drafts(root=tmp_path / 'none', folders=[str(folder)])['drafts']] == [imported['path']]
    from oxypanel import desktop_worker
    monkeypatch.setattr(drafts, 'library_root', lambda: library)
    assert len(desktop_worker.dispatch({'operation': 'list_drafts', 'folders': [str(folder)]})['drafts']) == 2
    with pytest.raises(InputError, match='folders'):
        desktop_worker.dispatch({'operation': 'list_drafts', 'folders': 'Acier Corten'})


def test_library_reads_the_drawing_and_open_area_of_the_last_analysis(tmp_path, monkeypatch):
    from oxypanel import desktop_worker
    library = tmp_path/'library'
    created = drafts.create_draft('atelier-horizon', root=library)
    path = created['path']

    def row():
        return drafts.list_drafts(root=library)['drafts'][0]['summary']
    assert row()['catalog_id'] == 'atelier-horizon'
    # Not analysed yet: unknown, not zero.
    assert row()['open_area_percent'] is None
    assert drafts.project_drawing(path)['revision'] is None and drafts.project_drawing(path)['panels'] == []
    analysed = projects.analyze_project(path)
    before = {str(p): p.read_bytes() for p in library.rglob('*') if p.is_file()}
    for name in ('snapshot', 'run_case', 'run_study', 'analyze_project'):
        monkeypatch.setattr(projects, name, lambda *a, **k: pytest.fail('The library must not calculate'))
    from oxypanel.motif_catalog import find_entry
    assert row()['open_area_percent'] == pytest.approx(find_entry('atelier-horizon')['reference']['openAreaPercent'], abs=.1)
    drawing = desktop_worker.dispatch({'operation': 'project_drawing', 'path': path})
    assert drawing['current'] and drawing['revision'] == analysed['project']['active_revision']
    assert (drawing['panel_width_mm'], drawing['panel_height_mm']) == (900, 1800)
    folder = Path(path)/'revisions'/drawing['revision']
    assert drawing['panels'] == [(folder/f'panel-0{i}.svg').read_text() for i in (1, 2, 3)]
    assert {str(p): p.read_bytes() for p in library.rglob('*') if p.is_file()} == before
    # Settings changed since: the drawing stays, flagged as older, and its open area no longer stands.
    project = analysed['project']
    monkeypatch.undo()
    projects.configure(path, {**project['settings'], 'panel_width_mm': 800}, project['mechanical'], project['raster'])
    assert row()['open_area_percent'] is None
    assert not drafts.project_drawing(path)['current'] and drafts.project_drawing(path)['panel_width_mm'] == 900
    # A drawing changed on disk is refused; the project stays listed.
    (folder/'panel-02.svg').write_text('<svg/>')
    with pytest.raises(InputError, match='modifié'):
        drafts.project_drawing(path)
    assert drafts.list_drafts(root=library)['drafts'][0]['state'] == 'ready'
