from pathlib import Path
import json
import pytest

from oxypanel import cutting_workflow as workflow, drafts, projects
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import file_digest
from oxypanel.model import InputError

TREE = Path(__file__).parents[1]/'examples/laser-tree-brief.svg'
SPEC = dict(width_mm=200, height_mm=300, thickness_mm=3, bridge_mm=8, hole_mm=3,
            border_mm=20, tolerance_mm=.15, process='laser', material='Corten à confirmer',
            supplier='Oxymax (Bretagne)')


def svg(inner, width=200, height=300):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}mm" height="{height}mm" viewBox="0 0 {width} {height}">{inner}</svg>'


def test_tree_keeps_one_piece_and_check_does_not_publish_a_project(tmp_path, monkeypatch):
    monkeypatch.setattr(drafts, 'library_root', lambda: tmp_path/'untouched')
    result = dispatch(dict(operation='check_generated_svg', svg=TREE.read_text(), spec=SPEC))
    # The tree leaves 57.6 % of the plate open: only the open-area warning is raised.
    assert result['geometry_status'] == 'review_required'
    assert [f['code'] for f in result['findings']] == ['OPEN_AREA']
    assert result['metrics']['metal_components'] == 1
    assert result['metrics']['holes'] == 1
    assert result['manufacturing_status'] == 'not_evaluated_supplier_profile_unconfirmed'
    assert result['spec'] == SPEC
    assert not (tmp_path/'untouched').exists()
    assert '<title>' not in result['preview_svg']
    assert result['source_sha256'] == file_digest(TREE)


@pytest.mark.parametrize('inner,code', [
    ('<rect width="200" height="300" fill="black"/><rect x="20" y="20" width="160" height="260" fill="white"/><circle cx="100" cy="100" r="15" fill="black"/>','DISCONNECTED_METAL'),
    ('<rect width="200" height="300" fill="black"/><rect x="40" y="40" width="2" height="30" fill="white"/>','SMALL_CUTOUT'),
    ('<rect width="200" height="300" fill="black"/><rect x="5" y="30" width="20" height="50" fill="white"/>','CLOSE_CUTS'),
    ('<rect width="200" height="300" fill="black"/><rect x="15" y="30" width="20" height="50" fill="white"/>','BORDER_INTERRUPTED'),
])
def test_cutting_observations_include_measured_evidence(inner, code):
    result = workflow.check_svg(svg(inner), SPEC)
    row = next(f for f in result['findings'] if f['code'] == code)
    assert row['evidence']
    assert result['geometry_status'] in ('rejected', 'review_required')


@pytest.mark.parametrize('inner', [
    '<path fill="black" d="M10 10L50 10L20 40"/>',
    '<path fill="black" d="M10 10L60 60L10 60L60 10Z"/>',
    '<script>alert(1)</script>',
    '<image href="https://example.org/x.svg"/>',
    '<rect width="200" height="300" fill="#123456"/>',
    '<path fill="none" stroke="black" d="M0 0L100 100"/>',
])
def test_unsupported_svg_never_creates_a_library_project(tmp_path, inner):
    with pytest.raises(InputError):
        workflow.create_svg_draft(svg(inner), SPEC, 'Brief', root=tmp_path/'absent')
    assert not (tmp_path/'absent').exists()


@pytest.mark.parametrize('source', [
    '<svg',
    svg('<rect width="200" height="300" fill="black"/>').replace('width="200mm"','width="200px"'),
    svg('<rect width="200" height="300" fill="black"/>').replace('viewBox="0 0 200 300"','viewBox="0 0 20 30"'),
    '<!DOCTYPE svg [<!ENTITY x "test">]>'+svg('<title>&x;</title>'),
    'Voici votre SVG : '+TREE.read_text(),
    'x'*300001,
])
def test_wrong_dimensions_xml_and_conversation_are_refused(source):
    with pytest.raises(InputError):
        workflow.check_svg(source, SPEC)


@pytest.mark.parametrize('spec', [None, {}, {**SPEC,'bridge_mm':True}, {**SPEC,'hole_mm':0},
    {**SPEC,'width_mm':float('inf')}, {**SPEC,'border_mm':100}, {**SPEC,'tolerance_mm':3},
    {**SPEC,'extra':8}, {**SPEC,'process':[]}, {**SPEC,'supplier':''}])
