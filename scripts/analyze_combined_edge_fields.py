"""PRO114: locate PRO113 errors and plasticity using preserved fields only."""
import argparse
import bisect
import csv
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'scripts'))
from verify_combined_threads_diagnostic import verify_combined_threads
from analyze_common_nodal_fields import read_reference
from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.solid_plate_reference import load_topology
from oxypanel.plate_surface import split_displacements
from oxypanel.plate_fields import read_fields
from oxypanel.model import InputError

EDGES = (.03125, .0625, .125, .25, .5, 2.5, 10.)
THRESHOLD = .01
ACTIVE = 1e-10
BASE = ROOT/'artifacts/pro113-combined-threads-2026-09-27'
REFERENCE = ROOT/'artifacts/pro92-thickness-2026-09-27/z8'
PROOF = ROOT/'docs/verification/pro113-combined-threads/verification.json'
PROTOCOL = ROOT/'docs/mechanics/PRO114_EDGE_ANALYSIS_PROTOCOL.md'


def band(position):
    if len(position) != 3 or not all(math.isfinite(v) for v in position):
        raise InputError('Position non finie ou incomplète')
    x, y, z = position
    if max(abs(x), abs(y)) > 10 or abs(z) > .5:
        raise InputError('Position hors plaque de référence')
    distance = 10-max(abs(x), abs(y))
    return bisect.bisect_left(EDGES, distance), distance


def nodal_summary(rows):
    """Counts are nodal counts, never material volumes or an error bound."""
    points = {}
    for row in rows:
        xyz = tuple(float(row[a+'_mm']) for a in 'xyz')
        group, distance = band(xyz)
        a = [float(row['a_u'+axis+'_mm']) for axis in 'xyz']
        b = [float(row['b_u'+axis+'_mm']) for axis in 'xyz']
        if xyz in points or not all(math.isfinite(v) for v in a+b):
            raise InputError('Nœud dupliqué ou champ non fini')
        points[xyz] = {'position_mm': xyz, 'distance_to_support_mm': distance,
            'band': group, 'a': a, 'b': b, 'delta': [v-u for u, v in zip(a, b)]}
    if not points:
        raise InputError('Aucun nœud commun')
    scale = max(1e-6, max(math.hypot(*p[k]) for p in points.values() for k in ('a', 'b')))
    for p in points.values():
        p['relative_delta'] = math.hypot(*p['delta'])/scale
    bands = []
    for i, upper in enumerate(EDGES):
        subset = [p for p in points.values() if p['band'] == i]
        above = [p for p in subset if p['relative_delta'] > THRESHOLD]
        bands.append({'upper_distance_mm': upper, 'nodes': len(subset), 'nodes_above_1_percent': len(above),
            'max_relative_vector_delta': max((p['relative_delta'] for p in subset), default=None)})
    above = [p for p in points.values() if p['relative_delta'] > THRESHOLD]
    maxima = max(points.values(), key=lambda p: p['relative_delta'])
    transforms = {
        'reflect_x': (lambda p: (-p[0], p[1], p[2]), lambda u: [-u[0], u[1], u[2]]),
        'reflect_y': (lambda p: (p[0], -p[1], p[2]), lambda u: [u[0], -u[1], u[2]]),
        'swap_xy': (lambda p: (p[1], p[0], p[2]), lambda u: [u[1], u[0], u[2]])}
    symmetry = {}
    for name, (position, vector) in transforms.items():
        maximum = 0.
        for xyz, p in points.items():
            q = points.get(position(xyz))
            if q is None:
                raise InputError('Position symétrique absente')
            maximum = max(maximum, math.dist(vector(p['delta']), q['delta'])/scale)
        symmetry[name] = maximum
    profiles = [p for p in points.values() if p['position_mm'][1] == 0
                and p['position_mm'][2] in (0, .5) and p['position_mm'][0] >= 0]
    profiles.sort(key=lambda p: (p['position_mm'][2], p['distance_to_support_mm']))
    return {'nodes': len(points), 'vector_scale_mm': scale, 'maximum': maxima, 'bands': bands,
        'nodes_above_1_percent': len(above),
        'exceedance_distance_range_mm': [min(p['distance_to_support_mm'] for p in above),
            max(p['distance_to_support_mm'] for p in above)] if above else None,
        'exceedance_abs_z_range_mm': [min(abs(p['position_mm'][2]) for p in above),
            max(abs(p['position_mm'][2]) for p in above)] if above else None,
        'error_symmetry_relative_to_phase_amplitude': symmetry, 'profiles_y0': profiles}


