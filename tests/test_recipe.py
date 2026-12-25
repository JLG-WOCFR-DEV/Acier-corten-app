import pytest
from oxypanel import projects
from oxypanel.mechanical_case import digest, read_json
from oxypanel.model import InputError
from oxypanel import recipe


def triptych(tmp_path):
    source = tmp_path/'triptych.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 80"><path fill-rule="evenodd" d="M0 0H100V80H0Z M40 20H60V50H40Z M120 0H220V80H120Z M160 20H180V50H160Z M240 0H340V80H240Z M280 20H300V50H280Z"/></svg>')
    root = tmp_path/'project'
    projects.new_project(root, source, {'panel_width_mm':100,'panel_height_mm':80,'panels':3,'gap_mm':20,'thickness_mm':3})
    projects.analyze_project(root)
    return root


def test_old_project_has_no_recipe_until_adoption(tmp_path):
    root = triptych(tmp_path)
    opened = projects.snapshot(root)
    assert opened['recipe'] is None
    revisions = len(opened['project']['revisions'])
    adopted = recipe.adopt(root)
    assert adopted['recipe']['steps'][0]['type'] == 'import'
    assert adopted['recipe']['steps'][0]['status'] == 'ok'
    assert len(adopted['project']['revisions']) == revisions
    again = recipe.evaluate(root, adopted['recipe']['id'])
    assert again['steps'][0]['output_sha256'] == adopted['recipe']['steps'][0]['output_sha256']


def test_a_step_cannot_be_previewed_without_a_recipe(tmp_path):
    source = tmp_path/'source.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path fill-rule="evenodd" d="M0 0H100V200H0Z M40 20H60V50H40Z"/></svg>')
    projects.new_project(tmp_path/'project', source, {'panel_width_mm': 100, 'panel_height_mm': 200})
    with pytest.raises(InputError, match='Aucune recette adoptée'):
        recipe.select_preview(tmp_path/'project', 'step-import')


def test_failed_step_stays_visible_and_only_designated_output_is_applied(tmp_path):
    root = triptych(tmp_path)
    before = projects.snapshot(root)
    configuration = digest({'settings': before['project']['settings'], 'mechanical': before['project']['mechanical']})
    before['project']['history'].append({'id':'calculation-old','directory':'calculations/calculation-old','revision':before['project']['active_revision'],
        'panel':2,'solver':'aster','study':False,'created_utc':'2026-09-22T00:00:00+00:00','configuration_sha256':configuration,'execution_status':'completed'})
    projects.save(root, before['project'])
    recipe.adopt(root)
    first = recipe.add_step(root, 'remove_hole', 2, {'center':[50, 35]})
    removal = first['recipe']['steps'][1]['id']
    second = recipe.add_step(root, 'remove_hole', 2, {'center':[50, 35]})
    assert second['recipe']['steps'][2]['status'] == 'failed'
    assert second['recipe']['steps'][2]['reason']
    assert second['recipe']['output_ready'] is False
    with pytest.raises(InputError):
        recipe.apply_output(root)
    broken = recipe.update_step(root, removal, parameters={'center':[1, 1]})
    assert broken['recipe']['steps'][1]['status'] == 'failed'
    assert broken['recipe']['steps'][2]['status'] == 'blocked'
    fixed = recipe.update_step(root, removal, parameters={'center':[50, 35]})
    assert fixed['recipe']['steps'][1]['status'] == 'ok'
    preview = recipe.select_preview(root, removal)
    assert preview['changed_output'] is False
    assert preview['output_step_id'] == fixed['recipe']['output_step_id']
    assert '<svg' in preview['preview_svg']
    designated = recipe.designate_output(root, removal)
    assert designated['recipe']['output_step_id'] == removal
    assert designated['recipe']['output_ready'] is True
    applied = recipe.apply_output(root)
    assert [panel['metrics']['holes'] for panel in applied['panels']] == [1, 0, 1]
    assert applied['panels'][1]['dxf_roundtrip']['passed']
    assert applied['project']['settings']['thickness_mm'] == 3
    assert applied['runs'][0]['current'] is False
    assert applied['project']['revisions'][-1]['geometry_sha256'] == designated['recipe']['output_sha256']
    reopened = projects.snapshot(root)
    assert reopened['project']['revisions'][-1]['geometry_sha256'] == applied['project']['revisions'][-1]['geometry_sha256']


