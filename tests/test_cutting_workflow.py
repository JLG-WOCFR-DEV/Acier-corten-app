from pathlib import Path
import json
import pytest
from oxypanel import conformance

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


def test_snapshot_gives_the_solid_reserves_of_a_readable_brief_only(tmp_path):
    spec = {**SPEC, 'protected_zones': [[2, 30, 14, 8]]}
    path = Path(workflow.create_svg_draft(TREE.read_text(), spec, 'Brief', root=tmp_path)['path'])
    assert projects.snapshot(path)['solid_reserves'] == {'border_mm': SPEC['border_mm'], 'zones': [[2, 30, 14, 8]]}
    brief = path/'cutting-brief.json'
    brief.write_text('{}')
    assert 'solid_reserves' not in projects.snapshot(path)
    brief.unlink()
    assert 'solid_reserves' not in projects.snapshot(path)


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


def test_image_prompt_import_keeps_original_brief_and_checks_vectorised_metal(tmp_path):
    from PIL import Image, ImageDraw
    source = tmp_path / "bambou.png"
    image = Image.new("L", (400, 600), color=0)
    ImageDraw.Draw(image).rectangle((80, 80, 319, 519), fill=255)
    image.save(source)
    mask = dict(spec=SPEC, description="Bambou", prompt="Dessiner du métal noir.", target=80, tolerance=3)
    root = tmp_path / "projet"
    created = workflow.create_mask_project(root, source, mask)
    assert created["project"]["raster"] == {"threshold": 128, "invert": False}
    assert (root / "sources/original.png").read_bytes() == source.read_bytes()
    brief = workflow.load_project_brief(root)
    assert brief["image_mask"]["original_sha256"] == file_digest(source)
    assert brief["source_sha256"] == file_digest(root / "sources/masque.svg")
    assert brief["image_mask"]["pixels"] == [400, 600]
    assert brief["spec"] == SPEC and brief["prompt"] == mask["prompt"]
    projects.analyze_project(root)
    _, project = projects.load(root)
    _, _, report = projects.active(root, project)
    panel = report["panels"][0]
    delta = next(f for f in panel["findings"] if f["code"] == "MASK_OCCLUSION")
    assert delta["evidence"]["metal_percent"] == pytest.approx(56, abs=1)
    assert not any(f["code"] == "BORDER_INTERRUPTED" for f in panel["findings"])
    bad = dict(mask, spec={**SPEC, "height_mm": 200})
    with pytest.raises(InputError, match="proportions"):
        workflow.create_mask_project(tmp_path / "autre", source, bad)
    assert not (tmp_path / "autre").exists()


def test_local_attachments_preserve_the_raw_vector_and_white_slots(tmp_path):
    from PIL import Image, ImageDraw
    from shapely.geometry import Point
    from oxypanel.geometry import polygons
    from oxypanel.svg import read_svg

    source = tmp_path / "feuille.png"
    image = Image.new("L", (400, 600), 255)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 399, 599), outline=0, width=22)
    draw.polygon([(18, 185), (180, 190), (220, 194), (180, 197), (18, 200)], fill=0)
    draw.polygon([(18, 204), (180, 201), (220, 198), (180, 210), (18, 220)], fill=0)
    draw.ellipse((85, 220, 95, 230), fill=0)
    image.resize((1600, 2400), Image.Resampling.NEAREST).save(source)
    spec = {**SPEC, 'width_mm': 400, 'height_mm': 600, 'bridge_mm': 3}
    root = tmp_path / "projet"
    mask = dict(spec=spec, description="Feuilles", prompt="Masque", target=40, tolerance=5, local_attachments=True)
    workflow.create_mask_project(root, source, mask)
    _, project = projects.load(root)
    assert project["source_cursor"] == 2
    raw, result = [read_svg(root / v["path"], 400, 600, .15) for v in project["source_versions"][1:]]
    assert len(polygons(result)) == 1
    assert not result.contains(Point(160, 200))
    assert result.intersection(Point(215, 194).buffer(4)).equals(raw.intersection(Point(215, 194).buffer(4)))
    # The brief keeps what the repair changed, and the user is told in plain words.
    from oxypanel.conformance import describe_repair
    repair = workflow.load_project_brief(root)["image_mask"]["repair"]
    assert repair["status"] == "applied" and repair["bridges_added"] >= 1
    assert repair["changed_area_percent"] > 0 and repair["max_deviation_mm"] > 0
    assert describe_repair(repair).startswith("Raccords locaux appliqués : cadre déjà présent, ")

    image.save(source)
    low_resolution = tmp_path / "photo"
    workflow.create_mask_project(low_resolution, source, mask)
    _, project = projects.load(low_resolution)
    assert project["source"]["path"] == "sources/masque-sans-poussieres.svg"
    assert all(v["path"] != "sources/masque-raccorde.svg" for v in project["source_versions"])
    refused = workflow.load_project_brief(low_resolution)["image_mask"]["repair"]
    assert refused["status"] == "photo_review_required"
    assert "non appliqués" in describe_repair(refused)
    projects.analyze_project(low_resolution)
    _, project = projects.load(low_resolution)
    _, _, report = projects.active(low_resolution, project)
    island = next(f for f in report["panels"][0]["findings"] if f["code"] == "DISCONNECTED_METAL")
    assert island["severity"] == "error"
    assert island["evidence"]["bridge_threshold_px"] == pytest.approx(3)


