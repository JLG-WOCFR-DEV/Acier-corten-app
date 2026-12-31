"""Roadmap A3 (D11): explicit arbitration of contradictory brief targets."""
from pathlib import Path
import pytest

from oxypanel import cutting_workflow, decision_sheet
from oxypanel.model import InputError

_VALID_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="200mm" viewBox="0 0 100 200">'
    '<path fill-rule="evenodd" d="M0 0H100V200H0Z M20 30H80V170H20Z"/>'
    '</svg>'
)

_SPEC = {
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
}


_MET = {'current': True, 'verdict': 'met', 'least_favourable': 0, 'situations': [{
    'name': 'Voisin debout', 'verdict': 'met', 'visible_fraction': 0.2, 'breakdown': {'through_gap': 0.0},
    'limit': {'sense': 'at_most', 'visible_percent': 30, 'tolerance_points': 0}}]}


def _arbitration(choice='explore_study', before_target=30.0, after_target=30.0):
    return {
        'schema_version': 1,
        'code': 'open_area_conflict',
        'choice': choice,
        'author': 'Jérôme',
        'reason': 'Conserver l’intention lumineuse du bambou pour étude.',
        'decided_utc': '2026-12-21T12:00:00Z',
        'before': {'target_percent': before_target, 'tolerance_points': 5.0, 'min_open_percent': 100.0 - before_target - 5.0},
        'after': {'target_percent': after_target, 'tolerance_points': 5.0, 'min_open_percent': 100.0 - after_target - 5.0},
        'unit': '%',
        'rule_reference': {
            'rule': 'open_area',
            'status': 'provisional',
            'max_open_percent': 50.0,
            'source': 'Repère provisoire par défaut (50 % d’ajour max)',
        },
        'scope_key': f'[100,200,3,"oxymax","laser",{after_target},5,50,"provisional","default"]',
    }


def test_validate_arbitration_fail_closed():
    valid = cutting_workflow.validate_arbitration(_arbitration())
    assert valid['author'] == 'Jérôme'
    assert valid['choice'] == 'explore_study'

    # Unknown key rejected fail-closed.
    bad = {**_arbitration(), 'extra': True}
    with pytest.raises(InputError):
        cutting_workflow.validate_arbitration(bad)

    # Empty author or reason rejected.
    with pytest.raises(InputError, match='Auteur'):
        cutting_workflow.validate_arbitration({**_arbitration(), 'author': '   '})
    with pytest.raises(InputError, match='Motif'):
        cutting_workflow.validate_arbitration({**_arbitration(), 'reason': ''})

    # Bad choice / bad date / bad unit rejected.
    with pytest.raises(InputError):
        cutting_workflow.validate_arbitration({**_arbitration(), 'choice': 'ignore'})
    with pytest.raises(InputError):
        cutting_workflow.validate_arbitration({**_arbitration(), 'decided_utc': 'not-a-date'})
    with pytest.raises(InputError):
        cutting_workflow.validate_arbitration({**_arbitration(), 'unit': 'mm'})


def test_arbitration_persists_in_brief_resumes_and_appears_in_decision_sheet(tmp_path):
    arb = _arbitration(choice='explore_study', before_target=30.0, after_target=30.0)
    snap = cutting_workflow.create_svg_draft(
        _VALID_SVG,
        _SPEC,
        'Bambou lumineux',
        root=tmp_path,
        description='Bambou lumineux',
        arbitration=arb,
    )
    root = Path(snap['path'])
    brief = cutting_workflow.load_project_brief(root)
    assert brief['arbitration']['choice'] == 'explore_study'
    assert brief['arbitration']['author'] == 'Jérôme'

    resumed = cutting_workflow.resume_workflow(root)
    assert resumed['arbitration'] == brief['arbitration']

    # Even with a valid current privacy measurement, explore_study keeps usage_fit at "review" (Étude).
    privacy = _MET
    sheet = decision_sheet.build_decision_sheet(snap, root=root, privacy_measurement=privacy)
    usage = next(q for q in sheet['questions'] if q['id'] == 'usage_fit')
    assert usage['status'] == 'review'
    assert 'Étude' in usage['summary']
    assert any('Jérôme' in line and 'dérogation' in line for line in usage['evidence'])


def test_adjust_target_and_legacy_project_without_arbitration(tmp_path):
    # Adjust target: recorded in evidence, does not block usage_fit from becoming ready.
    arb_adj = _arbitration(choice='adjust_target', before_target=30.0, after_target=55.0)
    snap_adj = cutting_workflow.create_svg_draft(
        _VALID_SVG,
        _SPEC,
        'Bambou ajusté',
        root=tmp_path / 'adj',
        description='Bambou ajusté',
        arbitration=arb_adj,
    )
    privacy = _MET
    sheet_adj = decision_sheet.build_decision_sheet(snap_adj, root=Path(snap_adj['path']), privacy_measurement=privacy)
    usage_adj = next(q for q in sheet_adj['questions'] if q['id'] == 'usage_fit')
    assert usage_adj['status'] == 'ready'
    assert any('cible ajustée' in line and '30 % → 55 %' in line for line in usage_adj['evidence'])

    # Old project without arbitration remains readable and receives no implicit agreement.
    snap_old = cutting_workflow.create_svg_draft(
        _VALID_SVG,
        _SPEC,
        'Ancien brief',
        root=tmp_path / 'old',
        description='Ancien brief',
    )
    old_root = Path(snap_old['path'])
    old_brief = cutting_workflow.load_project_brief(old_root)
    assert 'arbitration' not in old_brief
    resumed_old = cutting_workflow.resume_workflow(old_root)
    assert 'arbitration' not in resumed_old
