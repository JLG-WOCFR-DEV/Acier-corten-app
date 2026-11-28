"""Read-only display of recorded supports and uniform loads, in mechanical coordinates."""
from collections import Counter
import math
import numpy as np
from .model import InputError


def load_context(case, mesh, recorded, solver, mass):
    support = case['support']
    if support not in ('clamped_bottom', 'clamped_perimeter', 'simply_supported_perimeter'):
        raise InputError('Appui inconnu dans la vue des charges')
    if mesh.get('coordinates') != 'mechanical_y_up':
        raise InputError('Repère du maillage inconnu dans la vue des charges')
    nodes = {int(k): np.array(v, dtype=float) for k, v in mesh['nodes'].items()}
    groups = {k: set(mesh['groups'][k]) for k in ('bottom', 'exterior', 'cutouts')}
    fixed = groups['bottom' if support == 'clamped_bottom' else 'exterior']
    constraints = recorded[f'{solver}_constraints']
    if (not fixed or groups['exterior'] & groups['cutouts'] or
            not groups['bottom'].issubset(groups['exterior']) or
            any(n not in nodes for group in groups.values() for n in group) or
            any(3 not in constraints.get(str(n), []) for n in fixed) or recorded['support'] != support):
        raise InputError('Appuis enregistrés incohérents ou situés sur une découpe intérieure')
    for n in fixed:
        dofs = constraints[str(n)]
        if (support != 'simply_supported_perimeter' and set(dofs) != {1,2,3,4,5,6}) or (support == 'simply_supported_perimeter' and not set(dofs).issubset({1,2,3})):
            raise InputError('Degrés de liberté incompatibles avec l’appui déclaré')
    if any(v.shape != (3,) or not np.isfinite(v).all() for v in nodes.values()):
        raise InputError('Coordonnées d’appui non finies')
    triangles = mesh['triangles']
    edges = Counter(tuple(sorted((a, b))) for tri in triangles for a, b in zip(tri, tri[1:] + tri[:1]))
    supported = [edge for edge, count in edges.items() if count == 1 and all(n in fixed for n in edge)]
    if not supported or {n for edge in supported for n in edge} != fixed:
        raise InputError('Groupe d’appui absent des bords du maillage')
    # Perimeter supports in this scope lie on the original rectangle, never on a hole.
    w, h = case['width_mm'], case['height_mm']
    for a, b in supported:
        p, q = nodes[a], nodes[b]
        outer = any(abs(p[axis]-value) < 1e-7 and abs(q[axis]-value) < 1e-7
                    for axis, value in ((0, 0), (0, w), (1, 0), (1, h)))
        if not outer or (support == 'clamped_bottom' and (abs(p[1]) > 1e-7 or abs(q[1]) > 1e-7)):
            raise InputError('Appui hors du pourtour extérieur')
    centers, areas = [], []
    for tri in triangles:
        a, b, c = (nodes[n] for n in tri)
        area = float(np.linalg.norm(np.cross(b-a, c-a))/2)
        if not math.isfinite(area) or area <= 0:
            raise InputError('Triangle dégénéré dans la vue des charges')
        centers.append((a+b+c)/3)
        areas.append(area)
    centers, areas = np.array(centers), np.array(areas)
    centroid = np.average(centers, axis=0, weights=areas)
    # At most nine arrows, always at triangle centroids on metal. No grid inside holes.
    chosen = [int(np.argmin(np.linalg.norm(centers-centroid, axis=1)))]
    distance = np.full(len(centers), np.inf)
    for _ in range(min(9, len(centers))-1):
        distance = np.minimum(distance, np.linalg.norm(centers-centers[chosen[-1]], axis=1))
        distance[chosen] = -1
        chosen.append(int(np.argmax(distance)))
    pressure = case['loads']['pressure_MPa']
    gravity = np.array(case['loads']['gravity_m_s2'], dtype=float)
    if not math.isfinite(pressure) or gravity.shape != (3,) or not np.isfinite(gravity).all():
        raise InputError('Charge non finie dans la vue 3D')
    pressure_force = np.array([0., 0., pressure*areas.sum()])
    gravity_force = mass*gravity
    if not np.allclose(pressure_force+gravity_force, recorded['applied_force_N'], rtol=1e-7, atol=1e-10):
        raise InputError('Résultante affichée différente des charges enregistrées')
    anchors = [{'position_mm':nodes[n].tolist(), 'dofs':constraints[str(n)]} for n in sorted(fixed)
               if support == 'simply_supported_perimeter' and constraints[str(n)] != [3]]
    return {'status':'available', 'coordinates':'mechanical_y_up', 'support':support,
            'support_segments_mm':[[nodes[a].tolist(),nodes[b].tolist()] for a,b in supported],
            'anchors':anchors, 'pressure_MPa':pressure, 'pressure_force_N':pressure_force.tolist(),
            'pressure_points_mm':centers[chosen].tolist() if pressure else [],
            'gravity_m_s2':gravity.tolist(), 'gravity_force_N':gravity_force.tolist(),
            'centroid_mm':centroid.tolist(), 'applied_force_N':list(recorded['applied_force_N']),
            'symbol_convention':'undeformed_reference_schematic_lengths',
            'source':'case + mesh groups + recorded decks/loads.json'}
