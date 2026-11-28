"""Reproducible analytical and direct-solve checks for browser self weight.

Run after build_browser_mechanics.py has prepared the chosen reference directory.
The additional 6 mm solves check the browser scaling against actual solver runs.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path

import numpy as np
from shapely import wkt

from build_browser_mechanics import SUPPORTS, batch_bases, save
from oxypanel.mechanical_case import MechanicalCase, file_digest
from oxypanel.mechanical_study import navier_reference, sample_fields, sample_positions


def interpolate(panel, response, points):
    nodes = dict(enumerate(panel['positions_mm']))
    fields = {'nodes_mm': nodes, 'displacements_mm': dict(enumerate(response['displacements_mm']))}
    return np.array([r['u_mm'] for r in sample_fields({'triangles': panel['triangles']}, fields, points)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--id', required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--models', type=Path, required=True)
    parser.add_argument('--coarse-models', type=Path, default=Path('desktop/public/browser-mechanics'))
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = args.work / args.id / 'panel-1'
    source = args.models / (args.id + '.json')
    fine = json.loads(source.read_text())['panels'][0]
    assert fine['status'] == 'available'
    coarse_source = args.coarse_models / (args.id + '.json')
    coarse = json.loads(coarse_source.read_text())['panels'][0]
    assert coarse['status'] == 'available'
    mesh = json.loads((root / 'accepted-mesh.json').read_text())
    basis_folder = next(root / name for name in ('basis-gcpc-v6', 'basis-gcpc-v5', 'basis-gcpc-v4', 'basis-gcpc-v3') if (root / name).exists())
    case = MechanicalCase.from_dict(json.loads((basis_folder / 'clamped_bottom-y/case.json').read_text()))
    geometry = wkt.loads((root / 'calculation.wkt').read_text())
    points = sample_positions(case, geometry)
    reference = navier_reference(replace(case, support='simply_supported_perimeter',
                                        loads=replace(case.loads, gravity_m_s2=(0, 0, -9.80665))), geometry)
    report = {'motif': args.id, 'reference_model_sha256': file_digest(source),
              'coarse_model_sha256': file_digest(coarse_source), 'thickness_check': [], 'mesh_comparison': []}
    if reference and reference.get('applicable'):
        center = interpolate(fine, fine['responses']['simply_supported_perimeter']['z'], [reference['centre_mm']])[0, 2]
        error = abs(center-reference['uz_mm']) / abs(reference['uz_mm'])
        report['navier'] = {**reference, 'computed_uz_mm': float(center), 'relative_error': error,
                            'tolerance': .01, 'passed': bool(error < .01)}
        assert report['navier']['passed']
    for support in SUPPORTS:
        for axis in ('y', 'z'):
            a = interpolate(coarse, coarse['responses'][support][axis], points)
            b = interpolate(fine, fine['responses'][support][axis], points)
            error = float(np.max(np.linalg.norm(a-b, axis=1))/np.max(np.linalg.norm(b, axis=1)))
            report['mesh_comparison'].append({'support': support, 'axis': axis, 'relative_field_change': error,
                                              'tolerance': .05, 'passed': bool(error < .05)})
    direct = batch_bases(mesh, case, root / 'verification-thickness-6-v6', thickness=6.)
    for support in SUPPORTS:
        for axis in ('y', 'z'):
            base, changed = fine['responses'][support][axis], direct['responses'][support][axis]
            expected = np.array(base['displacements_mm']) * [1, 1, .25]
            actual = np.array(changed['displacements_mm'])
            error = float(np.linalg.norm(actual-expected) / np.linalg.norm(actual))
            stress_error = float(np.linalg.norm(np.array(changed['resultants'])-2*np.array(base['resultants'])) /
                                 np.linalg.norm(changed['resultants']))
            report['thickness_check'].append({'support': support, 'axis': axis, 'relative_displacement_error': error,
                                              'relative_resultants_error': stress_error, 'tolerance': 1e-4,
                                              'passed': bool(max(error, stress_error) < 1e-4)})
    report['passed'] = all(r['passed'] for r in report['thickness_check'] + report['mesh_comparison'])
    save(args.out, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
