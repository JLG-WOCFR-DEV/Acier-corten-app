"""Fragile shapes, workshop-profile thresholds and analysis cost (audit of 2026-10-17, C1-C3, C5, C6)."""

import json
import random
import time

import pytest
import shapely
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from oxypanel import workshop_profile as workshop
from oxypanel.cutting_workflow import analyze_project_geometry, project_rules
from oxypanel.geometry import MAX_FINDINGS_PER_CODE, _close_cut_findings, _close_cuts, analysis_rules, analyze, rings_to_region
from oxypanel.model import InputError, Settings
from test_workshop_numeric import numeric
from test_workshop_profile import project as prepared_project

PLATE = box(0, 0, 900, 1800)
WINDOW = box(200, 200, 700, 1000)
SPEC = dict(width_mm=900, height_mm=1800, thickness_mm=3, bridge_mm=8, hole_mm=3, border_mm=20,
            tolerance_mm=.15, process='laser', material='Corten à confirmer', supplier='Atelier fictif')


def codes(result):
    return [f['code'] for f in result['findings']]


def only(result, code):
    rows = [f for f in result['findings'] if f['code'] == code]
    assert len(rows) == 1, codes(result)
    return rows[0]


FRAGILE = {
    # Metal finger 2 x 300 mm hanging in a large cutout.
    'finger': (PLATE.difference(WINDOW).union(box(449, 200, 451, 500)), 'THIN_METAL', box(449, 200, 451, 500)),
    # Pointed metal leaf thinner than the bridge rule over most of its length.
    'metal_spike': (PLATE.difference(WINDOW).union(Polygon([(440, 200), (460, 200), (450, 600)])), 'THIN_METAL',
                    Polygon([(440, 200), (460, 200), (450, 600)])),
    # Hourglass cutout with a 1 mm neck.
    'hourglass': (PLATE.difference(affinity.translate(
        Polygon([(0, 0), (40, 0), (20.5, 40), (40, 80), (0, 80), (19.5, 40)]), 400, 800)), 'CUTOUT_NECK',
        box(410, 830, 450, 850)),
    # Slender triangular cutout whose tip is thinner than the laser kerf.
    'tapered_triangle': (PLATE.difference(affinity.translate(Polygon([(0, 0), (200, 0), (0, 6)]), 300, 800)),
                         'CUTOUT_TIP', box(380, 800, 500, 806)),
}


@pytest.mark.parametrize('name', FRAGILE)
def test_fragile_shapes_are_no_longer_reported_as_checked(name):
    geometry, code, zone = FRAGILE[name]
    result = analyze(geometry, Settings())
    assert result['geometry_status'] == 'review_required'
    row = only(result, code)
    assert zone.buffer(1).contains(Point(row['position_mm']))
    # Unknown process: the strictest factor (plasma) may govern the demonstration value.
    assert row['evidence']['rule_source'] in ('default', 'thickness_factor')


def test_finger_is_measured_as_a_slender_cantilever():
    evidence = only(analyze(FRAGILE['finger'][0], Settings()), 'THIN_METAL')['evidence']
    assert evidence['length_mm'] == pytest.approx(300, abs=1)
    assert evidence['mean_width_mm'] == pytest.approx(2, abs=.1)
    assert evidence['slenderness'] > 100


def test_ordinary_corners_round_holes_and_wide_cutouts_stay_checked():
    holes = [Point(100 + 60 * x, 100 + 60 * y).buffer(20) for x in range(12) for y in range(25)]
    for geometry in (PLATE, PLATE.difference(WINDOW), PLATE.difference(unary_union(holes)),
                     PLATE.difference(Polygon([(300, 300), (600, 300), (450, 560)]))):
        assert analyze(geometry, Settings())['findings'] == []


def test_small_cutout_is_measured_by_its_inscribed_width_not_its_envelope():
    # A 50 mm wide but 2 mm thin slot, and a long 2 mm slot: both narrower than 3 mm everywhere.
    for hole in (box(400, 800, 450, 802), box(400, 800, 402, 1100)):
        row = only(analyze(PLATE.difference(hole), Settings()), 'SMALL_CUTOUT')
        assert row['evidence']['inscribed_width_mm'] == pytest.approx(2, abs=.05)


