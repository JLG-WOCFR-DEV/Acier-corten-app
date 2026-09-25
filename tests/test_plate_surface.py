import math
from collections import Counter
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import pytest
from oxypanel.model import InputError
from oxypanel.solid_plate_reference import mesh_and_load, cross
from oxypanel.graded_plate import edge_refined_topology
from oxypanel.plate_time_history import history_deck
from oxypanel.plate_surface import surface_deck, split_displacements, surface_mesh, payload


def test_only_nodal_output_is_added_to_reference():
    t = mesh_and_load((4,4,2), 4.)
    text = surface_deck(t, [1])
    start = text.index('*NSET, NSET=ALLNODES\n'); end = text.index('*STEP', start)
    text = text[:start] + text[end:]
    text = text.replace('*NODE PRINT, NSET=ALLNODES, GLOBAL=YES, FREQUENCY=1\nU\n', '')
    assert text == history_deck(t, [1])


def fixture():
    t = mesh_and_load((4,4,2), 4.)
    lines = []; phases = []
    for time in (1., 2.):
        lines += [f'displacements (vx,vy,vz) for set ALLNODES and time {time}']
        lines += [f'{n} 0 0 {0 if n in t["root"] else -time/100}' for n in t['nodes']]
        lines += [f'displacements (vx,vy,vz) for set PROBES and time {time}']
        lines += [f'{n} 0 0 {0 if n in t["root"] else -time/100}' for n in t['probes']]
        phases.append({'time': time, 'probe_z_mm': [0 if n in t['root'] else -time/100 for n in t['probes']]})
    return t, '\n'.join(lines), phases


def test_complete_vectors_and_actual_times_preserved_without_amplification():
    t, text, phases = fixture()
    rest, blocks = split_displacements(text, t)
    assert 'ALLNODES' not in rest and rest.count('PROBES') == 2
    scene = payload(t, phases, blocks, {'test': True})
    assert scene['spatial_convergence_status'] == 'not_converged'
    assert scene['qualification_status'] == 'not_evaluated'
    assert [s['time'] for s in scene['states']] == [1.,2.]
    assert scene['states'][1]['center_midplane_z_mm'] == -.02
    assert scene['states'][1]['max_surface_displacement_mm'] == .02


@pytest.mark.parametrize('fault', ['missing', 'duplicate', 'nonfinite', 'truncated', 'time', 'unknown'])
def test_corrupt_full_fields_refused(fault):
    t, text, _ = fixture()
    if fault == 'missing': text = text.replace('1 0 0 0\n', '', 1)
    if fault == 'duplicate': text = text.replace('1 0 0 0\n', '1 0 0 0\n1 0 0 0\n', 1)
    if fault == 'nonfinite': text = text.replace('1 0 0 0\n', '1 0 nan 0\n', 1)
    if fault == 'truncated': text = text.replace('1 0 0 0\n', '1 0 0\n', 1)
    if fault == 'time': text = text.replace('ALLNODES and time 2.0', 'ALLNODES and time 1.0')
    if fault == 'unknown': text = text.replace('1 0 0 0\n', '999999 0 0 0\n', 1)
    with pytest.raises(InputError): split_displacements(text, t)


@pytest.mark.parametrize('fault', ['time', 'probe', 'support'])
def test_nodal_vectors_must_match_other_outputs_and_supports(fault):
    t, text, phases = fixture(); _, blocks = split_displacements(text, t)
    if fault == 'time': blocks[.5] = deepcopy(blocks[1.])
    if fault == 'probe': blocks[1.][t['center']][2] += .01
    if fault == 'support': blocks[1.][t['root'][0]][0] = .01
    with pytest.raises(InputError): payload(t, phases, blocks, {})


@pytest.mark.parametrize('t', [mesh_and_load((4,4,2),4.), edge_refined_topology(1)])
def test_surface_is_closed_outward_and_contains_all_boundary_midsides(t):
    s = surface_mesh(t); xyz = s['positions_mm']; edges = Counter(); volume = area = 0.
    for tri in s['triangles']:
        a,b,c = [xyz[i] for i in tri]
        normal = cross([y-x for x,y in zip(a,b)], [y-x for x,y in zip(a,c)])
        area += math.sqrt(sum(v*v for v in normal))/2
        volume += sum(x*y for x,y in zip(a, cross(b,c)))/6
        assert sum(normal[d]*sum(xyz[i][d] for i in tri)/3 for d in range(3)) > 0
        for i,j in zip(tri, tri[1:]+tri[:1]): edges[(i,j)] += 1
    assert all(count == 1 and edges[(j,i)] == 1 for (i,j),count in edges.items())
    assert area == pytest.approx(880.) and volume == pytest.approx(400.)
    expected = {n for n,(x,y,z) in t['nodes'].items() if abs(x)==10 or abs(y)==10 or abs(z)==.5}
    assert set(s['node_ids']) == expected
    nx,ny,nz = t['mesh']
    assert s['face_count'] == 2*(nx*ny+ny*nz+nx*nz)


def test_failed_reread_cannot_create_a_surface_or_start_solver(tmp_path, monkeypatch):
    import sys
    scripts = Path(__file__).resolve().parents[1]/'scripts'
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location('surface_runner', scripts/'run_plate_surface.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    (tmp_path/'calculix').mkdir()
    (tmp_path/'calculix/run.json').write_text(json.dumps({'completed_without_solver_error': False}))
    monkeypatch.setattr(m, 'execute', lambda *a,**k: pytest.fail('Must not launch'))
    r = m.run(tmp_path, {'reference_sha256': {}, 'input_sha256': {}}, read_existing=True)
    assert r['extraction_status'] == 'not_evaluated' and not (tmp_path/'surface.json').exists()
