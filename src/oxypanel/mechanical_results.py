"""Strict extraction and balances, independent of solver success diagnostics."""
from pathlib import Path
import re
import numpy as np
from .model import InputError
from .mechanical_case import read_json


def finite(values):
    result = np.asarray(values, dtype=float)
    if not np.isfinite(result).all():
        raise InputError('Résultats non finis')
    return result


def von_mises(stress_vectors):
    sx, sy, sz, xy, xz, yz = finite(stress_vectors).T
    return np.sqrt(0.5 * ((sx - sy)**2 + (sy - sz)**2 + (sz - sx)**2) + 3 * (xy**2 + xz**2 + yz**2))


def complete(actual, expected, label):
    if set(actual) != set(map(int, expected)):
        raise InputError(f'{label}: tableau incomplet ou nœuds inattendus')


def aster_table(path, components, expected):
    rows, header = {}, None
    for line in Path(path).read_text().splitlines():
        parts = line.split()
        if parts and parts[0] == 'INTITULE':
            header = parts
            if not all(c in header for c in ('NOEUD', *components)):
                raise InputError('Composantes Code_Aster manquantes')
        elif parts and not line.startswith('#') and header:
            if len(parts) != len(header):
                raise InputError('Ligne Code_Aster tronquée')
            tag = int(parts[header.index('NOEUD')].lstrip('N'))
            if tag in rows:
                raise InputError('Nœud Code_Aster dupliqué')
            rows[tag] = finite([float(parts[header.index(c)].replace('D', 'E')) for c in components]).tolist()
    complete(rows, expected, 'Code_Aster')
    return rows


def calculix_dat(path, expected_nodes, expected_fixed, elements):
    disp, reactions, stresses = {}, {}, {}
    section = None
    for line in Path(path).read_text().splitlines():
        if 'displacements (vx,vy,vz)' in line:
            section = 'u'
        elif 'forces (fx,fy,fz)' in line:
            section = 'rf'
        elif 'stresses (elem, integ.pnt.' in line:
            section = 's'
        elif line.strip():
            words = line.split()
            if section in ('u', 'rf'):
                if len(words) != 4:
                    raise InputError('Table CalculiX tronquée')
                tag = int(words[0])
                rows = disp if section == 'u' else reactions
                if tag in rows:
                    raise InputError('Nœud CalculiX dupliqué')
                rows[tag] = finite(words[1:]).tolist()
            elif section == 's':
                if len(words) < 8:
                    raise InputError('Contraintes CalculiX tronquées')
                key = (int(words[0]), int(words[1]))
                if key in stresses:
                    raise InputError('Point de contrainte dupliqué')
                stresses[key] = finite(words[2:8]).tolist()
    complete(disp, expected_nodes, 'Déplacements CalculiX')
    complete(reactions, expected_fixed, 'Réactions CalculiX')
    if set(stresses) != {(e, p) for e in range(1, elements+1) for p in range(1, 10)}:
        raise InputError('Contraintes S6 incomplètes : neuf points par élément requis')
    return disp, reactions, stresses


def calculix_frd(path):
    """OUTPUT=3D: external nodal forces include loads AND support reactions.

    Expanded nodes retain shell force couples, absent from averaged .dat RF.
    Sum all vectors and r×F to independently test global static equilibrium.
    """
    coords, forces, mode = {}, {}, None
    ended = False
    for line in Path(path).read_text().splitlines():
        if line.startswith('    2C'):
            if coords:
                raise InputError('Coordonnées FRD répétées')
            mode = 'coords'
        elif line.startswith(' -4'):
            mode = line.split()[1]
            if mode == 'FORC' and forces:
                raise InputError('Plusieurs pas FRD non pris en charge')
        elif line.startswith(' -3'):
            mode = None
        elif line.startswith(' 9999'):
            ended = True
        elif line.startswith(' -1') and mode in ('coords', 'FORC'):
            tag = int(line[3:13])
            target = coords if mode == 'coords' else forces
            if tag in target:
                raise InputError('Nœud FRD dupliqué')
            target[tag] = finite([float(line[i:i+12]) for i in (13,25,37)])
    if not ended or not coords or set(coords) != set(forces):
        raise InputError('Fichier FRD absent, incomplet ou tronqué')
    return coords, forces


def calculix_external_forces(path):
    coords, forces = calculix_frd(path)
    return (np.sum(list(forces.values()), axis=0),
            np.sum([np.cross(coords[n], f) for n, f in forces.items()], axis=0))