def test_recipe_undo_and_corrupt_file_keep_the_last_valid_version(tmp_path):
    root = triptych(tmp_path)
    adopted = recipe.adopt(root)
    recipe.add_step(root, 'thicken', 1, {'center':[20, 20], 'radius_mm':15, 'amount_mm':2})
    undone = recipe.undo(root, -1)
    assert len(undone['recipe']['steps']) == 1
    redone = recipe.undo(root, 1)
    assert len(redone['recipe']['steps']) == 2
    directory = root/'recipes'/adopted['recipe']['id']
    (directory/'recipe.json').write_text('{')
    recovered = recipe.public_summary(root)
    assert recovered['id'] == adopted['recipe']['id']
    assert recovered['status'] == 'unreadable'
    assert (directory/'recipe.json').read_text() == '{'
    restored = recipe.recover(root)
    assert len(restored['recipe']['steps']) == 1
    with pytest.raises(InputError, match='cycl'):
        recipe._edges([
            {'id':'a','type':'import','version':1,'depends_on':[]},
            {'id':'b','type':'bridge','version':1,'depends_on':['c']},
            {'id':'c','type':'bridge','version':1,'depends_on':['b']},
        ])


def test_import_without_parameters_is_explicit(tmp_path):
    root = triptych(tmp_path)
    recipe.adopt(root)
    with pytest.raises(InputError, match='import'):
        recipe.update_step(root, 'step-import', parameters={'ignored': True})


@pytest.mark.parametrize('suffix', ['.svg', '.dxf', '.png'])
def test_recipe_adopts_analyzed_geometry_for_every_import(suffix, tmp_path):
    from shapely import wkt
    from shapely.geometry import box
    from oxypanel.dxf import write_dxf
    from oxypanel.svg import write_svg
    from PIL import Image, ImageDraw
    source = tmp_path/('source'+suffix)
    geometry = box(0, 0, 100, 80).difference(box(40, 20, 60, 50))
    if suffix == '.svg':
        write_svg(source, geometry, 100, 80)
    elif suffix == '.dxf':
        write_dxf(source, geometry, 80)
    else:
        image = Image.new('RGB', (100, 80), 'black')
        ImageDraw.Draw(image).rectangle((40, 20, 60, 50), fill='white')
        image.save(source)
    root = tmp_path/'project'
    projects.new_project(root, source, {'panel_width_mm':100, 'panel_height_mm':80})
    before = projects.analyze_project(root)
    folder = root/before['project']['revisions'][-1]['directory']
    original = wkt.loads((folder/'panel-01.wkt').read_text())
    adopted = recipe.adopt(root)
    assert adopted['recipe']['output_ready'] is True
    directory = root/'recipes'/adopted['recipe']['id']
    stored = read_json(directory/'recipe.json')
    imported = recipe._evaluation_directory(directory, stored)/'steps'/'step-import'/'panel-01.wkt'
    assert wkt.loads(imported.read_text()).equals(original)
    applied = recipe.apply_output(root)
    restored = root/applied['project']['revisions'][-1]['directory']/'panel-01.wkt'
    assert wkt.loads(restored.read_text()).symmetric_difference(original).area < 1e-3
    assert applied['panels'][0]['dxf_roundtrip']['passed']


