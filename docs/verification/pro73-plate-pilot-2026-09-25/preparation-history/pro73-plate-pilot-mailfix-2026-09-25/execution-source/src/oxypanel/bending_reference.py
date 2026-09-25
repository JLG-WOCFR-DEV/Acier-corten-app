"""Experimental pure bending of a fictitious rectangular strip, then unloading.

This reference is deliberately separate from the production plate/shell adapters.
Units: mm, N, MPa. A positive end moment about Y gives negative displacement Z.
"""
from dataclasses import asdict, dataclass
import math
import re

from .model import InputError


@dataclass(frozen=True)
class Strip:
    length_mm: float = 20.0
    width_mm: float = 5.0
    thickness_mm: float = 1.0
    young_MPa: float = 210_000.0
    yield_MPa: float = 250.0

    def __post_init__(self):
        for key, value in asdict(self).items():
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise InputError(f'{key} doit être un nombre fini strictement positif')
        # Bound this laboratory reference, not the production material catalogue.
        if not (1 <= self.length_mm <= 100 and .1 <= self.width_mm <= 20
                and .1 <= self.thickness_mm <= 10 and 1_000 <= self.young_MPa <= 1_000_000
                and 1 <= self.yield_MPa <= 1_000):
            raise InputError('Dimensions ou matière hors du domaine de la référence expérimentale')

    @property
    def inertia_mm4(self):
        return self.width_mm * self.thickness_mm**3 / 12

    @property
    def yield_moment_Nmm(self):
        return self.yield_MPa * self.width_mm * self.thickness_mm**2 / 6


def reference(strip, moment_Nmm):
    """Integrate an elastic-perfectly-plastic section, then unload elastically.

    Only monotonic loading from a virgin state, |M| < 1.5 My, small rotation.
    The curvature reported is w''; M_y = -E I w'' in the elastic range.
    """
    if isinstance(moment_Nmm, bool) or not isinstance(moment_Nmm, (int, float)) or not math.isfinite(moment_Nmm):
        raise InputError('Le moment doit être un nombre fini signé')
    m = abs(moment_Nmm) / strip.yield_moment_Nmm
    if m >= 1.5:
        raise InputError('Moment plastique atteint : aucune courbure finie dans cette référence')
    ky = 2 * strip.yield_MPa / (strip.young_MPa * strip.thickness_mm)
    r = m if m <= 1 else 1 / math.sqrt(3 - 2*m)
    curvature = -math.copysign(ky*r, moment_Nmm)
    if abs(curvature) * strip.length_mm > .1:
        raise InputError('Rotation supérieure à 0,1 rad : hors du protocole de petite rotation')
    residual = 0.0 if m <= 1 else curvature + moment_Nmm / (strip.young_MPa * strip.inertia_mm4)
    return {
        'kind': 'analytical_reference_not_solver_result',
        'moment_y_Nmm': moment_Nmm, 'yield_moment_Nmm': strip.yield_moment_Nmm,
        'plastic_moment_Nmm': 1.5 * strip.yield_moment_Nmm,
        'curvature_per_mm': curvature, 'residual_curvature_per_mm': residual,
        'tip_z_mm': curvature * strip.length_mm**2 / 2,
        'residual_tip_z_mm': residual * strip.length_mm**2 / 2,
        'yield_tip_scale_mm': ky * strip.length_mm**2 / 2,
        'surface_yielded': m > 1,
    }


def section_stress(strip, moment_Nmm, z_mm, *, unloaded=False):
    if (isinstance(z_mm, bool) or not isinstance(z_mm, (int, float)) or not math.isfinite(z_mm)
            or abs(z_mm) > strip.thickness_mm/2):
        raise InputError('Position hors de l’épaisseur')
    ref = reference(strip, moment_Nmm)
    trial = -strip.young_MPa * ref['curvature_per_mm'] * z_mm
    peak = max(-strip.yield_MPa, min(strip.yield_MPa, trial))
    return peak - moment_Nmm*z_mm/strip.inertia_mm4 if unloaded else peak


# C3D20R: corners, lower/upper horizontal midsides, vertical midsides.
# CalculiX 2.20 manual, figure 60, sections 6.2.4/6.2.5.
OFFSETS = ((0,0,0),(2,0,0),(2,2,0),(0,2,0),(0,0,2),(2,0,2),(2,2,2),(0,2,2),
           (1,0,0),(2,1,0),(1,2,0),(0,1,0),(1,0,2),(2,1,2),(1,2,2),(0,1,2),
           (0,0,1),(2,0,1),(2,2,1),(0,2,1))


