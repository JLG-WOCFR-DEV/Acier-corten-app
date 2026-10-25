from pathlib import Path

import pytest
from shapely.geometry import box
from shapely.ops import unary_union

from oxypanel import projects, corrections
from oxypanel.import_candidates import prepare, apply
from oxypanel.model import InputError
from oxypanel.svg import write_svg


def candidate(root, snapshot, normalize=False, settings=None):
    p = snapshot['project']
    return prepare(root, p['updated_utc'], p['source']['sha256'], p['active_revision'],
                   settings or p['settings'], p['mechanical'], p['raster'], normalize)


def publish(root, snapshot, prepared):
    p = snapshot['project']
    return apply(root, prepared['id'], prepared['sha256'], p['updated_utc'], p['source']['sha256'], p['active_revision'])


@pytest.fixture
def project(tmp_path):
    source = tmp_path / 'source.svg'
    geometry = unary_union([box(0, 0, 100, 100), box(90, 45, 320, 55), box(102, 45, 108, 85),
                            box(106, 75, 170, 85), box(150, 65, 170, 85)])
    assert geometry.geom_type == 'Polygon'
    write_svg(source, geometry, 320, 100)
    root = tmp_path / 'project'
    current = projects.new_project(root, source, {'panel_width_mm': 100, 'panel_height_mm': 100, 'panels': 3, 'gap_mm': 10})
    return root, current


def test_connected_master_has_local_island_after_panel_separation_and_prepare_keeps_pointer(project):
    root, current = project
    before = (root / 'project.json').read_bytes()
    original = (root / current['project']['source']['path']).read_bytes()
    prepared = candidate(root, current)
    assert (root / 'project.json').read_bytes() == before
    assert not prepared['applied'] and prepared['persisted']
    assert len(prepared['after_panels']) == 3
    panels = prepared['after_panels']
    islands = [f for f in panels[1]['findings'] if f['code'] == 'DISCONNECTED_METAL']
    assert islands and all(0 <= f['position_mm'][0] <= 100 and 0 <= f['position_mm'][1] <= 100 for f in islands)
    assert panels[0]['metrics']['metal_components'] == panels[2]['metrics']['metal_components'] == 1
    applied = publish(root, current, prepared)
    assert applied['panels'][1]['findings'] == panels[1]['findings']
    assert applied['import_history_state'] == {'can_undo': True, 'can_redo': False}
    assert (root / current['project']['source']['path']).read_bytes() == original
    assert (root / 'import-candidates' / prepared['id'] / 'candidate.json').is_file()


def test_before_after_and_undo_redo_restore_the_exact_checked_revisions(project):
    root, initial = project
    current = projects.analyze_project(root)
    settings = {**current['project']['settings'], 'ligament_alert_mm': 4}
    prepared = candidate(root, current, settings=settings)
    assert len(prepared['before_panels']) == 3
    applied = publish(root, current, prepared)
    undone = corrections.history(root, -1)
    assert undone['project']['active_revision'] == current['project']['active_revision']
    assert undone['project']['settings'] == current['project']['settings']
    assert undone['panels'] == current['panels']
    assert undone['import_history_state']['can_redo']
    redone = corrections.history(root, 1)
    assert redone['project']['active_revision'] == applied['project']['active_revision']
    assert redone['panels'] == applied['panels']
    assert len(redone['project']['revisions']) == 2


@pytest.mark.parametrize('change', ['file', 'body', 'settings', 'recheck', 'copy', 'save'])
def test_failed_application_never_selects_a_partial_candidate(project, change, monkeypatch):
    root, current = project
    prepared = candidate(root, current)
    if change == 'settings':
        p = current['project']
        projects.configure(root, {**p['settings'], 'ligament_alert_mm': 4}, p['mechanical'], p['raster'])
    before = (root / 'project.json').read_bytes()
    folder = root / 'import-candidates' / prepared['id']
    if change == 'file':
        (folder / 'revision/panel-02.svg').write_text('<svg/>')
    elif change == 'body':
        (folder / 'candidate.json').write_text('{}')
    elif change == 'recheck':
        monkeypatch.setattr('oxypanel.geometry.analyze', lambda *a: {'geometry_status': 'future'})
    elif change == 'copy':
        monkeypatch.setattr('oxypanel.import_candidates.shutil.copytree', lambda *a: (_ for _ in ()).throw(OSError('copy failed')))
    elif change == 'save':
        monkeypatch.setattr('oxypanel.projects.save', lambda *a: (_ for _ in ()).throw(OSError('save failed')))
    with pytest.raises((InputError, OSError)):
        publish(root, current, prepared)
    assert (root / 'project.json').read_bytes() == before
    assert projects.snapshot(root)['project']['active_revision'] is None


