"""PRO113: independent CSV extrema plus frozen provenance; no solver execution."""
import argparse
from pathlib import Path
from run_combined_threads_diagnostic import validate, provenance, ID, ROOT
from verify_interior_diagnostic import verify
from oxypanel.mechanical_case import read_json, write_json, file_digest
from oxypanel.model import InputError


def verify_combined_threads(folder):
    protocol = read_json(folder/'protocol.json')
    validate(folder, protocol)
    study = read_json(folder/'study.json')
    meta = read_json(folder/'interior/calculix/run.json')
    if study.get('id') != ID or study['execution'] != meta:
        raise InputError('Résumé et exécution différents')
    provenance(meta, protocol)
    result = verify(folder)
    topology = read_json(folder/'interior/topology.json')
    if topology['mesh'] != [26, 26, 8] or len(topology['elements']) != 5408:
        raise InputError('Maillage combiné incompatible')
    if study['extraction_status'] == 'complete':
        expected = 'within_1_percent' if max(p['relative_vector_delta']
            for p in result['extrema_recomputed']) <= .01 else 'above_1_percent'
        if study['displacement_sensitivity'] != expected:
            raise InputError('Conclusion de sensibilité incohérente')
    result['verifier_sha256'] = {n: file_digest(ROOT/'scripts'/n) for n in
        ('verify_combined_threads_diagnostic.py', 'verify_interior_diagnostic.py')}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = verify_combined_threads(args.study.resolve().parent)
    write_json(args.out, result)
    print(result)
