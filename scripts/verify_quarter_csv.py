"""Independent arithmetic check of the full nodal CSV saved by PRO115."""
import argparse
import csv
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.model import InputError


def require(value, message):
    if not value:
        raise InputError(message)


def verify(folder):
    study = read_json(folder/'study.json')
    require(study['id'] == 'PRO115-QUARTER-v1' and study['extraction_status'] == 'complete', 'Résultat incomplet')
    require(study['raw_artifacts_sha256']['common-nodes.csv'] == file_digest(folder/'common-nodes.csv'), 'CSV modifié')
    require(study['global_spatial_convergence_status'] == study['qualification_status'] == 'not_evaluated'
            and study['full_reference_pair_status'] == 'above_1_percent', 'Statut promu')
    protocol = read_json(folder/'protocol.json')
    require(study['protocol_sha256'] == file_digest(folder/'protocol.json'), 'Protocole modifié')
    base = ROOT/'artifacts/pro113-combined-threads-2026-09-27'
    require(protocol['full_study_sha256'] == file_digest(base/'study.json'), 'Référence modifiée')
    full = read_json(base/'study.json')
    topology_path = base/'interior/topology.json'
    require(full['raw_artifacts_sha256']['interior/topology.json'] == file_digest(topology_path), 'Topologie modifiée')
    expected = {tuple(p) for p in read_json(topology_path)['nodes'].values()}
    with (folder/'common-nodes.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    require(len(rows) == 2*len(expected), 'Nombre de lignes incohérent')
    require([p['phase'] for p in study['comparison']['nodes']['phases']] == ['loaded', 'unloaded'], 'Phases incohérentes')
    output = []
    for saved in study['comparison']['nodes']['phases']:
        subset = [r for r in rows if r['phase'] == saved['phase']]
        positions = {tuple(float(r[a+'_mm']) for a in 'xyz') for r in subset}
        require(len(subset) == len(positions) and positions == expected, 'Couverture nodale incomplète')
        scale = 1e-6
        maximum = 0.
        for r in subset:
            a = [float(r['a_u'+axis+'_mm']) for axis in 'xyz']
            b = [float(r['b_u'+axis+'_mm']) for axis in 'xyz']
            require(all(math.isfinite(v) for v in a+b), 'Champ non fini')
            delta = [v-u for u, v in zip(a, b)]
            norm = math.sqrt(sum(v*v for v in delta))
            for axis, value in zip('xyz', delta):
                require(math.isclose(value, float(r['delta_u'+axis+'_mm']), abs_tol=1e-15, rel_tol=1e-12), 'Différence incohérente')
            require(math.isclose(norm, float(r['norm_delta_mm']), abs_tol=1e-15, rel_tol=1e-12), 'Norme incohérente')
            maximum = max(maximum, norm)
            scale = max(scale, *(math.sqrt(sum(v*v for v in u)) for u in (a, b)))
        require(math.isclose(maximum/scale, saved['all_common']['relative_vector_delta'], abs_tol=1e-15, rel_tol=1e-12), 'Écart incohérent')
        require(maximum/scale <= 1e-4, 'Équivalence nodale insuffisante')
        output.append({'phase': saved['phase'], 'nodes': len(expected), 'relative_vector_delta': maximum/scale})
    return {'study_sha256': file_digest(folder/'study.json'), 'solver_runs': 0,
        'csv_rows': len(rows), 'phases_recomputed': output, 'verifier_sha256': file_digest(Path(__file__))}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.study.resolve().parent)
    write_json(args.out, result)
    print(result)