def expanded_shell_nodes(path):
    """Read CalculiX's explicit S6 → C3D15 node correspondence (panel.12d)."""
    owners = {}
    with Path(path).open() as stream:
        for header in stream:
            if not header.strip():
                continue
            # Clamped S6 edges add rotation constraints after the element connectivity.
            if re.fullmatch(r'\s*a MEAN ROTATION MPC was generated in node\s+\d+\s*', header):
                axis = re.fullmatch(r'\s*about the axis \(([^()]*)\)\s*', stream.readline())
                if not axis or len(finite([float(v) for v in axis[1].split(',')])) != 3:
                    raise InputError('Axe de rotation CalculiX incomplet')
                continue
            if not re.fullmatch(r'\s*ELEMENT\s+\d+ with label "S6\s*" and with nodes:\s*', header):
                raise InputError('Topologie de coque CalculiX non reconnue')
            shell = tuple(map(int, stream.readline().split()))
            if 'C3D15' not in stream.readline():
                raise InputError('Type de coque développée inattendu')
            solid = list(map(int, (stream.readline() + stream.readline()).split()))
            if len(shell) != 6 or len(solid) != 15:
                raise InputError('Topologie développée incomplète')
            # Bottom/top corners, bottom/top edge midpoints, vertical edge midpoints.
            stack = shell[:3] * 2 + shell[3:] * 2 + shell[:3]
            for tag, owner in zip(solid, stack):
                if owners.setdefault(tag, owner) != owner:
                    raise InputError('Nœud développé attribué à deux nœuds de coque')
    return owners


def calculix_support_resultants(path, nodes, constraints, applied):
    # A flat S6 shell is expanded through thickness. Recover force couples at
    # support stacks, rather than using an identity over all internal forces.
    from scipy.spatial import cKDTree
    coords, forces = calculix_frd(path)
    ids = list(nodes)
    xy = np.array([nodes[n][:2] for n in ids])
    topology = Path(path).with_suffix('.12d')
    owners = expanded_shell_nodes(topology) if topology.is_file() else None
    if owners is not None:
        complete(coords, owners, "Nœuds solides du fichier FRD")
    tree = cKDTree(xy) if owners is None else None
    physical = set()
    total = np.zeros(3)
    moment = np.zeros(3)
    tolerance = max(1.,float(np.abs(xy).max())) * 1e-5  # ASCII FRD: six significant digits.
    for tag, position in coords.items():
        if owners is not None:
            node = owners.get(tag)
            if node not in nodes or np.hypot(position[0]-nodes[node][0], position[1]-nodes[node][1]) > tolerance:
                raise InputError('Correspondance topologique incompatible avec les coordonnées FRD')
        else:
            distances, indices = tree.query(position[:2], k=2)
            if distances[0] > tolerance or distances[1] <= 2*distances[0]:
                raise InputError('Correspondance ambiguë des nœuds de coque développés ; précision FRD insuffisante')
            node = ids[indices[0]]
        physical.add(node)
        if str(node) in constraints:
            total += forces[tag]
            moment += np.cross(position,forces[tag])
    complete(physical, nodes, 'Nœuds de coque développés')
    for tag in constraints:
        load = np.array(applied.get(tag,[0,0,0]))
        total -= load
        moment -= np.cross(nodes[int(tag)],load)
    return total,moment


def balance(applied_force, applied_moment, reaction_force, reaction_moment, force_scale, length_scale):
    if not force_scale > 0 or not length_scale > 0:
        raise InputError('Échelles d’équilibre non nulles requises')
    rf = finite(applied_force) + finite(reaction_force)
    rm = finite(applied_moment) + finite(reaction_moment)
    ef = float(np.linalg.norm(rf) / force_scale)
    em = float(np.linalg.norm(rm) / (force_scale * length_scale))
    return {'force_residual_N': rf.tolist(), 'moment_residual_Nmm': rm.tolist(),
            'force_scale_N': float(force_scale), 'moment_scale_Nmm': float(force_scale * length_scale),
            'normalization': 'norme de la traction × aire ; moment : échelle force × diagonale du panneau',
            'relative_force_error': ef, 'relative_moment_error': em,
            'tolerance': 0.01, 'passed': bool(ef <= .01 and em <= .01)}


