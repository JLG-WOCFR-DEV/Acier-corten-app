"""G8 references are fixed before any solve. The plate shells are not reused."""
import pytest

from oxypanel.model import InputError
from oxypanel.nonlinear_experiment import (
    FICTIONAL, LARGE_STRETCH, LENGTH_MM, SMALL_STRETCH, TOLERANCE,
    combined_plastic_large_strain, elastic_displacement_mm, fatigue_conclusion,
    geometric_case, green_nominal_force_N, linear_force_N, plastic_case,
    read_results, residual_displacement_mm, write_bar)


def test_residuals_are_fixed_before_a_solve():
    limit = elastic_displacement_mm()
    assert residual_displacement_mm(0.5 * limit) == 0
    assert residual_displacement_mm(2 * limit) == pytest.approx(limit)
    assert FICTIONAL['name'].startswith('matière fictive')
    small = linear_force_N(SMALL_STRETCH * LENGTH_MM)
    large = green_nominal_force_N(LARGE_STRETCH * LENGTH_MM)
    assert large == pytest.approx(linear_force_N(LARGE_STRETCH * LENGTH_MM) * 1.32, rel=0.02)
    assert abs(green_nominal_force_N(SMALL_STRETCH * LENGTH_MM) - small) / small < TOLERANCE


def test_the_bar_deck_is_not_a_plate_shell(tmp_path):
    text = write_bar(tmp_path/'bar.inp', elements=2, imposed_mm=0.01, plastic=True, geometric=False)
    assert 'C3D8' in text and '*PLASTIC' in text
    assert 'DKT' not in text and 'S6' not in text and 'NLGEOM' not in text
    geometric = write_bar(tmp_path/'geo.inp', elements=1, imposed_mm=0.01, plastic=False, geometric=True)
    assert 'NLGEOM' in geometric and '*PLASTIC' not in geometric


def test_only_printed_phases_are_read():
    text = '''
 displacements (vx,vy,vz) for set LOADED and time  1.
 2  1.0  0.  0.
 3  1.0  0.  0.
 forces (fx,fy,fz) for set LOADED and time  1.
 2  -5.  0.  0.
 3  -5.  0.  0.
 forces (fx,fy,fz) for set FIXED and time  1.
 1  10.  0.  0.
 displacements (vx,vy,vz) for set LOADED and time  1.
 2  0.2  0.  0.
 3  0.2  0.  0.
 forces (fx,fy,fz) for set LOADED and time  1.
 2  0.  0.  0.
 3  0.  0.  0.
 forces (fx,fy,fz) for set FIXED and time  1.
 1  0.  0.  0.
'''
    phases = read_results(text)
    assert len(phases) == 2
    assert phases[0]['ux_mm'] == pytest.approx(1)
    assert phases[0]['equilibrium_N'] == pytest.approx(0)
    assert phases[1]['ux_mm'] == pytest.approx(0.2)


def test_fatigue_and_the_combined_case_stay_blocked():
    with pytest.raises(InputError, match='informatif'):
        fatigue_conclusion(1000)
    blocked = combined_plastic_large_strain()
    assert blocked['status'] == 'blocked'
    assert 'référence propre' in blocked['reason']


@pytest.mark.docker
def test_calculix_unload_and_separate_large_strain(tmp_path):
    limit = elastic_displacement_mm()
    below = plastic_case(tmp_path/'below', 1, 0.5 * limit)
    above = plastic_case(tmp_path/'above', 1, 2 * limit)
    refined = plastic_case(tmp_path/'refined', 4, 2 * limit)
    assert below['residual_ok'] and below['equilibrium_ok'] and below['calculated_phases'] > 2
    assert above['residual_ok'] and above['equilibrium_ok']
    assert refined['residual_ok']
    assert abs(above['residual_mm'] - refined['residual_mm']) <= TOLERANCE * limit
    small = geometric_case(tmp_path/'small', SMALL_STRETCH * LENGTH_MM, True)
    assert small['force_ok'] and small['equilibrium_ok'] and small['calculated_phases'] >= 1
    large = geometric_case(tmp_path/'large', LARGE_STRETCH * LENGTH_MM, True)
    direct = geometric_case(tmp_path/'large-direct', LARGE_STRETCH * LENGTH_MM, True, direct=True)
    linear = geometric_case(tmp_path/'linear-large', LARGE_STRETCH * LENGTH_MM, False)
    assert linear['force_ok']
    assert large['force_ok']
    assert abs(large['force_N'] - direct['force_N']) <= TOLERANCE * abs(large['reference_N'])
