"""Pressure coefficient on the gross panel area: solid wall (cp_net) at 80 % metal and above,
plane lattice (2.0 × solidity, EN 1991-1-4 §7.4.3 and §7.11) below when that is lower."""

import pytest
from shapely.geometry import Point, box
from shapely.ops import unary_union

from oxypanel.flatness import LATTICE_FORCE_COEFFICIENT, SOLID_WALL_SOLIDITY, flatness, pressure_coefficient
from oxypanel.model import Settings
from oxypanel.site_conditions import default_site

PLATE = box(0, 0, 900, 1800)


@pytest.mark.parametrize(("cp_net", "solidity", "expected"), [
    (1.3, SOLID_WALL_SOLIDITY, (1.3, "solid_wall")),
    (2.0, 0.79, (pytest.approx(1.58), "porous_lattice")),
    (1.3, 0.3, (pytest.approx(0.6), "porous_lattice")),
    (0.5, 0.3, (0.5, "solid_wall")),  # a declared cp_net below 2φ is kept
    (1.3, 0.0, (0.0, "porous_lattice")),
])
def test_rule_and_value(cp_net, solidity, expected):
    assert pressure_coefficient(cp_net, solidity) == expected


@pytest.mark.parametrize("cp_net", [0.5, 1.0, 1.3, 2.0, 4.0])
def test_the_coefficient_never_exceeds_cp_net_and_never_falls_with_more_metal(cp_net):
    values = [pressure_coefficient(cp_net, s / 100)[0] for s in range(0, 101)]
    assert all(v <= cp_net + 1e-12 for v in values)
    assert all(b >= a - 1e-12 for a, b in zip(values, values[1:]))


def test_the_lattice_factor_is_the_documented_provisional_value():
    assert (LATTICE_FORCE_COEFFICIENT, SOLID_WALL_SOLIDITY) == (2.0, 0.8)


def perforated(radius):
    holes = unary_union([Point(x, y).buffer(radius) for x in range(75, 900, 75) for y in range(75, 1800, 75)])
    return PLATE.difference(holes)


def test_a_more_open_panel_gets_a_lower_design_pressure():
    dense, _ = flatness(perforated(10), Settings())
    open_, _ = flatness(perforated(32), Settings())
    assert dense["pressure_coefficient_rule"] == "solid_wall"
    assert open_["pressure_coefficient_rule"] == "porous_lattice"
    assert open_["solidity"] < SOLID_WALL_SOLIDITY <= dense["solidity"]
    assert open_["design_pressure_kN_m2"] < dense["design_pressure_kN_m2"]
    assert open_["design_pressure_kN_m2"] == pytest.approx(0.6 * 2.0 * open_["solidity"] * 1.5)


def test_bracket_force_follows_the_reduced_design_pressure():
    site = {**default_site(), "supports": "posts_with_brackets", "brackets_per_edge": 3}
    solid, _ = flatness(PLATE, Settings(), site=site)
    open_, _ = flatness(perforated(32), Settings(), site=site)
    gross = 900 * 1800 * 1e-3
    assert solid["bracket_force_N"] == pytest.approx(0.6 * 1.3 * 1.5 * gross / 6)
    assert open_["bracket_force_N"] == pytest.approx(open_["design_pressure_kN_m2"] * gross / 6)
    assert open_["bracket_force_N"] < solid["bracket_force_N"]
