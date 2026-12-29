import pytest
from shapely.geometry import Point, box
from oxypanel import projects, recipe
from oxypanel.model import InputError, Settings
from oxypanel.patterns import PRIVACY_FRONDS, PRIVACY_LEAVES, PRIVACY_TRIPTYCH, REFERENCE_NOTE, WIND_STATEMENT, cut_pattern, privacy_panel


def solid(tmp_path, name='panel.svg', width=100, height=80, panels=1, gap=20):
    total = panels * width + (panels - 1) * gap
    parts = []
    for index in range(panels):
        x = index * (width + gap)
        parts.append(f'M{x} 0H{x+width}V{height}H{x}Z')
    source = tmp_path/name
    source.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {height}"><path fill-rule="evenodd" d="{" ".join(parts)}"/></svg>')
    root = tmp_path/f'project-{name}'
    projects.new_project(root, source, {'panel_width_mm':width,'panel_height_mm':height,'panels':panels,'gap_mm':gap,'thickness_mm':3,'ligament_alert_mm':8,'hole_alert_mm':3})
    projects.analyze_project(root)
    return root


def regular():
    return {'kind':'rounds','margin_mm':8,'pitch_mm':24,'orientation_deg':0,'radius_mm':4,'columns':3,'rows':2,'slot_length_mm':0,'gradient':{'enabled':False}}


def test_regular_grid_is_deterministic_and_stays_inside_the_border():
    settings = Settings(panel_width_mm=100, panel_height_mm=80, thickness_mm=3, ligament_alert_mm=8, hole_alert_mm=3)
    plate = box(0, 0, 100, 80)
    first, report = cut_pattern(plate, settings, regular())
    second, again = cut_pattern(plate, settings, regular())
    assert first.wkt == second.wkt
    assert report['generator_version'] == again['generator_version'] == 1
    assert report['confirmed_supplier_data'] is False
    assert report['rule'] == 'provisional_workshop'
    assert report['wind_statement'] == WIND_STATEMENT
    assert report['holes_after'] == 6
    assert report['open_area_percent_after'] > report['open_area_percent_before']
    assert report['mass_kg_after'] < report['mass_kg_before']
    assert report['minimum_gap_mm'] >= 8
    assert first.bounds == (0, 0, 100, 80)


def test_gradient_grows_along_x_and_a_tight_grid_is_rejected():
    settings = Settings(panel_width_mm=100, panel_height_mm=80, thickness_mm=3, ligament_alert_mm=8, hole_alert_mm=3)
    plate = box(0, 0, 100, 80)
    changed, report = cut_pattern(plate, settings, {**regular(), 'columns':3, 'rows':1, 'pitch_mm':28, 'gradient':{'enabled':True,'axis':'x','radius_min_mm':2,'radius_max_mm':6}})
    radii = [item['radius_mm'] for item in report['openings']]
    assert radii[0] < radii[-1]
    assert report['gradient_axis'] == 'x'
    assert changed.area < plate.area
    with pytest.raises(InputError, match='provisoire'):
        cut_pattern(plate, settings, {**regular(), 'pitch_mm':10, 'radius_mm':4})


def test_small_panel_protected_zone_and_resource_limit_are_explained():
    tiny = Settings(panel_width_mm=12, panel_height_mm=12, thickness_mm=3, ligament_alert_mm=8, hole_alert_mm=3, tolerance_mm=0.05)
    with pytest.raises(InputError, match='trop petit'):
        cut_pattern(box(0, 0, 12, 12), tiny, regular())
    settings = Settings(panel_width_mm=100, panel_height_mm=80, thickness_mm=3, ligament_alert_mm=8, hole_alert_mm=3)
    with pytest.raises(InputError, match='bordure protégée'):
        cut_pattern(box(0, 0, 100, 80), settings, {**regular(), 'columns':5, 'rows':5, 'pitch_mm':20, 'radius_mm':4})
    with pytest.raises(InputError, match='Limite de ressources'):
        cut_pattern(box(0, 0, 100, 80), settings, {**regular(), 'columns':12, 'rows':12})
    with pytest.raises(InputError, match='rayon minimal'):
        cut_pattern(box(0, 0, 100, 80), settings, {**regular(), 'gradient':{'enabled':True,'axis':'y','radius_min_mm':1,'radius_max_mm':4}})


def test_slots_orientation_and_existing_hole_are_respected():
    settings = Settings(panel_width_mm=100, panel_height_mm=80, thickness_mm=3, ligament_alert_mm=8, hole_alert_mm=3)
    plate = box(0, 0, 100, 80).difference(box(40, 30, 60, 50))
    with pytest.raises(InputError, match='déjà évidée'):
        cut_pattern(plate, settings, {**regular(), 'columns':1, 'rows':1, 'radius_mm':8})
    changed, report = cut_pattern(box(0, 0, 100, 80), settings, {'kind':'slots','margin_mm':10,'pitch_mm':30,'orientation_deg':90,'radius_mm':3,'slot_length_mm':10,'columns':2,'rows':1,'gradient':{'enabled':False}})
    assert report['parameters']['kind'] == 'slots'
    assert report['holes_after'] == 2
    assert changed.area < 100 * 80


