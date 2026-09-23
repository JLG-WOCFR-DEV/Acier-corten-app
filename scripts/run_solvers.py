"""Compatibility CLI for the packaged, isolated solver runner."""
import argparse
import json
import subprocess  # Kept for existing callers that patch subprocess.run.
from oxypanel.solver_runner import ASTER, execute


def run(folder, solver, allow_emulation=False):
    result = execute(folder, solver, allow_emulation=allow_emulation)
    print(json.dumps(result, ensure_ascii=False))
    return result['completed_without_solver_error']


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder')
    parser.add_argument('solver', choices=['calculix', 'aster'])
    parser.add_argument('--allow-emulation', action='store_true')
    args = parser.parse_args()
    try:
        raise SystemExit(0 if run(args.folder, args.solver, args.allow_emulation) else 1)
    except (ValueError, OSError) as exc:
        print(json.dumps({'status': 'failed', 'reason': str(exc)}))
        raise SystemExit(1)
