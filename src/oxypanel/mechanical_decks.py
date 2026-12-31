"""Equivalent uniform surface tractions, explicit supports, shared case contract."""
from pathlib import Path
from collections import Counter
import numpy as np

from .failure_diagnostics import MechanicalFailure, restraint_failure
from .mechanical_case import write_json
from .model import InputError
from .units import mass_kg


def quadratic_mesh(nodes, triangles):
    expanded = dict(nodes)
    midpoints = {}
    cells = []
    next_id = max(nodes) + 1
    for triangle in triangles:
        mids = []
        for a, b in zip(triangle, triangle[1:] + triangle[:1]):
            edge = tuple(sorted((a, b)))
            if edge not in midpoints:
                midpoints[edge] = next_id
                expanded[next_id] = ((np.array(nodes[a]) + nodes[b]) / 2).tolist()
                next_id += 1
            mids.append(midpoints[edge])
        cells.append(triangle + mids)
    return expanded, cells, midpoints


def nodal_tractions(nodes, triangles, traction, quadratic=False):
    forces = {}
    for triangle in triangles:
        a, b, c = (np.array(nodes[n]) for n in triangle[:3])
        area = np.linalg.norm(np.cross(b-a, c-a)) / 2
        # Integrated quadratic triangle shape functions: corners=0, midsides=A/3.
        selected = triangle[3:] if quadratic else triangle
        for n in selected:
            forces.setdefault(n, np.zeros(3))
            forces[n] += np.array(traction) * area / 3
    return {str(n): v.tolist() for n, v in forces.items()}


def constraint_rows(case, nodes, groups, midpoints=None, boundary_edges=None):
    fixed = set(groups['bottom' if case.support == 'clamped_bottom' else 'exterior'])
    if not fixed:
        raise InputError('Groupe d’appui vide')
    if midpoints:
        fixed.update(tag for edge, tag in midpoints.items()
                     if edge in boundary_edges and all(n in fixed for n in edge))
    if case.support != 'simply_supported_perimeter':
        return {n: (1, 2, 3, 4, 5, 6) for n in sorted(fixed)}
    anchor = min(nodes, key=lambda n: np.linalg.norm(nodes[n]))
    roller = min(nodes, key=lambda n: np.linalg.norm(np.array(nodes[n]) - [case.width_mm, 0, 0]))
    constraints = {n: (3,) for n in sorted(fixed)}
    constraints[anchor] = (1, 2, 3)
    constraints[roller] = (2, 3)
    return constraints


def check_restraint(nodes, triangles, constraints):
    """Refuse a panel in several pieces, or free to move as a rigid body, before any solver runs.

    An iterative solver can return finite displacements for such a model without any warning.
    """
    from scipy.sparse import coo_matrix  # Loaded on use: opening a project does not need it.
    from scipy.sparse.csgraph import connected_components

    edges = {}
    for i, triangle in enumerate(triangles):
        for a, b in zip(triangle, triangle[1:] + triangle[:1]):
            edges.setdefault((min(a, b), max(a, b)), []).append(i)
    pairs = np.array([(owners[0], other) for owners in edges.values() for other in owners[1:]], dtype=int).reshape(-1, 2)
    graph = coo_matrix((np.ones(len(pairs)), pairs.T), shape=(len(triangles), len(triangles)))
    if connected_components(graph, directed=False)[0] != 1 or {n for t in triangles for n in t} != set(nodes):
        raise MechanicalFailure(restraint_failure('pieces'))
    points = np.array(list(nodes.values()), dtype=float)
    centre, scale = points.mean(axis=0), np.ptp(points, axis=0).max()
    rows = []
    for n, dofs in constraints.items():
        x, y, z = (np.array(nodes[n]) - centre) / scale
        # Displacement of the node under three translations then three rotations of the whole panel.
        motion = np.array([[1, 0, 0, 0, z, -y], [0, 1, 0, -z, 0, x], [0, 0, 1, y, -x, 0],
                           [0, 0, 0, 1, 0, 0], [0, 0, 0, 0, 1, 0], [0, 0, 0, 0, 0, 1]])
        rows.extend(motion[d-1] for d in dofs)
    strengths = np.linalg.svd(np.array(rows), compute_uv=False)
    if len(strengths) < 6 or strengths[5] <= 1e-6 * strengths[0]:
        raise MechanicalFailure(restraint_failure('supports'))


