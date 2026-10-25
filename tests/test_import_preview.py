from copy import deepcopy
import hashlib

from PIL import Image, ImageDraw
import pytest

from oxypanel import projects
from oxypanel.import_framing import set_framing
from oxypanel.import_preview import preview
from oxypanel.model import InputError


def tree(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}


@pytest.fixture
def project(tmp_path):
    source = tmp_path / 'motif.png'
    image = Image.new('RGB', (200, 100), 'black')
    ImageDraw.Draw(image).rectangle((10, 10, 39, 29), fill='white')
    image.save(source)
    root = tmp_path / 'project'
    snapshot = projects.new_project(root, source, {'panel_width_mm': 200, 'panel_height_mm': 100})
    return root, snapshot


def call(root, snapshot, *, panel=1, settings=None, raster=None):
    p = snapshot['project']
    return preview(root, p['updated_utc'], p['source']['sha256'], p['active_revision'],
                   settings or p['settings'], raster or p['raster'], panel)


def test_transient_without_revision_has_three_aligned_layers_and_leaves_no_project_files(project):
    root, snapshot = project
    before = tree(root)
    result = call(root, snapshot)
    assert result['purpose'] == 'transient_import_preview_not_revision' and result['persisted'] is False
    assert result['base_revision'] is None and not result['reused_geometry']
    assert result['units'] == 'mm' and result['panel'] == 1
    assert 'matrix(1.0 0 0 1.0 0.0 0.0)' in result['layers']['source_svg']
    assert 'data:image/png;base64,' in result['layers']['mask_svg']
    assert 'fill="none"' in result['layers']['contours_svg']
    assert result['cleanup']['after']['holes'] == 1
    assert 'svg_read' not in result
    assert tree(root) == before


def test_reuses_checked_revision_without_revectorizing(project, monkeypatch):
    root, _ = project
    current = projects.analyze_project(root)
    before = tree(root)
    monkeypatch.setattr('oxypanel.cli.process', lambda *a, **k: pytest.fail('analysis repeated'))
    result = call(root, current)
    assert result['reused_geometry'] and result['base_revision'] == current['project']['active_revision']
    assert tree(root) == before


def test_changed_draft_is_previewed_without_promoting_old_revision_or_saved_values(project):
    root, _ = project
    current = projects.analyze_project(root)
    before = tree(root)
    raster = {**current['project']['raster'], 'invert': True}
    result = call(root, current, raster=raster)
    assert not result['reused_geometry'] and result['raster'] == raster
    assert result['cleanup']['after']['area_mm2'] == pytest.approx(600)
    assert tree(root) == before


@pytest.mark.parametrize('panel', [1, 2, 3])
def test_framing_and_panel_intervals_have_the_same_coordinate_system(project, panel):
    root, current = project
    p = current['project']
    current = set_framing(root, p['updated_utc'], p['source']['sha256'],
                         {'mode': 'pad', 'position_x': .5, 'position_y': .5, 'zoom': 1, 'margin': .1},
                         {'panel_width_mm': 100, 'panel_height_mm': 100, 'panels': 3, 'gap_mm': 10})
    result = call(root, current, panel=panel)
    assert result['panel'] == panel and result['settings']['panels'] == 3
    # 200x100 fitted to 256x80 -> s=.8, centered at x=80,y=10.
    assert f'matrix(0.8 0 0 0.8 {80.0 - (panel-1)*110} 10.0)' in result['layers']['source_svg']
    assert f'matrix(0.8 0 0 0.8 {80.0 - (panel-1)*110} 10.0)' in result['layers']['mask_svg']


def test_profile_change_and_change_during_conversion_refuse_a_stale_request(project, monkeypatch):
    root, current = project
    settings = deepcopy(current['project']['settings'])
    settings['profile_name'] = 'Nouveau profil'
    updated = projects.configure(root, settings, current['project']['mechanical'], current['project']['raster'])
    with pytest.raises(InputError) as error:
        call(root, current)
    assert error.value.code == 'import_preview_conflict'
    import oxypanel.cli
    real = oxypanel.cli.process

    def change(*args, **kwargs):
        result = real(*args, **kwargs)
        settings['profile_name'] = 'Encore un profil'
        projects.configure(root, settings, updated['project']['mechanical'], updated['project']['raster'])
        return result

    monkeypatch.setattr(oxypanel.cli, 'process', change)
    with pytest.raises(InputError) as error:
        call(root, updated)
    assert error.value.code == 'import_preview_conflict'


def test_changed_binary_mask_is_not_reused(project):
    root, _ = project
    current = projects.analyze_project(root)
    _, folder, _ = projects.active(*projects.load(root))
    (folder / 'traced.binary.png').write_bytes(b'changed')
    with pytest.raises(InputError) as error:
        call(root, current)
    assert error.value.code == 'import_preview_conflict'


def test_changed_panel_svg_is_not_reused(project):
    root, _ = project
    current = projects.analyze_project(root)
    _, folder, _ = projects.active(*projects.load(root))
    (folder / 'panel-01.svg').write_text('<svg/>')
    with pytest.raises(InputError) as error:
        call(root, current)
    assert error.value.code == 'import_preview_conflict'


def test_svg_has_source_and_contours_without_inventing_a_mask(tmp_path):
    source = tmp_path / 'motif.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 10"><rect width="20" height="10"/></svg>')
    root = tmp_path / 'project'
    current = projects.new_project(root, source, {'panel_width_mm': 200, 'panel_height_mm': 100})
    result = call(root, current)
    assert result['layers']['mask_svg'] is None and result['cleanup'] is None
    assert 'fill="black"' in result['layers']['source_svg']
    assert result['svg_read'] == {'strokes_converted': 0, 'strokes_ignored': 0, 'symbols_resolved': 0}


@pytest.mark.parametrize('reused', [False, True])
@pytest.mark.parametrize('framed', [False, True])
def test_svg_read_counts_survive_framing_and_revision_reuse(tmp_path, monkeypatch, reused, framed):
    source = tmp_path / 'symbol.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 10">'
                      '<symbol id="s" viewBox="0 0 20 10"><rect width="20" height="10"/></symbol>'
                      '<use href="#s" width="20" height="10"/></svg>')
    root = tmp_path / 'project'
    current = projects.new_project(root, source, {'panel_width_mm': 200, 'panel_height_mm': 100})
    if framed:
        p = current['project']
        current = set_framing(root, p['updated_utc'], p['source']['sha256'],
                              {'mode': 'pad', 'position_x': .5, 'position_y': .5, 'zoom': 1, 'margin': .1},
                              {'panel_width_mm': 200, 'panel_height_mm': 100, 'panels': 1, 'gap_mm': 10})
    if reused:
        current = projects.analyze_project(root)
        monkeypatch.setattr('oxypanel.cli.read_svg', lambda *a, **k: pytest.fail('SVG read repeated'))
    before = tree(root)
    result = call(root, current)
    assert result['reused_geometry'] is reused
    assert result['svg_read'] == {'strokes_converted': 0, 'strokes_ignored': 0, 'symbols_resolved': 1}
    assert tree(root) == before


def test_output_quota_and_invalid_panel_never_create_a_revision(project, monkeypatch):
    root, current = project
    before = tree(root)
    with pytest.raises(InputError):
        call(root, current, panel=2)
    monkeypatch.setattr('oxypanel.import_preview.MAX_RESPONSE_BYTES', 100)
    with pytest.raises(InputError) as error:
        call(root, current)
    assert error.value.code == 'import_preview_limit' and tree(root) == before