def plastic_summary(fields):
    if [f['time'] for f in fields] != [1., 2.]:
        raise InputError('Fins de charge/décharge requises')
    old, new = [f['points'] for f in fields]
    identity = lambda p: (p['element'], p['point'], tuple(p['xyz_mm']), p['weight_mm3'])
    if not old or [identity(p) for p in old] != [identity(p) for p in new]:
        raise InputError('Points d’intégration incompatibles entre phases')
    if len({identity(p)[:2] for p in old}) != len(old):
        raise InputError('Point d’intégration dupliqué')
    for p in old+new:
        band(p['xyz_mm'])
        if (not all(math.isfinite(p[k]) for k in ('peeq', 'weight_mm3'))
                or p['peeq'] < 0 or p['weight_mm3'] <= 0):
            raise InputError('Plasticité ou volume invalide')
    phases = []
    for phase in fields:
        bands = []
        for i, upper in enumerate(EDGES):
            subset = [p for p in phase['points'] if band(p['xyz_mm'])[0] == i]
            active = [p for p in subset if p['peeq'] > ACTIVE]
            peak = max(subset, key=lambda p: p['peeq'], default=None)
            lower = EDGES[i-1] if i else 0.
            exact_volume = (20-2*lower)**2-(20-2*upper)**2  # square ring × 1 mm thickness
            volume = math.fsum(p['weight_mm3'] for p in subset)
            bands.append({'upper_distance_mm': upper, 'points': len(subset),
                'quadrature_volume_mm3': volume, 'analytic_band_volume_mm3': exact_volume,
                'relative_band_volume_error': abs(volume-exact_volume)/exact_volume,
                'estimated_plastic_volume_mm3': math.fsum(p['weight_mm3'] for p in active),
                'peeq_integral_mm3': math.fsum(p['weight_mm3']*p['peeq'] for p in subset),
                'max_peeq': peak['peeq'] if peak else None,
                'max_peeq_position_mm': peak['xyz_mm'] if peak else None})
        phases.append({'time': phase['time'], 'bands': bands})
    increments = [(q['peeq']-p['peeq'], q) for p, q in zip(old, new)]
    increased = [(delta, p) for delta, p in increments if delta > ACTIVE]
    peak_delta, peak = max(increments, key=lambda row: row[0])
    return {'phases': phases, 'unloading': {'points_with_peeq_increase': len(increased),
        'estimated_volume_with_peeq_increase_mm3': math.fsum(p['weight_mm3'] for _, p in increased),
        'peeq_volume_integral_increase_mm3': math.fsum(d*p['weight_mm3'] for d, p in increments),
        'min_peeq_increment': min(d for d, _ in increments),
        'max_peeq_increment': peak_delta, 'max_increment_position_mm': peak['xyz_mm'],
        'points_with_decrease_beyond_tolerance': sum(d < -ACTIVE for d, _ in increments)}}


def load_fields(folder):
    t = load_topology(folder)
    text, _ = split_displacements((folder/'calculix/panel.dat').read_text(), t)
    _, fields = read_fields(text, t)
    return fields


def analyze(out):
    proof = read_json(PROOF)
    if proof['study_sha256'] != file_digest(BASE/'study.json'):
        raise InputError('Étude différente de sa preuve conservée')
    verified = verify_combined_threads(BASE)
    if verified != proof or verified['extraction_status'] != 'complete':
        raise InputError('Vérification de PRO113 incohérente')
    _, reference = read_reference('z8')
    with (BASE/'common-nodes.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    nodal = {phase: nodal_summary([r for r in rows if r['phase'] == phase])
             for phase in ('loaded', 'unloaded')}
    fields = {name: plastic_summary(load_fields(folder)) for name, folder in
              (('reference_z8', REFERENCE), ('candidate_pro113', BASE/'interior'))}
    files = [PROOF, PROTOCOL, Path(__file__), BASE/'study.json', BASE/'common-nodes.csv',
             ROOT/'scripts/verify_combined_threads_diagnostic.py', ROOT/'scripts/verify_interior_diagnostic.py',
             ROOT/'scripts/analyze_common_nodal_fields.py', ROOT/'src/oxypanel/plate_fields.py',
             ROOT/'src/oxypanel/plate_surface.py', ROOT/'src/oxypanel/solid_plate_reference.py']
    files += [folder/name for folder in (REFERENCE, BASE/'interior') for name in
              ('panel.inp', 'topology.json', 'calculix/panel.dat', 'calculix/run.json')]
    result = {'id': 'PRO114-EDGE-ANALYSIS-v2', 'solver_runs': 0, 'source_study_sha256': proof['study_sha256'],
        'files_sha256': {str(p.relative_to(ROOT)): file_digest(p) for p in files}, 'reference': reference,
        'distance_band_upper_bounds_mm': EDGES, 'threshold': THRESHOLD, 'plasticity_noise_floor': ACTIVE,
        'nodal': nodal, 'plasticity': fields, 'global_spatial_convergence_status': 'not_evaluated',
        'qualification_status': 'not_evaluated', 'source_pair_status': 'above_1_percent',
        'scope': 'diagnostic localization only; nodes are not volume fractions; Gauss points are not matched between meshes'}
    out.mkdir(parents=True, exist_ok=False)
    write_json(out/'diagnostic.json', result)
    print({p: {'nodes_above_1_percent': r['nodes_above_1_percent'],
        'distance_range_mm': r['exceedance_distance_range_mm']} for p, r in nodal.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    analyze(parser.parse_args().out.resolve())
