"""Read-only checks of PRO114 counts, bounds, hashes and global field integrals."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.model import InputError


def require(condition, message):
    if not condition:
        raise InputError(message)


def verify(path):
    p = read_json(path)
    require(p['id'] == 'PRO114-EDGE-ANALYSIS-v2' and p['solver_runs'] == 0, 'Diagnostic inattendu')
    require(p['threshold'] == .01 and p['source_pair_status'] == 'above_1_percent'
        and p['global_spatial_convergence_status'] == p['qualification_status'] == 'not_evaluated',
        'Seuil ou statut modifié')
    for name, sha in p['files_sha256'].items():
        source = ROOT/name
        require(not Path(name).is_absolute() and source.resolve().is_relative_to(ROOT), 'Fichier externe')
        require(file_digest(source) == sha, 'Fichier modifié : '+name)
    base = ROOT/'artifacts/pro113-combined-threads-2026-09-27'
    require(p['source_study_sha256'] == file_digest(base/'study.json'), 'Étude modifiée')
    with (base/'common-nodes.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    counts = {}
    for phase in ('loaded', 'unloaded'):
        subset = [r for r in rows if r['phase'] == phase]
        vectors = [([float(r['a_u'+axis+'_mm']) for axis in 'xyz'],
                    [float(r['b_u'+axis+'_mm']) for axis in 'xyz']) for r in subset]
        scale = max(1e-6, max(math.sqrt(sum(v*v for v in u)) for pair in vectors for u in pair))
        exceeded = [r for r, (a, b) in zip(subset, vectors)
                    if math.sqrt(sum((u-v)**2 for u, v in zip(a, b)))/scale > .01]
        summary = p['nodal'][phase]
        require(summary['nodes'] == len(subset) and summary['nodes_above_1_percent'] == len(exceeded),
            'Comptage nodal incohérent')
        require(sum(b['nodes'] for b in summary['bands']) == len(subset)
            and sum(b['nodes_above_1_percent'] for b in summary['bands']) == len(exceeded),
            'Couverture des bandes incohérente')
        counts[phase] = len(exceeded)
    reference_proof = ROOT/'docs/verification/pro92-thickness/study.json'
    require(file_digest(reference_proof) == p['reference']['proof_sha256'], 'Preuve PRO92 modifiée')
    for name, source in (('reference_z8', reference_proof),
                         ('candidate_pro113', base/'study.json')):
        fields = read_json(source)['candidate']['fields']['phases']
        require([f['time'] for f in p['plasticity'][name]['phases']] == [1., 2.], 'Phase absente')
        for saved, actual in zip(p['plasticity'][name]['phases'], fields):
            require(saved['time'] == actual['time'], 'Phase incohérente')
            require([b['upper_distance_mm'] for b in saved['bands']] == [.03125, .0625, .125, .25, .5, 2.5, 10.],
                'Bandes absentes ou modifiées')
            for key in ('quadrature_volume_mm3', 'estimated_plastic_volume_mm3', 'peeq_volume_integral_mm3'):
                local = 'peeq_integral_mm3' if key == 'peeq_volume_integral_mm3' else key
                total = math.fsum(b[local] for b in saved['bands'])
                require(math.isclose(total, actual['regions']['all'][key], rel_tol=1e-10, abs_tol=1e-12),
                    'Intégrale globale différente du champ conservé : '+key)
            lower = 0.
            for b in saved['bands']:
                upper = b['upper_distance_mm']
                geometric = 4*(upper-lower)*(20-lower-upper)  # perimeter strips, thickness 1
                require(math.isclose(geometric, b['analytic_band_volume_mm3'], rel_tol=1e-12),
                    'Volume géométrique incorrect')
                error = abs(b['quadrature_volume_mm3']-geometric)/geometric
                require(math.isclose(error, b['relative_band_volume_error'], abs_tol=1e-12),
                    'Erreur de volume incorrecte')
                lower = upper
    return {'diagnostic_sha256': file_digest(path), 'solver_runs': 0,
        'source_hashes_match': True, 'nodal_exceedance_counts_recomputed': counts,
        'global_integrals_match_archived_summaries': True, 'geometric_band_volumes_checked': True,
        'verifier_sha256': file_digest(Path(__file__))}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagnostic', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.diagnostic)
    write_json(args.out, result)
    print(json.dumps(result, indent=2))