def test_recipe_pattern_changes_one_panel_exports_dxf_and_does_not_touch_the_load(tmp_path):
    root = solid(tmp_path, 'triptych.svg', panels=3)
    before = projects.snapshot(root)
    pressure = before['project']['mechanical']['loads']['pressure_MPa']
    recipe.adopt(root)
    added = recipe.add_step(root, 'pattern', 2, {**regular(), 'columns':2, 'rows':2, 'pitch_mm':28})
    step = added['recipe']['steps'][1]
    assert step['status'] == 'ok'
    assert step['report']['wind_statement'] == WIND_STATEMENT
    assert step['report']['holes_after'] == 4
    applied = recipe.apply_output(root)
    assert [panel['metrics']['holes'] for panel in applied['panels']] == [0, 4, 0]
    assert applied['panels'][1]['dxf_roundtrip']['passed']
    assert applied['project']['mechanical']['loads']['pressure_MPa'] == pressure
    assert applied['project']['settings']['thickness_mm'] == 3
    again = recipe.evaluate(root, added['recipe']['id'])
    assert again['steps'][1]['output_sha256'] == step['output_sha256']


def test_privacy_foliage_matches_the_commercial_open_area_band():
    settings = Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=3, ligament_alert_mm=8, hole_alert_mm=3)
    plate = box(0, 0, 900, 1800)
    leaves, leaf_report = cut_pattern(plate, settings, PRIVACY_LEAVES)
    fronds, frond_report = cut_pattern(plate, settings, PRIVACY_FRONDS)
    assert leaf_report['holes_after'] > 80 and frond_report['holes_after'] > 80
    assert 25 <= leaf_report['open_area_percent_after'] <= 45
    assert 20 <= frond_report['open_area_percent_after'] <= 45
    assert leaf_report['reference_note'] == REFERENCE_NOTE
    assert leaf_report['wind_statement'] == WIND_STATEMENT
    assert leaf_report['confirmed_supplier_data'] is False
    assert len(polygons_of(leaves)) == 1 and len(polygons_of(fronds)) == 1
    assert leaves.covers(Point(2, 2)) and fronds.covers(Point(2, 2))
    assert leaf_report['minimum_gap_mm'] >= 8 and frond_report['minimum_gap_mm'] >= 8
    grown, grown_report = privacy_panel(PRIVACY_TRIPTYCH)
    widths = [item['width_mm'] for item in grown_report['openings']]
    assert widths[0] < widths[-1]
    assert 10 < grown_report['open_area_percent_after'] < leaf_report['open_area_percent_after']
    assert grown.wkt == privacy_panel(PRIVACY_TRIPTYCH)[0].wkt
    with pytest.raises(InputError, match='chevauchent|provisoire|bordure'):
        cut_pattern(plate, settings, {**PRIVACY_LEAVES, 'pitch_mm': 40, 'row_pitch_mm': 70})


def polygons_of(geometry):
    from oxypanel.geometry import polygons
    return polygons(geometry)


def test_foliage_example_survives_svg_and_dxf(tmp_path):
    from oxypanel.cli import process
    from oxypanel.svg import write_svg
    geometry, report = privacy_panel(PRIVACY_LEAVES)
    source = tmp_path/'leaves.svg'
    write_svg(source, geometry, 900, 1800)
    out = process(source, tmp_path/'out', Settings(panel_width_mm=900, panel_height_mm=1800), mesh=False)
    panel = out['panels'][0]
    assert panel['dxf_roundtrip']['passed']
    assert panel['metrics']['open_area_percent'] == pytest.approx(report['open_area_percent_after'], abs=0.05)
    assert panel['metrics']['metal_components'] == 1
    assert panel['geometry_status'] != 'rejected'


@pytest.mark.docker
def test_patterned_panel_has_its_own_calculix_result(tmp_path):
    root = solid(tmp_path, 'mechanical.svg')
    recipe.adopt(root)
    recipe.add_step(root, 'pattern', 1, {**regular(), 'columns':2, 'rows':1, 'pitch_mm':36, 'radius_mm':5})
    applied = recipe.apply_output(root)
    assert applied['panels'][0]['dxf_roundtrip']['passed']
    result = projects.calculate_project(root, 1, 'calculix', study=False)
    run = result['runs'][0]
    assert run['execution_status'] == 'completed'
    # The solver mass is that of the meshed contours, whose area may differ by 0.1 % at most (CONTOUR_DETAIL_V1).
    assert run['results']['mass_kg'] == pytest.approx(applied['panels'][0]['metrics']['mass_kg'], rel=1e-3)
    assert run['results']['mass_kg'] == pytest.approx(run['data']['mesh']['geometry_area_mm2'] * 3 * 7850e-9)
    assert run['results']['mass_kg'] < 100 * 80 * 3 * 7850 * 1e-9