def test_reopen_keeps_geometry_and_readoption_is_explicit(tmp_path):
    from shapely import wkt
    root = triptych(tmp_path)
    original_source = (root/'sources'/'original.svg').read_bytes()
    adopted = recipe.adopt(root)
    applied = recipe.apply_output(root)
    folder = root/applied['project']['revisions'][-1]['directory']
    applied_geometry = (folder/'panel-01.wkt').read_text()
    reopened = projects.load(root)
    assert reopened[1]['revisions'][-1]['geometry_sha256'] == applied['project']['revisions'][-1]['geometry_sha256']
    assert (root/'sources'/'original.svg').read_bytes() == original_source
    assert reopened[1]['source_versions'][0]['sha256']
    config = reopened[1]
    revisions = len(config['revisions'])
    config['settings']['panel_width_mm'] = 120
    projects.configure(root, config['settings'], config['mechanical'], config['raster'])
    before = (root/'project.json').read_bytes()
    with pytest.raises(InputError, match='Dimensions'):
        recipe.apply_output(root)
    with pytest.raises(InputError, match='Rapport largeur/hauteur'):
        projects.analyze_project(root)
    assert (root/'project.json').read_bytes() == before
    assert len(projects.load(root)[1]['revisions']) == revisions
    compatible = projects.load(root)[1]
    compatible['settings']['panel_height_mm'] = 80 * (3 * 120 + 2 * 20) / 340
    projects.configure(root, compatible['settings'], compatible['mechanical'], compatible['raster'])
    projects.analyze_project(root)
    readopted = recipe.adopt(root)
    assert readopted['recipe']['id'] != adopted['recipe']['id']
    assert readopted['project']['settings']['panel_width_mm'] == 120
    stored = read_json(root/'recipes'/readopted['recipe']['id']/'recipe.json')
    assert stored['settings']['panel_width_mm'] == 120
    reread = wkt.loads((root/readopted['project']['revisions'][-1]['directory']/'panel-01.wkt').read_text())
    assert not reread.equals(wkt.loads(applied_geometry))


def test_recipe_refuses_dirty_adoption_and_silent_rescaling(tmp_path):
    root = triptych(tmp_path)
    adopted = recipe.adopt(root)
    config = adopted['project']
    config['settings']['panel_width_mm'] = 200
    projects.configure(root, config['settings'], config['mechanical'], config['raster'])
    with pytest.raises(InputError, match='Analyser'):
        recipe.adopt(root)
    before = (root/'project.json').read_bytes()
    with pytest.raises(InputError, match='Dimensions'):
        recipe.apply_output(root)
    assert (root/'project.json').read_bytes() == before


def test_failed_output_does_not_keep_a_previous_geometry_hash(tmp_path):
    root = triptych(tmp_path)
    recipe.adopt(root)
    valid = recipe.add_step(root, 'remove_hole', 2, {'center':[50, 35]})
    assert valid['recipe']['output_sha256']
    failed = recipe.update_step(root, valid['recipe']['output_step_id'], parameters={'center':[1, 1]})
    assert failed['recipe']['output_ready'] is False
    assert failed['recipe']['output_sha256'] is None


def _rounds(radius):
    return {'kind':'rounds','margin_mm':10,'pitch_mm':50,'orientation_deg':0,'radius_mm':radius,
            'columns':2,'rows':1,'gradient':{'enabled':False}}


def test_insertion_keeps_the_following_step_on_the_new_one(tmp_path):
    root = triptych(tmp_path)
    recipe.adopt(root)
    first = recipe.add_step(root, 'remove_hole', 1, {'center':[50, 35]})
    first_id = first['recipe']['steps'][1]['id']
    second = recipe.add_step(root, 'remove_hole', 3, {'center':[50, 35]})
    second_id = second['recipe']['steps'][2]['id']
    inserted = recipe.add_step(root, 'remove_hole', 2, {'center':[50, 35]}, first_id)
    steps = inserted['recipe']['steps']
    assert [step['id'] for step in steps] == ['step-import', first_id, steps[2]['id'], second_id]
    assert steps[2]['depends_on'] == [first_id]
    assert steps[3]['depends_on'] == [steps[2]['id']]
    assert inserted['recipe']['output_step_id'] == second_id
    assert all(step['status'] == 'ok' for step in steps)