def test_publication_rechecks_every_panel_without_vectorizing_again(project, monkeypatch):
    root, current = project
    prepared = candidate(root, current)
    import oxypanel.geometry
    real = oxypanel.geometry.analyze
    calls = []
    def counted(g, s, rules=None):
        calls.append(g.area)
        return real(g, s, rules)
    monkeypatch.setattr(oxypanel.geometry, 'analyze', counted)
    monkeypatch.setattr('oxypanel.cli.process', lambda *a, **k: pytest.fail('vectorization repeated'))
    publish(root, current, prepared)
    assert len(calls) == 3


def test_explicit_normalization_keeps_original_and_restores_unanalyzed_source(tmp_path):
    source = tmp_path / 'editor.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="20cm" height="10cm" viewBox="0 0 100 100"><defs><path id="unused" d="M0 0H1V1Z"/></defs><rect width="100" height="100"/></svg>')
    root = tmp_path / 'project'
    current = projects.new_project(root, source, {'panel_width_mm': 200, 'panel_height_mm': 100})
    with pytest.raises(InputError):
        candidate(root, current)
    prepared = candidate(root, current, normalize=True)
    assert prepared['normalization']['source_to_project_mm'] == [1, 0, 0, 1, 50, 0]
    assert prepared['after_panels'][0]['metrics']['metal_area_mm2'] == pytest.approx(10000)
    applied = publish(root, current, prepared)
    assert applied['project']['source']['sha256'] != current['project']['source']['sha256']
    assert Path(root / current['project']['source']['path']).read_bytes() == source.read_bytes()
    undone = corrections.history(root, -1)
    assert undone['project']['source'] == current['project']['source'] and undone['project']['dirty']
    assert undone['project']['active_revision'] is None
    redone = corrections.history(root, 1)
    assert redone['panels'] == applied['panels']
    assert len(redone['project']['source_versions']) == 2


# A 20 mm solid bar and a 10 mm black stroke 140 mm long with butt caps, on a 200 × 100 mm plate.
THICK_STROKE = ('<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="100mm" viewBox="0 0 200 100">'
                '<rect width="20" height="100"/>'
                '<line x1="40" y1="50" x2="180" y2="50" stroke="black" stroke-width="10"/></svg>')


@pytest.mark.parametrize('strokes,area,counts', [('metal', 3400, (1, 0)), ('ignore', 2000, (0, 1))])
def test_thick_strokes_are_converted_or_ignored_only_while_normalizing(tmp_path, strokes, area, counts):
    source = tmp_path / 'stroked.svg'
    source.write_text(THICK_STROKE)
    root = tmp_path / 'project'
    current = projects.new_project(root, source, {'panel_width_mm': 200, 'panel_height_mm': 100})
    p = current['project']
    args = (root, p['updated_utc'], p['source']['sha256'], p['active_revision'], p['settings'], p['mechanical'], p['raster'])
    with pytest.raises(InputError) as refused:
        prepare(*args, True)
    assert refused.value.code == 'svg_thick_stroke'
    with pytest.raises(InputError, match='normaliser'):
        prepare(*args, False, strokes)
    prepared = prepare(*args, True, strokes)
    assert prepared['normalization']['strokes'] == strokes
    read = prepared['normalization']['svg_read']
    assert (read['strokes_converted'], read['strokes_ignored']) == counts
    assert sum(panel['metrics']['metal_area_mm2'] for panel in prepared['after_panels']) == pytest.approx(area, rel=1e-6)
    # The normalized source holds surfaces only: it reads alike without any stroke choice.
    normalized = root / 'import-candidates' / prepared['id'] / (prepared['id'] + '.svg')
    assert 'stroke-width' not in normalized.read_text()


