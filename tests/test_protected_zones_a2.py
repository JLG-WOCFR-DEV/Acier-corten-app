"""Roadmap A2: every drawing mutation respects « Protéger le dessin » (fail-closed)."""
import json
import pytest
from shapely.geometry import box

from oxypanel import corrections, desktop_worker, projects, recipe
from oxypanel.model import InputError


def _panel_project(tmp_path):
    source = tmp_path / 'source.svg'
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200">'
        '<path fill-rule="evenodd" d="M0 0H100V200H0Z M40 50H60V150H40Z"/>'
        '</svg>'
    )
    root = tmp_path / 'project'
    projects.new_project(root, source, {'panel_width_mm': 100, 'panel_height_mm': 200})
    projects.analyze_project(root)
    return root


def _island_project(tmp_path):
    source = tmp_path / 'island.svg'
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200">'
        '<path fill-rule="evenodd" d="M0 0H100V200H0Z M20 40H80V160H20Z"/>'
        '<path d="M40 80H60V120H40Z"/>'
        '</svg>'
    )
    root = tmp_path / 'island_project'
    projects.new_project(root, source, {'panel_width_mm': 100, 'panel_height_mm': 200})
    projects.analyze_project(root)
    return root


def _jagged_project(tmp_path):
    source = tmp_path / 'jagged.svg'
    pts = ' '.join(f'{40 + (i % 2) * 0.08} {50 + i * 2}' for i in range(40))
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200">'
        f'<path fill-rule="evenodd" d="M0 0H100V200H0Z M{pts} L60 130 L60 50 Z"/>'
        '</svg>'
    )
    root = tmp_path / 'jagged_project'
    projects.new_project(root, source, {'panel_width_mm': 100, 'panel_height_mm': 200})
    projects.analyze_project(root)
    return root


def test_check_preserved_catches_submicron_slit_and_allows_outer_edge_contact():
    """Rattle-inspired contract: area <= 1e-6 slit inside a zone is still caught via contour/topology; edge contact passes."""
    before = box(0, 0, 100, 100)
    zone = box(40, 40, 60, 60)
    # A 1e-8 mm wide slit of length 5 mm inside the zone has area 5e-8 < 1e-6, yet adds 10 mm of cut contour.
    slit = box(50, 45, 50 + 1e-8, 50)
    after_slit = before.difference(slit)
    assert after_slit.symmetric_difference(before).intersection(zone).area < 1e-6
    with pytest.raises(InputError, match='zone de dessin protégée'):
        corrections.check_preserved(before, after_slit, zone, 'bridge')

    # Adding metal strictly outside the zone that touches its outer edge (x = 40) changes no 2D interior.
    before_with_hole = box(0, 0, 100, 100).difference(box(20, 40, 40, 60))
    after_touch = before_with_hole.union(box(20, 45, 40, 55))
    corrections.check_preserved(before_with_hole, after_touch, zone, 'bridge')


def test_zone_count_bounds_zero_sixteen_seventeen(tmp_path):
    root = _panel_project(tmp_path)
    params = {'start': [35, 100], 'end': [65, 100], 'width_mm': 8}
    # 0 zones
    empty = corrections.preview(root, 1, 'bridge', params, preserved_zones=[])
    assert 'preserved_zones' not in empty
    # 16 zones away from the bridge (y in [0, 32])
    sixteen = [[2, i * 2, 10, 1.5] for i in range(16)]
    ok = corrections.preview(root, 1, 'bridge', params, preserved_zones=sixteen)
    assert len(ok['preserved_zones']) == 16
    # 17 zones refused fail-closed
    seventeen = sixteen + [[20, 2, 10, 1.5]]
    with pytest.raises(InputError, match='16'):
        corrections.preview(root, 1, 'bridge', params, preserved_zones=seventeen)


def test_bridge_thicken_remove_hole_simplify_and_islands_respect_zones(tmp_path):
    root = _panel_project(tmp_path)
    original_sha = projects.snapshot(root)['project']['source']['sha256']
    center_zone = [[45, 95, 10, 10]]
    far_zone = [[5, 5, 10, 10]]

    # Bridge across the protected zone -> refused; outside -> allowed and records zones.
    bridge_params = {'start': [35, 100], 'end': [65, 100], 'width_mm': 8}
    with pytest.raises(InputError, match='zone de dessin protégée'):
        corrections.propose(root, 1, 'bridge', bridge_params, preserved_zones=center_zone)
    ok_bridge = corrections.propose(root, 1, 'bridge', bridge_params, preserved_zones=far_zone)
    assert ok_bridge['preserved_zones'] == far_zone

    # Bridge touching only the outer edge of the zone (bridge y in [96, 104], zone y in [104, 120]) -> allowed.
    edge_zone = [[45, 104, 10, 16]]
    ok_edge = corrections.preview(root, 1, 'bridge', bridge_params, preserved_zones=edge_zone)
    assert ok_edge['preserved_zones'] == edge_zone

    # Thicken touching protected zone -> refused.
    with pytest.raises(InputError, match='zone de dessin protégée'):
        corrections.propose(
            root,
            1,
            'thicken',
            {'center': [40, 100], 'radius_mm': 15, 'amount_mm': 2},
            preserved_zones=[[35, 95, 10, 10]],
        )

    # Remove hole touching protected zone -> refused.
    with pytest.raises(InputError, match='zone de dessin protégée'):
        corrections.propose(root, 1, 'remove_hole', {'center': [50, 100]}, preserved_zones=center_zone)

    # Simplify contours touching protected zone -> refused.
    jagged = _jagged_project(tmp_path)
    with pytest.raises(InputError, match='zone de dessin protégée'):
        corrections.propose(jagged, 1, 'simplify_contours', {'tolerance_mm': 0.1}, preserved_zones=[[38, 50, 10, 80]])

    # Suggest bridges (bridge_group) crossing protected zone -> refused.
    island_root = _island_project(tmp_path)
    with pytest.raises(InputError, match='zone de dessin protégée'):
        corrections.suggest_bridge(
            island_root, 1, all_islands=True, width_mm=8, preserved_zones=[[20, 40, 60, 120]]
        )

    assert projects.snapshot(root)['project']['source']['sha256'] == original_sha


