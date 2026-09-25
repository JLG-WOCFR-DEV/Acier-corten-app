import math
import json
from pathlib import Path

import numpy as np
import pytest

from oxypanel.bending_reference import Strip, assess, deck, read_phases, reference, section_stress
from oxypanel.model import InputError


@pytest.mark.parametrize('factor', [0, .5, 1, 1.25, -1.25])
def test_stress_integrals_recover_moment_and_zero_resultant_after_unload(factor):
    strip = Strip()
    moment = strip.yield_moment_Nmm*factor
    # Independent midpoint quadrature, including the elastic/plastic interfaces.
    n = 4000
    z = (np.arange(n)+.5)/n*strip.thickness_mm-strip.thickness_mm/2
    for unloaded in (False,True):
        stress = np.array([section_stress(strip,moment,float(p),unloaded=unloaded) for p in z])
        assert max(abs(stress)) <= strip.yield_MPa + 1e-10
        resultant = stress.sum()*strip.width_mm*strip.thickness_mm/n
        integrated_moment = (stress*z).sum()*strip.width_mm*strip.thickness_mm/n
        assert resultant == pytest.approx(0,abs=1e-9)
        assert integrated_moment == pytest.approx(0 if unloaded else moment,abs=1e-4)


def test_same_moment_one_mm_yields_three_mm_returns_and_elastic_scaling():
    thin, thick = Strip(), Strip(thickness_mm=3)
    moment = 1.25*thin.yield_moment_Nmm
    assert reference(thin,moment)['residual_tip_z_mm'] < 0
    assert reference(thick,moment)['residual_tip_z_mm'] == 0
    small = .5*thin.yield_moment_Nmm
    assert reference(thin,small)['tip_z_mm']/reference(thick,small)['tip_z_mm'] == pytest.approx(27)
    pos,neg = reference(thin,moment),reference(thin,-moment)
    for key in ('tip_z_mm','residual_tip_z_mm','curvature_per_mm'):
        assert pos[key] == -neg[key]


@pytest.mark.parametrize('bad', [True, 0, -1, math.inf, math.nan, '3'])
def test_invalid_physical_inputs_refused(bad):
    with pytest.raises(InputError):
        Strip(thickness_mm=bad)


def test_limit_load_rotation_and_invalid_mesh_are_refused_before_solving():
    with pytest.raises(InputError,match='Moment plastique'):
        reference(Strip(),1.5*Strip().yield_moment_Nmm)
    with pytest.raises(InputError,match='Rotation'):
        reference(Strip(length_mm=100),1.25*Strip().yield_moment_Nmm)
    for mesh in [(2,2,True),(1,2,2),(100,100,100),(2,2)]:
        with pytest.raises(InputError):
            deck(Strip(),0,mesh)


def synthetic_dat(topology, *, missing=False):
    lines = []
    for t in (1,2):
        lines.append(f'displacements (vx,vy,vz) for set PROBES and time {t}')
        lines.extend(f'{n} 0 0 0' for n in topology['probes'])
        lines.append(f'forces (fx,fy,fz) for set ROOT and time {t}')
        roots = topology['root'][1:] if missing else topology['root']
        lines.extend(f'{n} 0 0 0' for n in roots)
    return '\n'.join(lines)+'\n'


def test_deck_load_unload_probe_completeness_and_invalid_output():
    text,topology = deck(Strip(),100,(8,2,4))
    assert '*ELEMENT, TYPE=C3D20R' in text and 'NLGEOM' not in text
    assert text.count('*CLOAD, OP=NEW') == 2
    assert len(topology['probes']) == 17
    data = synthetic_dat(topology)
    phases = read_phases(data,topology)
    assert len(phases) == 2
    assert assess(Strip(),0,phases,topology)['reference_and_balance_pass']
    for bad in [synthetic_dat(topology,missing=True), data.replace(' 0 0 0',' nan 0 0',1),
                data+data, data.split('and time 2')[0], data.replace('ROOT','OTHER')]:
        with pytest.raises(InputError):
            read_phases(bad,topology)


def test_root_moment_is_cross_product_with_node_positions():
    _,topology = deck(Strip(),100,(8,2,4))
    data = synthetic_dat(topology)
    node = topology['root'][0]
    data = data.replace(f'\n{node} 0 0 0\n', f'\n{node} 10 0 0\n')
    phase = read_phases(data,topology)[0]
    _,y,z = topology['nodes'][node]
    assert phase['root_moment_Nmm'] == pytest.approx([0,10*z,-10*y])


def test_recorded_plastic_residual_is_refused_despite_small_total_field_error():
    fixture = json.loads((Path(__file__).parent/'fixtures/bending-plastic-reference.json').read_text())
    topology = fixture['topology']
    topology['nodes'] = {int(n):xyz for n,xyz in topology['nodes'].items()}
    phases = fixture['phases']
    result = assess(Strip(),1.25*Strip().yield_moment_Nmm,phases,topology)
    assert result['errors']['loaded_field_over_yield'] < .05
    assert result['errors']['residual_over_expected'] == pytest.approx(.1594002955)
    assert not result['reference_and_balance_pass']
    assert result['qualification_status'] == 'not_evaluated'


@pytest.mark.docker
def test_real_elastic_bending_unload(tmp_path):
    from oxypanel.solver_runner import execute
    strip = Strip()
    moment = .5*strip.yield_moment_Nmm
    text,topology = deck(strip,moment,(8,2,4))
    (tmp_path/'panel.inp').write_text(text)
    meta = execute(tmp_path,'calculix')
    assert meta['completed_without_solver_error'], meta
    phases = read_phases((tmp_path/'calculix/panel.dat').read_text(),topology)
    assert assess(strip,moment,phases,topology)['reference_and_balance_pass']