@pytest.mark.parametrize('width,height', [('200px', '100px'), ('200', '100'), ('100%', '50%'), ('', '')])
def test_ambiguous_svg_units_are_refused_without_candidate(tmp_path, width, height):
    source = tmp_path / 'ambiguous.svg'
    source.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 200 100"><rect width="200" height="100"/></svg>')
    root = tmp_path / 'project'
    current = projects.new_project(root, source, {'panel_width_mm': 200, 'panel_height_mm': 100})
    before = (root / 'project.json').read_bytes()
    with pytest.raises(InputError) as error:
        candidate(root, current, normalize=True)
    assert error.value.code == 'svg_normalization_units'
    assert (root / 'project.json').read_bytes() == before
    assert not list(root.glob('.import-stage-*')) and not (root / 'import-candidates').exists()


def test_cancelled_preparation_removes_staging_and_never_changes_pointer(project, monkeypatch):
    root, current = project
    before = (root / 'project.json').read_bytes()
    def cancelled(*args, **kwargs):
        raise KeyboardInterrupt()
    monkeypatch.setattr('oxypanel.cli.process', cancelled)
    with pytest.raises(KeyboardInterrupt):
        candidate(root, current)
    assert (root / 'project.json').read_bytes() == before
    assert not list(root.glob('.import-stage-*'))


def test_lost_post_save_reply_can_be_verified_without_publishing_twice(project, monkeypatch):
    root, current = project
    prepared = candidate(root, current)
    real = projects.save
    def uncertain(*args):
        real(*args)
        raise OSError('lost reply after replacement')
    monkeypatch.setattr(projects, 'save', uncertain)
    with pytest.raises(OSError):
        publish(root, current, prepared)
    verified = projects.snapshot(root)
    assert verified['project']['active_revision'] == prepared['revision']['id']
    assert len(verified['project']['revisions']) == 1
    assert verified['import_history_state']['can_undo']
    with pytest.raises(InputError):
        publish(root, current, prepared)
    assert len(projects.snapshot(root)['project']['revisions']) == 1


def test_published_candidate_and_reversible_states_survive_backup_restore(project, tmp_path):
    root, current = project
    prepared = candidate(root, current)
    applied = publish(root, current, prepared)
    from oxypanel import project_backup
    archive = tmp_path / 'project.zip'
    project_backup.backup_project(root, archive)
    restored = tmp_path / 'restored'
    project_backup.restore_project(archive, restored)
    reopened = projects.snapshot(restored)
    assert reopened['project']['active_revision'] == applied['project']['active_revision']
    assert reopened['import_history_state']['can_undo']
    undone = corrections.history(restored, -1)
    assert undone['project']['active_revision'] is None
    assert corrections.history(restored, 1)['project']['active_revision'] == applied['project']['active_revision']


def test_raster_candidate_applies_draft_and_undo_restores_previous_mask(tmp_path):
    from PIL import Image, ImageDraw
    source = tmp_path / 'image.png'
    image = Image.new('RGB', (200, 100), 'black')
    ImageDraw.Draw(image).rectangle((10, 10, 39, 29), fill='white')
    image.save(source)
    root = tmp_path / 'raster'
    current = projects.new_project(root, source, {'panel_width_mm': 200, 'panel_height_mm': 100})
    current = projects.analyze_project(root)
    p = current['project']
    raster = {**p['raster'], 'invert': True}
    prepared = prepare(root, p['updated_utc'], p['source']['sha256'], p['active_revision'], p['settings'], p['mechanical'], raster)
    assert projects.snapshot(root)['project']['raster'] == p['raster']
    applied = publish(root, current, prepared)
    assert applied['project']['source'] == p['source']
    assert applied['project']['raster']['invert']
    assert applied['panels'][0]['metrics']['metal_area_mm2'] == pytest.approx(600)
    assert corrections.history(root, -1)['panels'] == current['panels']
    assert corrections.history(root, 1)['panels'] == applied['panels']