def test_bad_brief_is_refused_before_any_write(tmp_path, spec):
    with pytest.raises(InputError):
        workflow.create_svg_draft(TREE.read_text(), spec, 'Brief', root=tmp_path/'absent')
    assert not (tmp_path/'absent').exists()


def test_fenced_svg_is_checked_without_guessing():
    assert [f['code'] for f in workflow.check_svg('```svg\n'+TREE.read_text()+'\n```', SPEC)['findings']] == ['OPEN_AREA']


def test_published_project_rechecks_source_and_keeps_brief(tmp_path, monkeypatch):
    monkeypatch.setattr(drafts, 'library_root', lambda: tmp_path)
    result = dispatch(dict(operation='create_generated_svg_draft', svg=TREE.read_text(), spec=SPEC, prompt='Arbre laser Oxymax'))
    path = Path(result['path'])
    assert projects.snapshot(path)['project'] == result['project']
    assert result['project']['dirty'] is False
    assert len(result['panels']) == 1 and result['runs'] == []
    assert result['panels'][0]['geometry_status'] == 'review_required'
    assert [f['code'] for f in result['panels'][0]['findings']] == ['OPEN_AREA']
    assert result['project']['settings']['ligament_alert_mm'] == SPEC['bridge_mm']
    assert (path/'sources/original.svg').read_bytes() == TREE.read_bytes()
    brief = json.loads((path/'cutting-brief.json').read_text())
    assert brief['prompt'] == 'Arbre laser Oxymax'
    assert brief['spec'] == SPEC
    assert brief['source_sha256'] == result['project']['source']['sha256']
    assert drafts.list_drafts(root=tmp_path)['drafts'][0]['state'] == 'ready'


def test_detached_metal_is_rechecked_before_publication(tmp_path):
    source = svg('<rect width="200" height="300" fill="black"/><rect x="20" y="20" width="160" height="260" fill="white"/><circle cx="100" cy="100" r="15" fill="black"/>')
    with pytest.raises(InputError, match='détaché'):
        workflow.create_svg_draft(source, SPEC, 'Brief', root=tmp_path/'absent')
    assert not (tmp_path/'absent').exists()


def test_border_requirement_remains_in_project_report_after_reanalysis(tmp_path):
    source = svg('<rect width="200" height="300" fill="black"/><rect x="15" y="30" width="20" height="50" fill="white"/>')
    result = workflow.create_svg_draft(source, SPEC, 'Brief', root=tmp_path)
    for snapshot in (result, projects.analyze_project(result['path'])):
        panel = snapshot['panels'][0]
        assert panel['geometry_status'] == 'review_required'
        assert any(f['code']=='BORDER_INTERRUPTED' for f in panel['findings'])
        assert 'BORDER_INTERRUPTED' in Path(panel['report_path']).read_text()
    root, project = projects.load(result['path'])
    revision, folder, report = projects.active(root, project)
    assert report['cutting_brief']['border_mm'] == 20
    assert report['cutting_brief']['supplier'] == 'Oxymax (Bretagne)'


def test_changed_settings_do_not_silently_reuse_the_old_brief(tmp_path):
    result = workflow.create_svg_draft(TREE.read_text(), SPEC, 'Brief', root=tmp_path)
    root, project = projects.load(result['path'])
    project['settings']['ligament_alert_mm'] = 10
    projects.configure(root, project['settings'], project['mechanical'], project['raster'])
    result = projects.analyze_project(root)
    assert any(f['code']=='BRIEF_SETTINGS_CHANGED' for f in result['panels'][0]['findings'])


def test_interrupted_publication_preserves_the_project(tmp_path, monkeypatch):
    def interrupted(*args):
        raise OSError('publication interrompue')
    monkeypatch.setattr(Path, 'rename', interrupted)
    with pytest.raises(InputError, match='Données conservées'):
        workflow.create_svg_draft(TREE.read_text(), SPEC, 'Brief', root=tmp_path)
    rows = drafts.list_drafts(root=tmp_path)['drafts']
    assert len(rows) == 1 and rows[0]['state'] == 'recoverable'
    assert projects.snapshot(rows[0]['path'])['panels'][0]['metrics']['metal_components'] == 1