def write_case_decks(case, mesh, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    if not mesh['quality']['passed_basic_checks'] or mesh.get('coordinates') != 'mechanical_y_up':
        raise InputError('Maillage mécanique non accepté')
    nodes = {int(k): v for k, v in mesh['nodes'].items()}
    triangles = mesh['triangles']
    groups = mesh['groups']
    if (set(groups['exterior']) & set(groups['cutouts']) or
            not set(groups['bottom']).issubset(groups['exterior']) or
            not all(n in nodes for group in groups.values() for n in group)):
        raise InputError('Groupes de bords incohérents ou appuis sur une découpe intérieure')
    qnodes, qtriangles, midpoints = quadratic_mesh(nodes, triangles)
    traction = case.surface_traction()
    linear_forces = nodal_tractions(nodes, triangles, traction)
    quadratic_forces = nodal_tractions(qnodes, qtriangles, traction, True)
    constraints = constraint_rows(case, nodes, mesh['groups'])
    check_restraint(nodes, triangles, constraints)
    counts = Counter(tuple(sorted((a, b))) for tri in triangles for a, b in zip(tri, tri[1:] + tri[:1]))
    boundary_edges = {edge for edge, count in counts.items() if count == 1}
    qconstraints = constraint_rows(case, qnodes, mesh['groups'], midpoints, boundary_edges)
    total_force = np.sum(list(linear_forces.values()), axis=0)
    total_moment = np.sum([np.cross(nodes[int(n)], force) for n, force in linear_forces.items()], axis=0)
    meta = {'schema_version': 1, 'units': 'mm,N,MPa,s', 'traction_N_mm2': traction,
            'applied_force_N': total_force.tolist(), 'applied_moment_Nmm': total_moment.tolist(),
            'origin_mm': [0, 0, 0], 'support': case.support,
            'mass_kg': mass_kg(mesh['quality']['geometry_area_mm2'], case.thickness_mm, case.material.density_kg_m3),
            'aster_constraints': {str(k): list(v) for k, v in constraints.items()},
            'calculix_constraints': {str(k): list(v) for k, v in qconstraints.items()}}
    write_json(out/'loads.json', {'aster': linear_forces, 'calculix': quadratic_forces, **meta})
    write_json(out/'calculix-nodes.json', qnodes)
    rows = ['*HEADING', 'Acier-corten experimental linear plate', '*NODE,NSET=ALLN']
    rows += [f'{n}, ' + ', '.join(f'{x:.14g}' for x in p) for n, p in qnodes.items()]
    rows += ['*ELEMENT,TYPE=S6,ELSET=PLATE']
    rows += [f'{i}, ' + ', '.join(map(str, tri)) for i, tri in enumerate(qtriangles, 1)]
    rows += ['*NSET,NSET=FIXED']
    fixed = list(qconstraints)
    rows += [', '.join(map(str, fixed[i:i+12])) for i in range(0, len(fixed), 12)]
    rows += ['*MATERIAL,NAME=STEEL', '*ELASTIC', f'{case.material.E_MPa:.14g}, {case.material.poisson:.14g}',
             '*SHELL SECTION,ELSET=PLATE,MATERIAL=STEEL', f'{case.thickness_mm:.14g}', '*BOUNDARY']
    rows += [f'{n}, {dof}, {dof}' for n, dofs in qconstraints.items() for dof in dofs]
    rows += ['*STEP', '*STATIC', '*CLOAD']
    rows += [f'{n}, {i+1}, {value:.14g}' for n, f in quadratic_forces.items() for i, value in enumerate(f) if value]
    rows += ['*NODE PRINT,NSET=ALLN', 'U', '*NODE PRINT,NSET=ALLN', 'RF', '*EL PRINT,ELSET=PLATE', 'S',
             '*NODE FILE,OUTPUT=3D', 'U,RF', '*END STEP']
    (out/'panel.inp').write_text('\n'.join(rows)+'\n')
    mail = ['TITRE', 'Acier-corten experimental linear plate', 'FINSF', 'COOR_3D']
    mail += [f'N{n} ' + ' '.join(f'{x:.14g}' for x in p) for n, p in nodes.items()]
    mail += ['FINSF', 'TRIA3']
    mail += [f'M{i} ' + ' '.join(f'N{n}' for n in tri) for i, tri in enumerate(triangles, 1)]
    mail += ['FINSF', 'GROUP_MA', 'PLATE'] + [f'M{i}' for i in range(1,len(triangles)+1)]
    mail += ['FINSF', 'GROUP_NO', 'ALLN'] + [f'N{n}' for n in nodes]
    mail += ['FINSF', 'GROUP_NO', 'FIXED'] + [f'N{n}' for n in constraints]
    mail += ['FINSF', 'FIN']
    (out/'panel.mail').write_text('\n'.join(mail)+'\n')
    components = ('DX', 'DY', 'DZ', 'DRX', 'DRY', 'DRZ')
    boundary = ',\n'.join("_F(NOEUD='N%d', %s)" % (n, ', '.join(components[d-1]+'=0.' for d in dofs)) for n, dofs in constraints.items())
    loads = ',\n'.join("_F(NOEUD='N%s', FX=%.14g, FY=%.14g, FZ=%.14g)" % (n, *values) for n, values in linear_forces.items())
    if case.aster_postprocessing == 'force':
        supports = f"load = AFFE_CHAR_MECA(MODELE=model, DDL_IMPO=({boundary},), FORCE_NODALE=({loads},))"
        solving = "EXCIT=_F(CHARGE=load), SOLVEUR=_F(METHODE='MUMPS', POSTTRAITEMENTS='FORCE', RESI_RELA=1e-6)"
    else:
        # The direct solver refused the Ramures panels (FACTOR_57, then FACTOR_11). Supports by exact
        # elimination leave a positive definite system, solved to a stricter residual by conjugate gradient.
        # See docs/mechanics/ASTER_ITERATIVE_V1.md.
        supports = (f"load = AFFE_CHAR_MECA(MODELE=model, FORCE_NODALE=({loads},))\n"
                    f"fixed = AFFE_CHAR_CINE(MODELE=model, MECA_IMPO=({boundary},))")
        solving = ("EXCIT=(_F(CHARGE=load), _F(CHARGE=fixed)), SOLVEUR=_F(METHODE='GCPC', PRE_COND='LDLT_DP', "
                   "RENUM='METIS', RESI_RELA=1e-10, NMAX_ITER=1000)")
    comm = f'''DEBUT()
mesh = LIRE_MAILLAGE(FORMAT='ASTER', UNITE=20)
model = AFFE_MODELE(MAILLAGE=mesh, AFFE=_F(GROUP_MA='PLATE', PHENOMENE='MECANIQUE', MODELISATION='DKT'))
steel = DEFI_MATERIAU(ELAS=_F(E={case.material.E_MPa!r}, NU={case.material.poisson!r}))
mat = AFFE_MATERIAU(MAILLAGE=mesh, AFFE=_F(TOUT='OUI', MATER=steel))
shell = AFFE_CARA_ELEM(MODELE=model, COQUE=_F(GROUP_MA='PLATE', EPAIS={case.thickness_mm!r}))
{supports}
res = MECA_STATIQUE(MODELE=model, CHAM_MATER=mat, CARA_ELEM=shell, {solving})
res = CALC_CHAMP(reuse=res, RESULTAT=res, FORCE='REAC_NODA', CONTRAINTE='EFGE_ELNO')
disp = POST_RELEVE_T(ACTION=_F(INTITULE='displacements', OPERATION='EXTRACTION', RESULTAT=res, NOM_CHAM='DEPL', GROUP_NO='ALLN', NOM_CMP=('DX','DY','DZ','DRX','DRY','DRZ')))
reac = POST_RELEVE_T(ACTION=_F(INTITULE='reactions', OPERATION='EXTRACTION', RESULTAT=res, NOM_CHAM='REAC_NODA', GROUP_NO='FIXED', NOM_CMP=('DX','DY','DZ','DRX','DRY','DRZ')))
stress = POST_RELEVE_T(ACTION=_F(INTITULE='resultants', OPERATION='EXTRACTION', RESULTAT=res, NOM_CHAM='EFGE_ELNO', GROUP_NO='ALLN', NOM_CMP=('NXX','NYY','NXY','MXX','MYY','MXY','QX','QY')))
IMPR_TABLE(TABLE=disp, UNITE=80, FORMAT='TABLEAU')
IMPR_TABLE(TABLE=reac, UNITE=81, FORMAT='TABLEAU')
IMPR_TABLE(TABLE=stress, UNITE=82, FORMAT='TABLEAU')
FIN()
'''
    (out/'panel.comm').write_text(comm)
    (out/'panel.export').write_text(f'''P actions make_etude
P version stable
P mode interactif
P memory_limit {max(256, case.resources.memory_mb - 512)}
P time_limit {max(1, int(case.resources.timeout_seconds - 15))}
F comm panel.comm D 1
F mmed panel.mail D 20
F mess panel.mess R 6
F libr aster-displacements.txt R 80
F libr aster-reactions.txt R 81
F libr aster-resultants.txt R 82
''')
    write_json(out/'case.json', case.to_dict())
    return meta