def section_quadrature(strip, moment_Nmm, layers):
    """Independent section integration with two Gauss points per layer.

    This isolates quadrature error in the 1-D section hypothesis. It is not
    a 3-D FE solution: no transverse stress or end effect is represented.
    """
    ref = reference(strip, moment_Nmm)
    if type(layers) is not int or layers < 2 or layers > 256 or layers % 2:
        raise InputError('Nombre pair de couches requis, entre 2 et 256')
    thickness = strip.thickness_mm
    points = [(thickness*(-.5+(i+.5)/layers+sign/(2*layers*math.sqrt(3))),
               thickness/(2*layers)) for i in range(layers) for sign in (-1,1)]
    def moment_at(curvature):
        return strip.width_mm * sum(max(-strip.yield_MPa, min(strip.yield_MPa,
                                      strip.young_MPa*curvature*z))*z*w for z,w in points)
    lower, upper = 0., strip.yield_MPa/(strip.young_MPa*min(abs(z) for z,_ in points))*1.01
    for _ in range(64):
        middle = (lower+upper)/2
        if moment_at(middle) < abs(moment_Nmm):
            lower = middle
        else:
            upper = middle
    curvature = -math.copysign((lower+upper)/2, moment_Nmm) if moment_Nmm else 0.
    residual = curvature + moment_Nmm/(strip.young_MPa*strip.inertia_mm4) if ref['surface_yielded'] else 0.
    return {'kind':'section_quadrature_not_3d_solver', 'layers':layers,
            'tip_z_mm':curvature*strip.length_mm**2/2,
            'residual_tip_z_mm':residual*strip.length_mm**2/2,
            'integrated_moment_Nmm':math.copysign(moment_at(abs(curvature)),moment_Nmm),
            'reference':ref}


def deck(strip, moment_Nmm, mesh, *, root_vertical='midline'):
    """Plane-end pure moment, no rigid-body constraint on transverse end motion.

    u_x(end,z) = z/lever * u_x(master); lever=1 mm. The conjugate nodal
    force is M_y/lever. Root axial forces permit an independent moment check.
    Lateral contraction is free except the symmetry plane y=0. Root z=0
    line fixes vertical translation; its axial plane fixes root rotation.
    The explicit 'center' diagnostic keeps only the central vertical pin;
    the symmetry and axial planes still remove all rigid-body modes.
    """
    reference(strip, moment_Nmm)  # Refuse invalid load before mesh generation.
    if root_vertical not in ('midline','center'):
        raise InputError('Appui vertical expérimental inconnu')
    if (not isinstance(mesh, (list, tuple)) or len(mesh) != 3
            or any(type(n) is not int or n < 2 or n % 2 for n in mesh)
            or math.prod(mesh) > 4096):
        raise InputError('Maillage pair de 2 à 4 096 éléments au total requis')
    nx, ny, nz = mesh
    keys, elements = {}, []
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                conn = []
                for dx, dy, dz in OFFSETS:
                    key = (2*i+dx, 2*j+dy, 2*k+dz)
                    if key not in keys:
                        keys[key] = len(keys)+1
                    conn.append(keys[key])
                elements.append(conn)
    nodes = {n: (strip.length_mm*i/(2*nx), strip.width_mm*(j/(2*ny)-.5),
                 strip.thickness_mm*(k/(2*nz)-.5)) for (i,j,k), n in keys.items()}
    root = [n for (i,j,k), n in keys.items() if i == 0]
    root_z = [n for (i,j,k), n in keys.items()
              if i == 0 and k == nz and (root_vertical == 'midline' or j == ny)]
    symmetry = [n for (i,j,k), n in keys.items() if j == ny]
    end = [n for (i,j,k), n in keys.items() if i == 2*nx]
    probes = [keys[(i,ny,nz)] for i in range(0,2*nx+1)]
    master = len(nodes)+1
    lines = ['*HEADING', 'Fictitious pure bending reference - NOT a garden panel', '*NODE']
    lines += [f'{n}, {x:.16g}, {y:.16g}, {z:.16g}' for n,(x,y,z) in nodes.items()]
    lines += [f'{master}, {strip.length_mm}, 0, 0', '*ELEMENT, TYPE=C3D20R, ELSET=STRIP']
    for n, conn in enumerate(elements, 1):
        lines += [f'{n}, '+', '.join(map(str,conn[:15]))+',', ', '.join(map(str,conn[15:]))]
    for name, members in [('ROOT',root), ('ROOTZ',root_z), ('SYM',symmetry), ('PROBES',probes)]:
        lines += [f'*NSET, NSET={name}']
        lines += [', '.join(map(str,members[a:a+12])) for a in range(0,len(members),12)]
    lines += ['*MATERIAL, NAME=FICTIONAL', '*ELASTIC', f'{strip.young_MPa}, 0',
              '*PLASTIC', f'{strip.yield_MPa}, 0', '*SOLID SECTION, ELSET=STRIP, MATERIAL=FICTIONAL']
    for n in end:
        z = nodes[n][2]
        if z:
            lines += ['*EQUATION', '2', f'{n}, 1, 1, {master}, 1, {-z:.16g}']
    lines += ['*BOUNDARY', 'ROOT, 1, 1', 'ROOTZ, 3, 3', 'SYM, 2, 2', f'{master}, 2, 3']
    lines += [f'{n}, 1, 1' for n in end if nodes[n][2] == 0]
    for load in (moment_Nmm, 0):
        lines += ['*STEP, INC=200', '*STATIC', '0.05, 1, 0.00001, 0.05',
                  '*CLOAD, OP=NEW', f'{master}, 1, {load:.16g}',
                  '*NODE PRINT, NSET=PROBES, FREQUENCY=1', 'U',
                  '*NODE PRINT, NSET=ROOT, FREQUENCY=1', 'RF', '*END STEP']
    return '\n'.join(lines)+'\n', {'nodes': nodes, 'root': root, 'probes': probes, 'elements': len(elements)}