def test_conflict_between_preserved_drawing_and_reserved_metal_is_refused(tmp_path):
    root = _panel_project(tmp_path)
    brief_path = root / 'cutting-brief.json'
    brief_path.write_text(
        json.dumps(
            {
                'schema_version': 1,
                'kind': 'CuttingBrief',
                'prompt': 'Panneau test avec réserve métallique',
                'spec': {
                    'width_mm': 100,
                    'height_mm': 200,
                    'thickness_mm': 3,
                    'bridge_mm': 3,
                    'hole_mm': 3,
                    'border_mm': 10,
                    'tolerance_mm': 0.5,
                    'process': 'laser',
                    'material': 'corten',
                    'supplier': 'oxymax',
                    'protected_zones': [[40, 50, 20, 20]],
                },
            }
        )
    )
    bridge_params = {'start': [35, 100], 'end': [65, 100], 'width_mm': 8}
    with pytest.raises(InputError, match='Conflit entre'):
        corrections.propose(root, 1, 'bridge', bridge_params, preserved_zones=[[42, 52, 10, 10]])
    # Even if a proposal already existed (prepared without zones), apply refuses the conflict fail-closed.
    proposal = corrections.propose(root, 1, 'bridge', bridge_params)
    with pytest.raises(InputError, match='Conflit entre'):
        corrections.apply(root, proposal['id'], preserved_zones=[[42, 52, 10, 10]])


def test_apply_rejects_proposal_if_zone_was_drawn_after_preparation(tmp_path):
    root = _panel_project(tmp_path)
    original_sha = projects.snapshot(root)['project']['source']['sha256']
    proposal = corrections.propose(root, 1, 'bridge', {'start': [35, 100], 'end': [65, 100], 'width_mm': 8})
    # Zone drawn after proposal preparation covers the bridge -> apply must refuse fail-closed.
    with pytest.raises(InputError, match='zone de dessin protégée'):
        corrections.apply(root, proposal['id'], preserved_zones=[[45, 95, 10, 10]])
    assert projects.snapshot(root)['project']['source']['sha256'] == original_sha
    # Zone outside the bridge -> apply succeeds.
    applied = corrections.apply(root, proposal['id'], preserved_zones=[[5, 5, 10, 10]])
    assert applied['panels'][0]['metrics']['holes'] == 2


def test_undo_redo_and_recipe_respect_protected_zones(tmp_path):
    root = _panel_project(tmp_path)
    proposal = corrections.propose(root, 1, 'bridge', {'start': [35, 100], 'end': [65, 100], 'width_mm': 8})
    applied = corrections.apply(root, proposal['id'])
    after_sha = applied['project']['source']['sha256']

    # Undo would remove the bridge inside [45, 95, 10, 10] -> refused, project untouched.
    with pytest.raises(InputError, match='zone protégée'):
        corrections.history(root, -1, panel=1, preserved_zones=[[45, 95, 10, 10]])
    assert projects.snapshot(root)['project']['source']['sha256'] == after_sha

    # Undo with a far zone -> allowed.
    undone = corrections.history(root, -1, panel=1, preserved_zones=[[5, 5, 10, 10]])
    assert undone['panels'][0]['metrics']['holes'] == 1

    # Redo with a zone over the bridge -> refused.
    with pytest.raises(InputError, match='zone protégée'):
        corrections.history(root, 1, panel=1, preserved_zones=[[45, 95, 10, 10]])
    assert projects.snapshot(root)['panels'][0]['metrics']['holes'] == 1

    # Recipe output modifying a protected zone -> refused via worker dispatch too.
    recipe.adopt(root)
    recipe.add_step(root, 'bridge', 1, {'start': [35, 100], 'end': [65, 100], 'width_mm': 8})
    with pytest.raises(InputError, match='zone de dessin protégée'):
        desktop_worker.dispatch(
            {'operation': 'apply_recipe', 'path': str(root), 'panel': 1, 'preserved_zones': [[45, 95, 10, 10]]}
        )
    assert projects.snapshot(root)['panels'][0]['metrics']['holes'] == 1

    # Recipe output leaving a far zone intact -> succeeds.
    applied_recipe = desktop_worker.dispatch(
        {'operation': 'apply_recipe', 'path': str(root), 'panel': 1, 'preserved_zones': [[5, 5, 10, 10]]}
    )
    assert applied_recipe['panels'][0]['metrics']['holes'] == 2
