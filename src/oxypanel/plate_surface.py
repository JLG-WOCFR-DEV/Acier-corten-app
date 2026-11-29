"""Experimental solid surface: actual nodal vectors, no invented displacement field."""
import math
import re
from .model import InputError
from .plate_time_history import history_deck


def surface_deck(topology, elements):
    text = history_deck(topology, elements)
    nodes = sorted(topology['nodes'])
    group = '*NSET, NSET=ALLNODES\n' + '\n'.join(
        ', '.join(map(str, nodes[i:i+12])) for i in range(0, len(nodes), 12)) + '\n'
    text = text.replace('*STEP, INC=200\n', group + '*STEP, INC=200\n', 1)
    return text.replace('*END STEP\n',
        '*NODE PRINT, NSET=ALLNODES, GLOBAL=YES, FREQUENCY=1\nU\n*END STEP\n')


HEADER = re.compile(r'^\s*displacements \(vx,vy,vz\) for set ALLNODES and time\s+(\S+)\s*$')


def split_displacements(text, topology):
    """Remove only the explicit ALLNODES blocks; preserve historical reader input."""
    blocks = {}
    current = None
    rest = []
    for line in text.splitlines():
        if 'for set' in line:
            current = None
            match = HEADER.match(line)
            if match:
                try:
                    time = float(match[1].replace('D', 'E'))
                except ValueError as exc:
                    raise InputError('Instant nodal invalide') from exc
                if not math.isfinite(time) or not 0 < time <= 2 or time in blocks:
                    raise InputError('Instant nodal invalide ou dupliqué')
                current = blocks[time] = {}
                continue
        if current is None:
            rest.append(line)
        elif line.strip():
            try:
                words = line.split()
                if len(words) != 4:
                    raise ValueError()
                node = int(words[0])
                vector = [float(w.replace('D', 'E')) for w in words[1:]]
            except ValueError as exc:
                raise InputError('Déplacement nodal tronqué') from exc
            if node in current or not all(math.isfinite(v) for v in vector):
                raise InputError('Nœud dupliqué ou déplacement non fini')
            current[node] = vector
    if 1. not in blocks or 2. not in blocks:
        raise InputError('Charge ou décharge nodale absente')
    if any(set(rows) != set(topology['nodes']) for rows in blocks.values()):
        raise InputError('Champ nodal incomplet ou nœud inattendu')
    return '\n'.join(rest), blocks


# C3D20 faces: four cyclic corners, followed by their four midsides.
FACES = ((0,3,2,1,11,10,9,8), (4,5,6,7,12,13,14,15),
         (0,1,5,4,8,17,12,16), (1,2,6,5,9,18,13,17),
         (2,3,7,6,10,19,14,18), (3,0,4,7,11,16,15,19))
TRIANGLES = ((0,4,7), (4,1,5), (5,2,6), (6,3,7), (4,5,6), (4,6,7))


def surface_mesh(topology):
    faces = {}
    for conn in topology['elements']:
        if len(conn) != 20 or len(set(conn)) != 20:
            raise InputError('Connectivité C3D20 invalide')
        for positions in FACES:
            face = [conn[i] for i in positions]
            key = tuple(sorted(face[:4]))
            faces.setdefault(key, []).append(face)
    if any(len(v) > 2 or (len(v) == 2 and set(v[0]) != set(v[1])) for v in faces.values()):
        raise InputError('Faces non conformes')
    boundary = [v[0] for v in faces.values() if len(v) == 1]
    triangles = [[face[i] for i in triangle] for face in boundary for triangle in TRIANGLES]
    nodes = sorted({n for face in boundary for n in face})
    index = {n:i for i,n in enumerate(nodes)}
    return {'node_ids': nodes, 'positions_mm': [topology['nodes'][n] for n in nodes],
            'triangles': [[index[n] for n in tri] for tri in triangles],
            'face_count': len(boundary),
            'representation': 'faceted Q8 boundary using all eight existing face nodes; no quadratic interpolation'}


def payload(topology, phases, blocks, provenance):
    times = [p['time'] for p in phases]
    if sorted(blocks) != times:
        raise InputError('Instants nodaux incompatibles avec les autres champs')
    for phase in phases:
        rows = blocks[phase['time']]
        if any(abs(rows[n][2] - z) > 1e-12 for n,z in zip(topology['probes'], phase['probe_z_mm'])):
            raise InputError('Sondes incompatibles avec le champ complet')
        if any(abs(v) > 1e-12 for n in topology['root'] for v in rows[n]):
            raise InputError('Déplacement sur un appui fixe')
    surface = surface_mesh(topology)
    states = []
    for time, name in ((1., 'loaded'), (2., 'unloaded')):
        rows = blocks[time]
        states.append({'time': time, 'phase': name,
                       'pressure_MPa': topology['pressure_MPa'] if time == 1 else 0.,
                       'displacements_mm': [rows[n] for n in surface['node_ids']],
                       'max_surface_displacement_mm': max(math.dist(rows[n], (0,0,0)) for n in surface['node_ids']),
                       'center_midplane_z_mm': rows[topology['center']][2]})
    return {'schema_version': 1, 'kind': 'ExperimentalSolidSurface', 'read_only': True,
            'spatial_convergence_status': 'not_converged', 'qualification_status': 'not_evaluated',
            'scope': 'fictitious 20 x 20 x 1 mm solid plate; small strains; not a qualified garden panel',
            'units': {'positions': 'mm', 'displacements': 'mm', 'pressure': 'MPa'},
            'material': topology['material'], 'surface': surface, 'states': states,
            'computed_times': times, 'full_node_count': len(topology['nodes']),
            'stress_mapping': 'none; integration-point stresses are not surface nodal values',
            'provenance': provenance}