def test_dense_pattern_groups_its_close_cuts_in_one_zone():
    # Its timing (the audit measured 113 s with pairwise comparisons) is guarded alone by
    # test_performance_budgets.py::test_full_analysis_budget, not under a parallel run.
    holes = [Point(20 + 14.5 * x, 20 + 14.5 * y).buffer(5) for x in range(60) for y in range(50)]
    geometry = PLATE.difference(unary_union(holes))
    assert len(geometry.interiors) == 3000
    result = analyze(geometry, Settings())
    gaps = [f for f in result['findings'] if f['code'] == 'CLOSE_CUTS']
    # 59 x 50 horizontal + 60 x 49 vertical neighbours, all 4.5 mm apart, in one zone.
    assert len(gaps) == 1 and gaps[0]['evidence']['count'] == 59 * 50 + 60 * 49
    assert round(gaps[0]['evidence']['min_gap_mm'], 6) == round(gaps[0]['evidence']['max_gap_mm'], 6) == 4.5


def test_ring_classification_is_not_pairwise():
    rings = [list(Point(20 + 14.5 * x, 20 + 14.5 * y).buffer(5).exterior.coords)
             for x in range(60) for y in range(50)]
    started = time.perf_counter()
    region = rings_to_region([list(PLATE.exterior.coords)] + rings)
    assert time.perf_counter() - started < 20
    assert len(region.interiors) == 3000
    with pytest.raises(InputError, match='dupliqué'):
        rings_to_region([list(PLATE.exterior.coords)] + rings + rings[:1])
    with pytest.raises(InputError, match='croisés'):
        rings_to_region([list(PLATE.exterior.coords), list(box(-10, 10, 20, 20).exterior.coords)])


def test_thresholds_scale_with_thickness_and_process():
    # C3: the same 9 mm bridges pass at 1.5 mm but not at 10 mm of laser-cut steel.
    bridges = PLATE.difference(unary_union([box(100 + 21 * k, 100, 112 + 21 * k, 200) for k in range(20)]))
    laser = {'rules': {'process': {'measurement': {'process': 'laser_fibre'}, 'status': 'provisional'}}}
    thin = analyze(bridges, Settings(thickness_mm=1.5))
    thick = analyze(bridges, Settings(thickness_mm=10), analysis_rules(Settings(thickness_mm=10), workshop=laser))
    assert thin['rules']['bridges']['threshold_mm'] == 8
    rule = thick['rules']['bridges']
    assert (rule['threshold_mm'], rule['governing_term'], rule['source'], rule['absolute_mm']) == (10, 'thickness', 'thickness_factor', 8)
    assert (thick['rules']['process'], thick['rules']['process_source']) == ('laser_fibre', 'workshop_profile')
    # No declared process: the strictest factor (plasma, 2 × t) applies, not the laser floor.
    unknown = analysis_rules(Settings(thickness_mm=10))
    assert (unknown['process'], unknown['bridges']['threshold_mm'], unknown['holes']['threshold_mm']) == ('to_confirm', 20, 15)
    assert codes(thin).count('CLOSE_CUTS') == 0
    assert codes(thick).count('CLOSE_CUTS') == 19
    plasma = analysis_rules(Settings(thickness_mm=6), brief=dict(SPEC, thickness_mm=6, process='plasma'))
    assert (plasma['bridges']['threshold_mm'], plasma['holes']['threshold_mm']) == (12, 9)
    laser = analysis_rules(Settings(), brief=SPEC)
    assert laser['bridges']['source'] == laser['holes']['source'] == 'cutting_brief'


@pytest.fixture
def project(tmp_path):
    return prepared_project.__wrapped__(tmp_path)


def save_profile(project, change):
    profile = numeric()
    change(profile['rules'])
    workshop.save(project, workshop.load(project)['etag'], profile)