def normalize(case, mesh, folder, solver):
    folder = Path(folder)
    loads = read_json(folder/'loads.json')
    dest = folder/solver
    nodes = {int(n): v for n,v in mesh['nodes'].items()}
    if solver == 'aster':
        components = ('DX','DY','DZ','DRX','DRY','DRZ')
        disp = aster_table(dest/'aster-displacements.txt', components, nodes)
        reactions = aster_table(dest/'aster-reactions.txt', components, loads['aster_constraints'])
        resultants = aster_table(dest/'aster-resultants.txt', ('NXX','NYY','NXY','MXX','MYY','MXY','QX','QY'), nodes)
        reaction_force = np.sum([r[:3] for r in reactions.values()], axis=0)
        reaction_moment = np.sum([np.cross(nodes[n], r[:3]) + r[3:] for n,r in reactions.items()], axis=0)
        stress_vectors = []
        for r in resultants.values():
            for face in (-1, 1):
                x,y,xy = np.array(r[:3])/case.thickness_mm + face*6*np.array(r[3:6])/case.thickness_mm**2
                stress_vectors.append([x,y,0,xy,0,0])
        stresses = {'components': ['NXX','NYY','NXY','MXX','MYY','MXY','QX','QY'], 'values': resultants,
                    'units': ['N/mm']*3 + ['N']*3 + ['N/mm']*2,
                    'method': 'EFGE_ELNO, moyenne nodale ; contraintes planes reconstruites N/t ± 6M/t² aux deux faces ; repère coque X/Y'}
        displacement = {n: r[:3] for n,r in disp.items()}
        version = re.search(r'##ASTER\s+(\S+)', (dest/'aster-displacements.txt').read_text()).group(1)
    else:
        qnodes = {int(n): v for n,v in read_json(folder/'calculix-nodes.json').items()}
        displacement, reactions, raw = calculix_dat(dest/'panel.dat', qnodes, qnodes, len(mesh['triangles']))
        reaction_force, reaction_moment = calculix_support_resultants(dest/'panel.frd',qnodes,loads['calculix_constraints'],loads['calculix'])
        residuals = []
        for tag, force in reactions.items():
            expected = loads['calculix'].get(str(tag),[0,0,0])
            prescribed = loads['calculix_constraints'].get(str(tag),[])
            residuals.extend(force[d]-expected[d] for d in range(3) if d+1 not in prescribed)
        free_error = float(np.linalg.norm(residuals) / np.linalg.norm(loads['applied_force_N']))
        if free_error > .01:
            raise InputError('Les forces aux degrés de liberté libres ne correspondent pas aux charges appliquées')
        stress_vectors = list(raw.values())
        stresses = {'components': ['sxx','syy','szz','sxy','sxz','syz'], 'units': ['MPa']*6,
                    'values': {f'{e}:{p}': v for (e,p),v in raw.items()},
                    'method': 'S6 développé en C3D15 : neuf points de Gauss par élément, repère global, aucune extrapolation aux faces'}
        nodes = qnodes
        log = (dest/'calculix.log').read_text()
        match = re.search(r'Version\s+([\d.]+)', log, re.I)
        version = match.group(1) if match else 'unreported'
    mises = von_mises(stress_vectors)
    vectors = finite(list(displacement.values()))
    maximum = float(np.max(np.linalg.norm(vectors,axis=1)))
    prescribed = loads[solver+'_constraints']
    dof_values = disp if solver == 'aster' else displacement
    for tag, dofs in prescribed.items():
        for dof in dofs:
            if dof <= len(dof_values[int(tag)]) and abs(dof_values[int(tag)][dof-1]) > 1e-8:
                raise InputError('Déplacement imposé non respecté : modèle singulier ou jeu de données incohérent')
    loads_scale = np.linalg.norm(case.surface_traction()) * mesh['quality']['geometry_area_mm2']
    checks = balance(loads['applied_force_N'], loads['applied_moment_Nmm'], reaction_force, reaction_moment,
                     loads_scale, np.hypot(case.width_mm, case.height_mm))
    warnings = ['Modèle élastique linéaire expérimental ; cadre, fixations, vent réglementaire et résistance non qualifiés.',
                'Les maxima de contraintes dépendent de l’extraction et des singularités ; aucune conclusion de résistance.']
    ratio = float(np.max(np.abs(vectors[:,2])) / case.thickness_mm)
    if ratio > .2:
        warnings.append('Déplacement normal supérieur à 0,2 épaisseur : hypothèse de petits déplacements à examiner ; seuil indicatif non normatif.')
    summary = {'solver_version': version, 'units': 'mm,N,MPa,s', 'coordinates': 'X right, Y up, Z normal',
               'max_displacement_mm': maximum, 'min_uz_mm': float(vectors[:,2].min()), 'max_uz_mm': float(vectors[:,2].max()),
               'normal_displacement_thickness_ratio': ratio, 'mass_kg': loads['mass_kg'],
               'applied_force_N': loads['applied_force_N'], 'applied_moment_Nmm': loads['applied_moment_Nmm'],
               'reaction_force_N': reaction_force.tolist(), 'reaction_moment_Nmm': reaction_moment.tolist(),
               'balance': checks, 'max_von_mises_MPa': float(mises.max()), 'stress_method': stresses['method'],
               'warnings': warnings, 'numerical_status': 'satisfactory' if checks['passed'] else 'insufficient',
               'numerical_scope': 'completeness_finiteness_global_balance_only; convergence requires a study'}
    summary['prescribed_displacements_checked'] = True
    from .mechanical_limits import assess_limits
    summary['model_assessment'] = assess_limits(case.material,case.loads,case.thickness_mm,float(mises.max()),float(np.max(np.abs(vectors[:,2]))))
    if solver == 'calculix':
        summary['free_dof_load_relative_error'] = free_error
        summary['reaction_method'] = 'Somme des forces FRD des nœuds développés aux appuis, couples r×F, retrait des charges appliquées aux appuis'
    fields = {'schema_version': 1, 'nodes_mm': nodes, 'displacements_mm': displacement,
              'reactions_raw': reactions, 'stresses': stresses}
    return summary, fields