def test_duplicate_gets_a_new_id_and_does_not_apply(tmp_path):
    root = triptych(tmp_path)
    adopted = recipe.adopt(root)
    added = recipe.add_step(root, 'pattern', 1, _rounds(6))
    source = (root/'sources'/'original.svg').read_bytes()
    revisions = len(adopted['project']['revisions'])
    pattern_id = added['recipe']['steps'][1]['id']
    copied = recipe.duplicate_step(root, pattern_id)
    steps = copied['recipe']['steps']
    assert steps[2]['id'] != pattern_id
    assert steps[2]['parameters']['radius_mm'] == 6
    assert steps[2]['depends_on'] == [pattern_id]
    assert (root/'sources'/'original.svg').read_bytes() == source
    assert len(copied['project']['revisions']) == revisions
    stored = read_json(root/'recipes'/adopted['recipe']['id']/'recipe.json')
    while len(stored['steps']) < 32:
        recipe.duplicate_step(root, stored['steps'][-1]['id'])
        stored = read_json(root/'recipes'/adopted['recipe']['id']/'recipe.json')
    with pytest.raises(InputError, match='maximum'):
        recipe.duplicate_step(root, stored['steps'][-1]['id'])


def test_invalid_draft_keeps_the_stored_step_and_the_applied_geometry(tmp_path):
    root = triptych(tmp_path)
    recipe.adopt(root)
    added = recipe.add_step(root, 'pattern', 1, _rounds(6))
    applied = recipe.apply_output(root)
    geometry = applied['project']['revisions'][-1]['geometry_sha256']
    step_id = added['recipe']['steps'][1]['id']
    before = (root/'recipes'/added['recipe']['id']/'recipe.json').read_bytes()
    with pytest.raises(InputError):
        recipe.update_step(root, step_id, parameters=_rounds('grand'))
    assert (root/'recipes'/added['recipe']['id']/'recipe.json').read_bytes() == before
    assert projects.snapshot(root)['project']['revisions'][-1]['geometry_sha256'] == geometry


def test_editing_an_old_pattern_can_fail_downstream_then_be_repaired(tmp_path):
    root = triptych(tmp_path)
    recipe.adopt(root)
    added = recipe.add_step(root, 'pattern', 1, _rounds(6))
    pattern_id = added['recipe']['steps'][1]['id']
    followed = recipe.add_step(root, 'remove_hole', 1, {'center':[50, 35]})
    assert followed['recipe']['steps'][2]['status'] == 'ok'
    broken = recipe.update_step(root, pattern_id, parameters=_rounds(16))
    assert broken['recipe']['steps'][1]['status'] == 'failed'
    assert broken['recipe']['steps'][2]['status'] == 'blocked'
    assert broken['recipe']['output_sha256'] is None
    repaired = recipe.update_step(root, pattern_id, parameters=_rounds(6))
    assert repaired['recipe']['steps'][1]['status'] == 'ok'
    assert repaired['recipe']['steps'][2]['status'] == 'ok'
    assert repaired['recipe']['output_sha256']
    applied = recipe.apply_output(root)
    assert applied['panels'][0]['dxf_roundtrip']['passed']
    definition_path = root/applied['project']['revisions'][-1]['recipe_definition']
    definition = read_json(definition_path)
    assert definition['steps'][1]['parameters']['radius_mm'] == 6
    assert definition['geometry_sha256'] == applied['project']['revisions'][-1]['geometry_sha256']
    recipe.update_step(root, pattern_id, parameters=_rounds(8))
    reopened = projects.snapshot(root)
    assert read_json(definition_path)['steps'][1]['parameters']['radius_mm'] == 6
    assert reopened['project']['revisions'][-1]['geometry_sha256'] == definition['geometry_sha256']
    assert reopened['project']['source_versions'][-1]['recipe_definition'] == applied['project']['source_versions'][-1]['recipe_definition']


def test_recipe_step_id_cannot_point_outside_the_step_directory():
    with pytest.raises(InputError, match='Identité'):
        recipe._edges([{'id':'../../sources','type':'import','version':1,'depends_on':[]}])