def test_workshop_measurements_drive_the_verdict(project):
    gap = PLATE.difference(unary_union([box(300, 300, 400, 400), box(410, 300, 500, 400)]))
    assert analyze_project_geometry(project, gap, Settings())['geometry_status'] == 'checked_in_supported_scope'

    def wider(rules):
        rules['bridges']['measurement'] = {'unit': 'mm', 'value': 12}
    save_profile(project, wider)
    result = analyze_project_geometry(project, gap, Settings())
    row = only(result, 'CLOSE_CUTS')
    assert row['evidence'] | {'measured_gap_mm': 10} == row['evidence']
    assert (row['evidence']['threshold_mm'], row['evidence']['rule_source'],
            row['evidence']['rule_status']) == (12, 'workshop_profile', 'provisional')
    assert result['rules']['holes']['source'] == 'workshop_profile'


def test_thickness_outside_the_profile_range_is_reported(project):
    save_profile(project, lambda rules: None)  # Fixture range: 2 to 6 mm.
    assert project_rules(project, Settings())['thicknesses']['maximum_mm'] == 6
    assert 'THICKNESS_OUTSIDE_PROFILE' not in codes(analyze_project_geometry(project, PLATE, Settings()))
    row = only(analyze_project_geometry(project, PLATE, Settings(thickness_mm=8)), 'THICKNESS_OUTSIDE_PROFILE')
    assert row['evidence'] == dict(thickness_mm=8, minimum_mm=2, maximum_mm=6,
                                   rule_source='workshop_profile', rule_status='provisional')


def test_a_confirmed_profile_stays_cited_when_the_thickness_factor_governs():
    # D4: confirmed 2 mm bridges on a 4 mm sheet: k × t = 4 mm governs, but the
    # profile is not relabelled as demonstration values.
    confirmed = {'rules': {**{key: {'measurement': {'unit': 'mm', 'value': 2}, 'status': 'confirmed'}
                              for key in ('bridges', 'holes', 'borders')},
                           'process': {'measurement': {'process': 'laser_fibre'}, 'status': 'confirmed'}}}
    rules = analysis_rules(Settings(thickness_mm=4), workshop=confirmed)
    assert (rules['bridges']['threshold_mm'], rules['bridges']['source']) == (4, 'thickness_factor')
    assert (rules['bridges']['absolute_source'], rules['bridges']['absolute_status']) == ('workshop_profile', 'confirmed')
    gap = PLATE.difference(unary_union([box(300, 300, 400, 400), box(403, 300, 500, 400)]))
    result = analyze(gap, Settings(thickness_mm=4), rules)
    assert "facteur d'épaisseur provisoire" in only(result, 'CLOSE_CUTS')['message']
    assert result['limitations'][0].startswith("Seuils du profil atelier confirmé ; facteurs d'épaisseur provisoires")
    thin = analyze(gap, Settings(thickness_mm=1.5), analysis_rules(Settings(thickness_mm=1.5), workshop=confirmed))
    assert thin['limitations'][0] == 'Seuils du profil atelier confirmé, sans accord de fabrication.'


def test_project_analysis_uses_and_cites_the_project_material(project):
    from oxypanel import projects
    state = projects.snapshot(project)['project']
    # A new project proposes S355J2W: its normative yield strength is cited as still to be confirmed.
    before = analyze_project_geometry(project, PLATE, Settings())['metrics']['flatness']
    assert (before['yield_source'], before['yield_MPa']) == ('project_material', 355)
    assert before['yield_source_text'].startswith(projects.DEFAULT_GRADE_NOTE)
    strength = dict(yield_strength_MPa=235.0, yield_strength_source='Certificat fictif 3.1, essai', yield_thickness_min_mm=2.0,
                    yield_thickness_max_mm=6.0)
    mechanical = {**state['mechanical'], 'material': {**state['mechanical']['material'], **strength}}
    projects.configure(project, state['settings'], mechanical, state['raster'])
    result = analyze_project_geometry(project, PLATE, Settings())
    assert result['rules']['material']['yield_strength_MPa'] == 235
    flat = result['metrics']['flatness']
    assert (flat['yield_source'], flat['yield_MPa'], flat['yield_source_text']) == (
        'project_material', 235, 'Certificat fictif 3.1, essai')


def grid(jitter=0.0, seed=1):
    """6 669 holes on a 15.2 mm pitch: 13 164 neighbouring pairs closer than the 8 mm bridge."""
    rng = random.Random(seed)
    holes = [Point(15 + i * 15.2 + rng.uniform(-jitter, jitter), 15 + j * 15.2 + rng.uniform(-jitter, jitter))
             .buffer(5 - rng.uniform(0, 3) * bool(jitter)) for i in range(57) for j in range(117)]
    return PLATE.difference(unary_union(holes))


