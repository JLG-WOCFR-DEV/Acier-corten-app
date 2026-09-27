"""Check refinement CSV arithmetic and coordinate coverage without solver parsers."""
import argparse
import csv
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.model import InputError

SPECS = {
    'PRO117-QUARTER-EDGE-v1': ('artifacts/pro116-quarter-time-2026-09-27', 'fine-step', 'edge', 'edge_sensitivity_status', 'edge_displacement_criterion_met'),
    'PRO118-QUARTER-THICKNESS-v1': ('artifacts/pro117-quarter-edge-2026-09-27', 'edge', 'thickness', 'thickness_sensitivity_status', 'thickness_displacement_criterion_met'),
}


def require(value, message):
    if not value:
        raise InputError(message)


def close(a, b):
    require(math.isfinite(a) and math.isfinite(b) and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-15), 'Valeur résumée incohérente')


def positions(path):
    nodes = read_json(path)['nodes']
    original = [tuple(p) for p in nodes.values()]
    require(len(set(original)) == len(original), 'Positions du quart dupliquées')
    require(all(len(p) == 3 and all(math.isfinite(v) for v in p) for p in original), 'Coordonnées non finies')
    return {(sx*x, sy*y, z) for x,y,z in original for sx in (-1,1) for sy in (-1,1)}


def verify(folder):
    s = read_json(folder/'study.json')
    require(s['id'] in SPECS and s['extraction_status'] == 'complete', 'Étude non prise en charge ou incomplète')
    ref, old_dir, new_dir, status_key, pass_status = SPECS[s['id']]
    base = ROOT/ref
    p = read_json(folder/'protocol.json')
    require(s['protocol_sha256'] == file_digest(folder/'protocol.json') and p['id'] == s['id'] and p['tolerance'] == .01, 'Protocole incohérent')
    require(p['reference_study_sha256'] == file_digest(base/'study.json'), 'Référence modifiée')
    old = read_json(base/'study.json')
    for study, directory, name in ((old, base, old_dir+'/topology.json'), (s, folder, new_dir+'/topology.json')):
        require(study['raw_artifacts_sha256'][name] == file_digest(directory/name), 'Topologie modifiée')
    require(s['raw_artifacts_sha256']['common-nodes.csv'] == file_digest(folder/'common-nodes.csv'), 'CSV modifié')
    require(s['global_spatial_convergence_status'] == s['qualification_status'] == 'not_evaluated'
            and s['historical_full_pair_status'] == 'above_1_percent', 'Statut global promu')
    first, second = positions(base/old_dir/'topology.json'), positions(folder/new_dir/'topology.json')
    require(first <= second, 'Anciennes positions non conservées')
    n = s['comparison']['nodes']
    require(n['first_nodes'] == n['common_nodes'] == len(first) and n['second_nodes'] == len(second), 'Couverture résumée incohérente')
    close(n['first_coverage'], 1.)
    close(n['second_coverage'], len(first)/len(second))
    with (folder/'common-nodes.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    require(len(rows) == 2*len(first), 'Nombre de lignes incohérent')
    require([(v['phase'], v['time']) for v in n['phases']] == [('loaded',1.),('unloaded',2.)], 'Phases incohérentes')
    result = []
    for saved in n['phases']:
        subset = [r for r in rows if r['phase'] == saved['phase']]
        points = [tuple(float(r[a+'_mm']) for a in 'xyz') for r in subset]
        require(len(points) == len(set(points)) and set(points) == first, 'Couverture CSV incomplète ou dupliquée')
        scale = zscale = 1e-6
        maximum = zmaximum = 0.
        extrema = []
        for r, xyz in zip(subset, points):
            a, b = [[float(r[prefix+'_u'+axis+'_mm']) for axis in 'xyz'] for prefix in ('a','b')]
            require(all(math.isfinite(v) for v in a+b), 'Champ non fini')
            delta = [v-u for u,v in zip(a,b)]
            norm = math.sqrt(sum(v*v for v in delta))
            for axis, value in zip('xyz', delta): close(value, float(r['delta_u'+axis+'_mm']))
            close(norm, float(r['norm_delta_mm']))
            scale = max(scale, *(math.sqrt(sum(v*v for v in u)) for u in (a,b)))
            zscale = max(zscale, abs(a[2]), abs(b[2]))
            maximum, zmaximum = max(maximum,norm), max(zmaximum,abs(delta[2]))
            extrema.append((xyz, norm, abs(delta[2]), delta))
        close(saved['vector_scale_mm'], scale)
        close(saved['uz_scale_mm'], zscale)
        c = saved['all_common']
        require(c['nodes'] == len(first), 'Nombre commun résumé incohérent')
        for name, value in (('max_vector_delta_mm',maximum), ('max_uz_delta_mm',zmaximum),
                            ('relative_vector_delta',maximum/scale), ('relative_uz_delta',zmaximum/zscale)):
            close(c[name], value)
        by_pos = {xyz: (norm,z,delta) for xyz,norm,z,delta in extrema}
        for name,index,value in (('vector_position_mm',0,maximum),('uz_position_mm',1,zmaximum)):
            require(tuple(c[name]) in by_pos, 'Position maximale absente')
            close(by_pos[tuple(c[name])][index], value)
        require(len(c['vector_components_mm']) == 3, 'Vecteur maximal incomplet')
        for observed,expected in zip(c['vector_components_mm'], by_pos[tuple(c['vector_position_mm'])][2]): close(observed,expected)
        result.append({'phase': saved['phase'], 'nodes': len(first), 'relative_vector_delta': maximum/scale, 'relative_uz_delta': zmaximum/zscale})
    expected_status = pass_status if max(r['relative_vector_delta'] for r in result) <= .01 else 'insufficient'
    require(s['comparison'][status_key] == expected_status, 'Critère local incohérent')
    return {'study_sha256': file_digest(folder/'study.json'), 'solver_runs': 0, 'csv_rows': len(rows),
            'phases_recomputed': result, 'local_status': expected_status, 'verifier_sha256': file_digest(Path(__file__)),
            'scope': 'independent CSV arithmetic and physical coordinate coverage; not an independent mechanics solution'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    write_json(args.out, verify(args.study.resolve().parent))