def test_floating_trace_specks_leave_at_import_as_their_own_undo_step(tmp_path):
    """The witness tree arrived with 66 islands of one to eleven pixels that no bridge could anchor."""
    from PIL import Image, ImageDraw
    from oxypanel import corrections
    from oxypanel.conformance import describe_specks
    from oxypanel.geometry import polygons
    from oxypanel.svg import read_svg

    source = tmp_path / "ramures.png"
    image = Image.new("L", (400, 600), 255)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 399, 599), outline=0, width=45)
    for x in (100, 150, 200):
        draw.rectangle((x, 300, x + 2, 302), fill=0)  # nine pixels each
    draw.rectangle((100, 400, 119, 419), fill=0)  # a real island stays, to be linked
    image.save(source)
    spec = {**SPEC, "protected_zones": [[150, 100, 0.5, 0.5]]}
    root = tmp_path / "projet"
    workflow.create_mask_project(root, source, dict(spec=spec, description="x", prompt="x", target=40, tolerance=5))
    _, project = projects.load(root)
    before, after = [read_svg(root / v["path"], 200, 300, .15) for v in project["source_versions"][-2:]]
    assert len(polygons(before)) == 6 and len(polygons(after)) == 3
    assert min(p.area for p in polygons(after)) == pytest.approx(0.25)  # metal the brief asks for, however small
    assert workflow.load_project_brief(root)["image_mask"]["specks_removed"] == 3
    assert describe_specks(3).startswith("3 poussières") and describe_specks(1).startswith("1 poussière ")
    corrections.history(root, -1)
    assert projects.load(root)[1]["source"]["path"] == project["source_versions"][-2]["path"]


def test_image_import_adds_only_nominal_frame_and_reserved_metal(tmp_path):
    from PIL import Image, ImageDraw
    from shapely.geometry import Point, box
    from oxypanel.svg import read_svg

    source = tmp_path / "bambou.png"
    image = Image.new("L", (400, 600), 255)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 399, 599), outline=0, width=12)
    draw.polygon([(10, 290), (108, 286), (238, 300), (108, 298), (10, 304)], fill=0)
    image.save(source)
    spec = {**SPEC, "protected_zones": [[12, 30, 18, 8], [130, 55, 7, 10]]}
    root = tmp_path / "projet"
    workflow.create_mask_project(root, source, dict(spec=spec, description="Bambou", prompt="Masque", target=40, tolerance=5))
    _, project = projects.load(root)
    assert [v["path"] for v in project["source_versions"]] == [
        "sources/original.png", "sources/masque.svg", "sources/masque-gabarit.svg", "sources/masque-sans-poussieres.svg",
    ]
    assert project["source"] == project["source_versions"][-1]
    assert (root / "sources/original.png").read_bytes() == source.read_bytes()
    raw = read_svg(root / "sources/masque.svg", 200, 300, .15)
    result = read_svg(root / "sources/masque-gabarit.svg", 200, 300, .15)
    frame = box(0, 0, 200, 300).difference(box(20, 20, 180, 280))
    nominal = frame.union(box(12, 30, 30, 38)).union(box(130, 55, 137, 65))
    assert nominal.difference(result).area < 1e-6
    assert raw.difference(result).area < 1e-6
    assert result.difference(raw.union(nominal)).area < 1e-6
    tip = Point(117, 150).buffer(4)
    assert raw.intersection(tip).area > 0
    assert result.intersection(tip).equals(raw.intersection(tip))
    brief = workflow.load_project_brief(root)
    assert brief["image_mask"]["required_metal"] == {
        "border_mm": 20, "protected_zone_count": 2, "added_area_mm2": pytest.approx(nominal.difference(raw).area),
    }

    projects.analyze_project(root)
    _, project = projects.load(root)
    _, _, report = projects.active(root, project)
    codes = {f["code"] for f in report["panels"][0]["findings"]}
    assert codes.isdisjoint({"BORDER_INTERRUPTED", "PROTECTED_ZONE_CUT"})
    assert "DISCONNECTED_METAL" in codes  # An interior reserve still needs a connection, handled as a design finding.


@pytest.mark.parametrize(
    "named,thickness,name,strength",
    [
        ("S355J2WP", 3, "S355J2WP", 355),
        # The standard stops at 12 mm for this grade: no yield strength is invented.
        ("S355J2WP", 15, "S355J2WP", None),
        ("Acier Corten — nuance à confirmer", 3, "S355J2W (nuance proposée par défaut, à confirmer avec Oxymax)", 355),
    ],
)
def test_the_grade_of_the_brief_is_the_one_calculated_with(tmp_path, named, thickness, name, strength):
    from PIL import Image, ImageDraw

    source = tmp_path / "motif.png"
    image = Image.new("RGB", (400, 400), "black")
    ImageDraw.Draw(image).rectangle((100, 100, 300, 300), fill="white")
    image.save(source)
    spec = {**conformance.default_spec(), "material": named, "thickness_mm": thickness}
    created = workflow.create_mask_project(
        tmp_path / "projet", source, dict(spec=spec, description="x", prompt="x", target=60, tolerance=25)
    )
    material = created["project"]["mechanical"]["material"]
    assert (material["name"], material["yield_strength_MPa"]) == (name, strength)
