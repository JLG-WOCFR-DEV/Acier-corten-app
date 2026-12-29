"""Bounded convergence, analytical reference and comparisons at physical positions."""
from pathlib import Path
import math
import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.strtree import STRtree
from .mechanical_case import read_json, write_json, file_digest
from .model import InputError


TOLERANCES = {'balance': .01, 'convergence': .01, 'comparison': .05, 'analytical': .05}


def relative_change(a, b):
    scale = max(abs(a), abs(b))
    return abs(a-b) / scale if scale else 0.


def sample_positions(case, geometry, meshed=None):
    # Mesh-independent, including the centre and free edge of the cantilever.
    return [[float(x), float(y)] for y in np.linspace(0, case.height_mm, 13)
            for x in np.linspace(0, case.width_mm, 13)
            if geometry.covers(Point(x, case.height_mm-y))
            and (meshed is None or meshed.covers(Point(x, case.height_mm-y)))]


def sample_fields(mesh, fields, points):
    """Linear barycentric displacement on the shell mid-surface.

    The 3D probe repeats these weights in mesh coordinates. A point outside
    every triangle, including a hole, is refused. Stress is not sampled here.
    """
    nodes = {int(k): v for k,v in fields['nodes_mm'].items()}
    u = {int(k): v for k,v in fields['displacements_mm'].items()}
    triangles = mesh['triangles']
    polygons = [Polygon([nodes[n][:2] for n in tri]) for tri in triangles]
    tree = STRtree(polygons)
    result = []
    for xy in points:
        point = Point(xy)
        candidates = tree.query(point.buffer(1e-7))
        value = None
        for index in candidates:
            if polygons[index].buffer(1e-7).covers(point):
                tri = triangles[index]
                matrix = np.array([[nodes[n][0], nodes[n][1], 1] for n in tri]).T
                weights = np.linalg.solve(matrix, [*xy, 1])
                value = (weights @ np.array([u[n] for n in tri])).tolist()
                break
        if value is None:
            raise InputError(f'Point physique non couvert par le maillage : {xy}')
        result.append({'xy_mm': xy, 'u_mm': value})
    return result


def navier_reference(case, geometry):
    """Kirchhoff thin rectangular plate, uniform transverse traction, simply supported.

    Double odd sine series at centre. Finite tail comparison is reported, not hidden.
    """
    if case.support != 'simply_supported_perimeter' or not geometry.equals(box(0,0,case.width_mm,case.height_mm)):
        return None
    traction = case.surface_traction()
    if traction[0] or traction[1] or min(case.width_mm, case.height_mm) / case.thickness_mm < 20:
        return {'applicable': False, 'reason': 'Référence limitée à la plaque mince pleine, traction normale seule, côté/épaisseur ≥ 20'}
    a,b = case.width_mm,case.height_mm
    D = case.material.E_MPa * case.thickness_mm**3 / (12*(1-case.material.poisson**2))
    def series(limit):
        values = range(1,limit+1,2)
        return 16*traction[2]/(math.pi**6*D)*math.fsum(
            (-1)**((m-1)//2+(n-1)//2) / (m*n*((m/a)**2+(n/b)**2)**2) for m in values for n in values)
    first, second = series(49), series(99)
    return {'applicable': True, 'centre_mm': [a/2,b/2], 'uz_mm': second, 'odd_term_maxima': [49,99],
            'series_relative_change': relative_change(first,second),
            'series_converged': relative_change(first,second) <= 1e-5,
            'theory': 'Navier, Kirchhoff-Love, élastique isotrope, plaque mince simplement appuyée, pression uniforme sur métal plein'}


def check_analytical(reference, samples):
    if not reference or not reference.get('applicable'):
        return reference
    values = [row['u_mm'][2] for row in samples if row['xy_mm'] == reference['centre_mm']]
    if len(values) != 1:
        raise InputError('Échantillon central absent')
    error = relative_change(values[0], reference['uz_mm'])
    return {**reference, 'computed_uz_mm': values[0], 'relative_error': error,
            'passed': bool(reference['series_converged'] and error <= TOLERANCES['analytical'])}


def verified_json(folder, filename):
    """Every study consumer validates the recorded files before trusting results."""
    folder = Path(folder)
    manifest = read_json(folder/'manifest.json')
    for relative, expected in manifest['files'].items():
        path = folder/relative
        if path.resolve().is_relative_to(folder.resolve()) is False or file_digest(path) != expected:
            raise InputError(f'Artefact modifié depuis le calcul : {relative}')
    if filename not in manifest['files']:
        raise InputError('Résumé absent du manifeste')
    return read_json(folder/filename)


def compare_studies(folder_a, folder_b, out):
    from .physical_compatibility import study_compatibility
    a,b = (verified_json(folder,'study.json') for folder in (folder_a,folder_b))
    compatibility=study_compatibility(folder_a,a,folder_b,b)
    if not a['runs'] or not b['runs']:
        raise InputError('Étude sans calcul exploitable')
    ar,br = a['runs'][-1], b['runs'][-1]
    if ar['execution_status'] != 'completed' or br['execution_status'] != 'completed':
        raise InputError('Dernier niveau inachevé ; comparaison refusée')
    sa = read_json(Path(folder_a)/ar['directory']/'samples.json')
    sb = read_json(Path(folder_b)/br['directory']/'samples.json')
    if [x['xy_mm'] for x in sa] != [x['xy_mm'] for x in sb]:
        raise InputError('Positions de comparaison différentes')
    ua,ub = np.array([x['u_mm'] for x in sa]),np.array([x['u_mm'] for x in sb])
    scale = max(float(np.max(np.linalg.norm(ua,axis=1))),float(np.max(np.linalg.norm(ub,axis=1))))
    field_error = float(np.max(np.linalg.norm(ua-ub,axis=1)) / scale) if scale else 0.
    characteristic = relative_change(ar['results']['max_displacement_mm'],br['results']['max_displacement_mm'])
    satisfactory = a['numerical_status'] == b['numerical_status'] == 'satisfactory'
    report = {'schema_version': 1, 'physical_sha256': a['physical_sha256'], 'studies': [str(Path(folder_a).resolve()),str(Path(folder_b).resolve())],
              'physical_compatibility':compatibility,
              'solvers': [a['solver'],b['solver']], 'characteristic_relative_error': characteristic,
              'common_positions': len(sa), 'max_field_difference_over_peak': field_error, 'tolerance': .05,
              'interpolation': 'linéaire par triangle sur les déplacements des sommets ; mêmes positions physiques',
              'numerical_status': 'satisfactory' if satisfactory and max(characteristic,field_error) <= .05 else 'insufficient',
              'qualification_status': 'not_evaluated', 'studies_converged': satisfactory}
    out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    write_json(out/'comparison.json',report)
    write_json(out/'samples.json', {'a':sa,'b':sb})
    return report