def close_cuts(geometry, settings=Settings()):
    rules = analysis_rules(settings)
    gaps = _close_cuts(geometry, rules['bridges'], rules['borders'])
    return gaps, _close_cut_findings(gaps)


def test_a_dense_grid_gives_one_finding_per_zone_not_per_pair():
    # Audit D10: 13 164 CLOSE_CUTS for 6 669 holes, one per neighbouring pair.
    geometry = grid()
    assert len(geometry.interiors) == 6669
    gaps, findings = close_cuts(geometry)
    assert len(gaps) == 57 * 116 + 56 * 117
    assert len({tuple(round(v, 6) for v in gap[3]) for gap in gaps}) == len(gaps)  # no pair twice
    [zone] = findings
    assert zone['evidence']['count'] == len(gaps) and zone['message'].startswith('13164 écarts entre découpes')
    x0, y0, x1, y1 = zone['cluster_bounds_mm']
    assert x0 < 30 and y0 < 30 and x1 > 850 and y1 > 1750
    assert len(json.dumps(findings)) < 10_000


def test_scattered_zones_are_capped_with_a_summary():
    gaps, findings = close_cuts(grid(jitter=2))
    zones = [f for f in findings if f['code'] == 'CLOSE_CUTS']
    [more] = [f for f in findings if f['code'] == 'CLOSE_CUTS_MORE']
    assert len(zones) == MAX_FINDINGS_PER_CODE and findings[-1] is more
    # Every gap is counted once, and the tightest zones are the ones listed.
    assert sum(f['evidence'].get('count', 1) for f in zones) + more['evidence']['count'] == len(gaps)
    assert max(f['evidence']['measured_gap_mm'] for f in zones) <= more['evidence']['min_gap_mm']
    assert more['evidence']['zones'] > 0 and 'position_mm' not in more and len(more['cluster_bounds_mm']) == 4
    assert len(json.dumps(findings)) < 1_000_000


def test_isolated_gaps_keep_their_own_finding_and_the_outer_edge_stays_apart():
    far = PLATE.difference(unary_union([box(100, 100, 200, 200), box(205, 100, 300, 200),
                                        box(600, 1500, 700, 1600), box(705, 1500, 800, 1600)]))
    result = analyze(far, Settings())
    gaps = [f for f in result['findings'] if f['code'] == 'CLOSE_CUTS']
    assert len(gaps) == 2
    assert all('count' not in f['evidence'] and 'cluster_bounds_mm' not in f for f in gaps)
    assert gaps[0]['message'] == "Découpe proche d'un autre découpe : seuil de démonstration dépassé."
    # Three 8 mm slots 5 mm apart, the first 5 mm from the outer edge: one inter-cut zone, one edge gap.
    near = PLATE.difference(unary_union([box(5, 300, 13, 400), box(18, 300, 26, 400), box(31, 300, 39, 400)]))
    rows = [f for f in analyze(near, Settings())['findings'] if f['code'] == 'CLOSE_CUTS']
    assert len(rows) == 2
    zone = next(f for f in rows if 'count' in f['evidence'])
    assert zone['evidence']['count'] == 2 and zone['message'].startswith('2 écarts entre découpes')
    x0, _, x1, _ = zone['cluster_bounds_mm']
    assert (x0, x1) == pytest.approx((15.5, 28.5))
    edge = next(f for f in rows if 'count' not in f['evidence'])
    assert 'bord extérieur' in edge['message']


def test_lobes_are_counted_as_by_exact_distance():
    """The prepared count replaces one exact distance per zone and lobe; the threshold itself stays included."""
    from oxypanel.geometry import _touching

    lobes = [box(0, 0, 10, 10), box(13, 0, 20, 10), box(0, 30, 10, 40)]
    shapely.prepare(lobes)
    zone = box(10, 4, 11, 6)
    for reach in (0.0, 1.999999999999, 2.0, 2.000000000001, 24.0, 40.0):
        assert _touching(lobes, zone, reach) == sum(zone.distance(lobe) <= reach for lobe in lobes)
