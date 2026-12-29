"""The panel must be in one piece and held before any solver runs."""
import json

import pytest
from shapely.geometry import box

from oxypanel import mechanical_decks
from oxypanel.failure_diagnostics import MechanicalFailure
from oxypanel.mechanical import run_case
from oxypanel.mechanical_case import Loads, MechanicalCase, write_json
from oxypanel.mechanical_decks import check_restraint, constraint_rows

NODES = {1: [0, 0, 0], 2: [900, 0, 0], 3: [900, 1800, 0], 4: [0, 1800, 0], 5: [450, 900, 0]}
TRIANGLES = [[1, 2, 5], [2, 3, 5], [3, 4, 5], [4, 1, 5]]
GROUPS = {'exterior': [1, 2, 3, 4], 'bottom': [1, 2], 'cutouts': []}
ALL = (1, 2, 3, 4, 5, 6)


def refused(nodes, triangles, constraints):
    with pytest.raises(MechanicalFailure) as caught:
        check_restraint(nodes, triangles, constraints)
    return caught.value.diagnostic['code']


@pytest.mark.parametrize('support', ['clamped_bottom', 'clamped_perimeter', 'simply_supported_perimeter'])
def test_every_proposed_support_holds_the_panel(support):
    case = MechanicalCase('t', 't.wkt', 900, 1800, 3, support, Loads(1e-5))
    check_restraint(NODES, TRIANGLES, constraint_rows(case, NODES, GROUPS))


@pytest.mark.parametrize('constraints', [
    {1: (1, 2, 3), 2: (1, 2, 3)},                    # hinge along the bottom edge
    {n: (3, 4, 5) for n in (1, 2, 3, 4)},            # free to slide in its plane
    {1: (1, 2, 3), 2: (3,), 3: (3,), 4: (3,)},       # free to turn in its plane
    {1: (3,), 2: (3,)}, {5: (1, 2, 3)},
])
def test_a_panel_free_to_move_is_refused(constraints):
    assert refused(NODES, TRIANGLES, constraints) == 'supports_insufficient'


def test_pieces_are_refused_even_when_they_touch_at_a_point():
    held = {n: ALL for n in (1, 2)}
    assert refused(NODES, [TRIANGLES[0], TRIANGLES[2]], held) == 'panel_in_pieces'
    assert refused({**NODES, 6: [2000, 0, 0]}, TRIANGLES, held) == 'panel_in_pieces'


@pytest.mark.parametrize('solver', ['aster', 'calculix'])
def test_the_application_stops_before_the_solver(tmp_path, monkeypatch, solver):
    monkeypatch.setattr(mechanical_decks, 'constraint_rows', lambda case, nodes, groups, *a: {n: (1, 2, 3) for n in groups['bottom']})
    monkeypatch.setattr('oxypanel.mechanical.execute', lambda *a, **k: pytest.fail('solver started'))
    (tmp_path/'p.wkt').write_text(box(0, 0, 100, 200).wkt)
    write_json(tmp_path/'case.json', MechanicalCase('t', 'p.wkt', 100, 200, 3, 'clamped_bottom', Loads(1e-5)).to_dict())
    run = run_case(tmp_path/'case.json', solver, tmp_path/'out')
    assert run['execution_status'] == 'failed' and run['numerical_status'] == 'insufficient'
    assert run['failure_diagnostic']['code'] == 'supports_insufficient'
    assert json.loads((tmp_path/'out/run.json').read_text())['reason'] == 'Les appuis laissent le panneau bouger d’un bloc.'