HEADER = re.compile(r'^\s*(displacements|forces) .*? for set (PROBES|ROOT) and time\s+(\S+)\s*$')


def read_phases(text, topology):
    """Strict complete, finite node blocks at both end-of-step times; no filling."""
    blocks, current = {}, None
    for line in text.splitlines():
        match = HEADER.match(line)
        if match:
            quantity, group, time = match.groups()
            try:
                time = float(time.replace('D','E'))
            except ValueError as exc:
                raise InputError('Instant invalide') from exc
            if not math.isfinite(time) or not 0 < time <= 2:
                raise InputError('Instant hors du protocole')
            if (quantity,group) not in [('displacements','PROBES'),('forces','ROOT')]:
                raise InputError('Groupe de résultat incohérent')
            key = (time, group)
            if key in blocks:
                raise InputError('Bloc de résultat dupliqué')
            current = blocks[key] = {}
        elif line.strip():
            if current is None:
                raise InputError('En-tête de résultat inconnu')
            parts = line.split()
            try:
                if len(parts) != 4:
                    raise ValueError()
                node, values = int(parts[0]), [float(p.replace('D','E')) for p in parts[1:]]
            except ValueError as exc:
                raise InputError('Ligne de résultat invalide ou tronquée') from exc
            if node in current or not all(math.isfinite(v) for v in values):
                raise InputError('Nœud dupliqué ou valeur non finie')
            current[node] = values
    times = sorted({t for t,_ in blocks})
    phases = []
    for time in times:
        for group, ids in [('ROOT',topology['root']),('PROBES',topology['probes'])]:
            if set(blocks.get((time,group),{})) != set(ids):
                raise InputError('Résultats incomplets ou nœuds inattendus')
        reactions = blocks[(time,'ROOT')]
        force = [sum(v[d] for v in reactions.values()) for d in range(3)]
        moment = [0.,0.,0.]
        for n,(fx,fy,fz) in reactions.items():
            x,y,z = topology['nodes'][n]
            moment[0] += y*fz-z*fy
            moment[1] += z*fx-x*fz
            moment[2] += x*fy-y*fx
        phases.append({'time': time, 'root_force_N': force, 'root_moment_Nmm': moment,
                       'probe_z_mm': [blocks[(time,'PROBES')][n][2] for n in topology['probes']]})
    if not any(abs(t-1) < 1e-8 for t in times) or not times or abs(times[-1]-2) > 1e-8:
        raise InputError('Charge ou décharge non terminée')
    return phases


def assess(strip, moment_Nmm, phases, topology):
    ref = reference(strip, moment_Nmm)
    peak = next(p for p in phases if abs(p['time']-1) < 1e-8)
    unloaded = phases[-1]
    scale = ref['yield_tip_scale_mm']
    # Absolute reference scale near zero: never divide by a residual expected zero.
    errors = {}
    for label, phase, curvature in [('loaded',peak,ref['curvature_per_mm']),
                                     ('unloaded',unloaded,ref['residual_curvature_per_mm'])]:
        errors[label+'_field_over_yield'] = max(abs(value-curvature*topology['nodes'][n][0]**2/2)/scale
                                              for n,value in zip(topology['probes'],phase['probe_z_mm']))
    moment_error = force_error = 0.
    for p in phases:
        t = p['time']
        applied = moment_Nmm * (t if t <= 1 else 2-t)
        moment_error = max(moment_error, math.sqrt(sum((v+(applied if d == 1 else 0))**2
                                                      for d,v in enumerate(p['root_moment_Nmm'])))/strip.yield_moment_Nmm)
        force_error = max(force_error, math.sqrt(sum(v*v for v in p['root_force_N'])) /
                         (strip.yield_moment_Nmm/strip.thickness_mm))
    errors.update(moment_over_yield=moment_error, force_over_yield=force_error)
    if ref['residual_tip_z_mm']:
        errors['residual_over_expected'] = abs(unloaded['probe_z_mm'][-1]-ref['residual_tip_z_mm']) / abs(ref['residual_tip_z_mm'])
    return {'reference': ref, 'loaded_tip_z_mm': peak['probe_z_mm'][-1],
            'residual_tip_z_mm': unloaded['probe_z_mm'][-1], 'errors': errors,
            'reference_and_balance_pass': all(value <= (.01 if 'over_yield' in key and
                                             key.startswith(('moment','force')) else .05)
                                              for key,value in errors.items()),
            'qualification_status': 'not_evaluated', 'convergence_status': 'not_evaluated'}
