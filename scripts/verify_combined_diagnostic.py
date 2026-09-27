"""Independently recompute PRO111 CSV extrema; never launch a solver."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from verify_interior_diagnostic import verify
from oxypanel.mechanical_case import read_json, write_json, file_digest
from oxypanel.model import InputError


def verify_combined(folder):
    protocol = read_json(folder/'protocol.json')
    if (protocol.get('id') != 'PRO111-COMBINED-v1' or protocol.get('max_runs') != 1
            or protocol.get('resources') != {'cpus': 4, 'memory_mb': 6144, 'timeout_seconds': 1800}):
        raise InputError('Protocole combiné ou budget incompatible')
    result = verify(folder)
    topology = read_json(folder/'interior/topology.json')
    if topology.get('mesh') != [26, 26, 8] or len(topology['elements']) != 5408:
        raise InputError('Maillage combiné incompatible')
    result['verifier_sha256'] = {
        name: file_digest(ROOT/'scripts'/name)
        for name in ('verify_combined_diagnostic.py', 'verify_interior_diagnostic.py')}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = verify_combined(args.study.resolve().parent)
    write_json(args.out, result)
    print(result)
