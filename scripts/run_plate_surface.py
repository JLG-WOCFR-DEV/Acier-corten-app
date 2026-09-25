#!/usr/bin/env python3
"""Capture complete nodal vectors without changing the PRO78 mechanical case."""
import argparse
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from oxypanel.mechanical_case import file_digest, write_json, Resources
from oxypanel.plate_surface import surface_deck, split_displacements, payload
from oxypanel.plate_fields import read_fields
from oxypanel.solid_plate_reference import load_topology, assess
from oxypanel.solver_runner import execute
from oxypanel.model import InputError
from run_solid_plate_reference import archive_summary

BASE = ROOT/'artifacts/pro78-time-step-2026-09-25'
PROOF = ROOT/'docs/verification/pro78-time-step-2026-09-25/verification.json'


def check(paths, base):
    for name, digest in paths.items():
        if file_digest(base/name) != digest:
            raise InputError(f'Empreinte incompatible : {name}')


def prepare(folder):
    recorded = json.loads(PROOF.read_text())['raw_artifacts_sha256']
    reference = {str((BASE/n).relative_to(ROOT)): recorded[str((BASE/n).relative_to(ROOT))]
                 for n in ('topology.json','panel.inp','protocol.json','calculix/run.json','calculix/panel.dat')}
    check(reference, ROOT)
    t = load_topology(BASE); p = json.loads((BASE/'protocol.json').read_text())
    from oxypanel.plate_time_history import history_deck
    if history_deck(t, p['selected_elements']) != (BASE/'panel.inp').read_text():
        raise InputError('Cas PRO78 modifié')
    meta = json.loads((BASE/'calculix/run.json').read_text())
    if not meta['completed_without_solver_error'] or meta['input_sha256'] != {'panel.inp': file_digest(BASE/'panel.inp')}:
        raise InputError('Référence incomplète')
    folder.mkdir(parents=True, exist_ok=False)
    (folder/'panel.inp').write_text(surface_deck(t, p['selected_elements']))
    write_json(folder/'topology.json', t)
    sources = [Path(__file__).resolve(), ROOT/'src/oxypanel/plate_surface.py', ROOT/'src/oxypanel/plate_fields.py',
               ROOT/'src/oxypanel/plate_time_history.py', ROOT/'src/oxypanel/solid_plate_reference.py',
               ROOT/'src/oxypanel/bending_reference.py', ROOT/'src/oxypanel/solver_runner.py']
    protocol = {'schema_version': 1, 'id': 'PRO79-SURFACE-v1', 'selected_elements': p['selected_elements'],
                'reference_sha256': reference, 'image_id': meta['image_id'],
                'input_sha256': {n: file_digest(folder/n) for n in ('panel.inp','topology.json')},
                'source_sha256': {str(f.relative_to(ROOT)): file_digest(f) for f in sources},
                'limits': {'runs': 1, 'cpus': 2, 'memory_mb': 3072, 'timeout_seconds': 360}}
    write_json(folder/'protocol.json', protocol)
    return protocol


def run(folder, p, *, read_existing=False):
    check(p['reference_sha256'], ROOT); check(p['input_sha256'], folder)
    meta = (json.loads((folder/'calculix/run.json').read_text()) if read_existing else
            execute(folder, 'calculix', Resources(cpus=2, memory_mb=3072, timeout_seconds=360)))
    result = {'schema_version': 1, 'execution': meta, 'extraction_status': 'not_evaluated',
              'spatial_convergence_status': 'not_converged', 'qualification_status': 'not_evaluated',
              'read_existing': read_existing}
    if meta['completed_without_solver_error']:
        try:
            if meta['image_id'] != p['image_id'] or meta['input_sha256'] != {'panel.inp': p['input_sha256']['panel.inp']}:
                raise InputError('Provenance solveur incompatible')
            t = load_topology(folder)
            text, blocks = split_displacements((folder/'calculix/panel.dat').read_text(), t)
            phases, fields = read_fields(text, t, history=True, elements=p['selected_elements'], group='WATCH')
            old_phases, old_fields = read_fields((BASE/'calculix/panel.dat').read_text(), t,
                                                history=True, elements=p['selected_elements'], group='WATCH')
            if phases != old_phases or fields != old_fields:
                raise InputError('Instrumentation différente de la référence à la précision imprimée')
            assessment = assess(t, phases)
            if not assessment['balance_pass']: raise InputError('Bilan mécanique insuffisant')
            provenance = {n: file_digest(folder/n) for n in ('panel.inp','topology.json','protocol.json','calculix/run.json','calculix/panel.dat')}
            scene = payload(t, phases, blocks, {'files_sha256': provenance, 'image_id': meta['image_id']})
            (folder/'surface.json').write_text(json.dumps(scene, separators=(',', ':'), allow_nan=False)+'\n')
            result.update(extraction_status='complete_compatible', assessment=assessment,
                          actual_increments=len(blocks), full_node_count=len(t['nodes']),
                          surface_node_count=len(scene['surface']['node_ids']),
                          surface_triangles=len(scene['surface']['triangles']),
                          surface_sha256=file_digest(folder/'surface.json'))
        except (ValueError, OSError, KeyError) as exc:
            result['extraction_error'] = str(exc)
    write_json(folder/'summary.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--run', action='store_true'); modes.add_argument('--read-existing', action='store_true')
    args = parser.parse_args()
    if args.read_existing:
        p = json.loads((args.out/'protocol.json').read_text())
        if p['id'] != 'PRO79-SURFACE-v1': raise InputError('Protocole incompatible')
        archive_summary(args.out); result = run(args.out, p, read_existing=True)
    else:
        p = prepare(args.out)
        if not args.run:
            print('Surface instrumentation prepared; no solver launched.'); return 0
        result = run(args.out, p)
    return 0 if result['extraction_status'] == 'complete_compatible' else 1


if __name__ == '__main__': raise SystemExit(main())
