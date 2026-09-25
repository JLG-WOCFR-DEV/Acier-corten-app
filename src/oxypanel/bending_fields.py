"""Integration-point diagnostics for the experimental strip, not production shells."""
import math
import re

from .bending_reference import deck, read_phases
from .model import InputError


def field_deck(strip, moment_Nmm, mesh=(16,2,16)):
    text, topology = deck(strip,moment_Nmm,mesh)
    nx,ny,nz = mesh
    # Two central element columns in X, all Y/Z: separate end effects from
    # the central material state. The element numbering comes from deck().
    selected = [1+i+nx*j+nx*ny*k for k in range(nz) for j in range(ny)
                for i in (nx//2-1,nx//2)]
    group = '*ELSET, ELSET=CENTRAL\n'+'\n'.join(', '.join(map(str,selected[i:i+12]))
                                                 for i in range(0,len(selected),12))+'\n'
    text = text.replace('*STEP, INC=200\n',group+'*STEP, INC=200\n',1)
    text = text.replace('*END STEP\n','*EL PRINT, ELSET=CENTRAL, GLOBAL=YES, FREQUENCY=1\nS, PEEQ\n*END STEP\n')
    topology['field_elements'] = selected
    return text, topology


FIELD_HEADER = re.compile(r'^\s*(.*?)\s*for set CENTRAL and time\s+(\S+)\s*$')


def read_fields(text, topology):
    nodal_lines, blocks, current = [], {}, None
    nodal = False
    for line in text.splitlines():
        if 'for set' in line:
            match = FIELD_HEADER.match(line)
            if match:
                title, time = match.groups()
                compact = ''.join(title.lower().split())
                if compact == 'stresses(elem,integ.pnt.,sxx,syy,szz,sxy,sxz,syz)':
                    kind, width = 'S',6
                elif compact == 'equivalentplasticstrain(elem,integ.pnt.,pe)':
                    kind, width = 'PEEQ',1
                else:
                    raise InputError('Convention de champ aux points d’intégration inconnue : '+title)
                try:
                    time = float(time.replace('D','E'))
                except ValueError as exc:
                    raise InputError('Instant de champ invalide') from exc
                if not math.isfinite(time) or not 0 < time <= 2:
                    raise InputError('Instant de champ hors protocole')
                key = (time,kind)
                if key in blocks:
                    raise InputError('Bloc de champ dupliqué')
                current = blocks[key] = {}
                nodal = False
            else:
                nodal = True
                current = None
                nodal_lines.append(line)
        elif nodal:
            nodal_lines.append(line)
        elif line.strip():
            if current is None:
                raise InputError('Champ sans en-tête')
            words = line.split()
            try:
                if len(words) != width+2:
                    raise ValueError()
                point = (int(words[0]),int(words[1]))
                values = [float(w.replace('D','E')) for w in words[2:]]
            except ValueError as exc:
                raise InputError('Ligne de champ tronquée ou invalide') from exc
            if point in current or not all(math.isfinite(v) for v in values):
                raise InputError('Point de champ dupliqué ou non fini')
            if kind == 'PEEQ' and values[0] < 0:
                raise InputError('Déformation plastique équivalente négative')
            current[point] = values
    phases = read_phases('\n'.join(nodal_lines),topology)
    expected = {(e,p) for e in topology['field_elements'] for p in range(1,9)}
    times = {p['time'] for p in phases}
    if set(blocks) != {(time,kind) for time in times for kind in ('S','PEEQ')}:
        raise InputError('Instants ou champs manquants')
    fields = []
    for phase in phases:
        time = phase['time']
        for kind in ('S','PEEQ'):
            if set(blocks[(time,kind)]) != expected:
                raise InputError('Huit points par élément et champs complets requis')
        rows = []
        for element,point in sorted(expected):
            stress = blocks[(time,'S')][(element,point)]
            peeq = blocks[(time,'PEEQ')][(element,point)][0]
            xx,yy,zz,xy,xz,yz = stress
            vm = math.sqrt(((xx-yy)**2+(yy-zz)**2+(zz-xx)**2)/2+3*(xy*xy+xz*xz+yz*yz))
            rows.append({'element':element,'point':point,'stress_MPa':stress,'peeq':peeq,'von_mises_MPa':vm})
        fields.append({'time':time,'points':rows})
    return phases, fields


def field_summary(fields):
    results = []
    for time in (1.,2.):
        values = next(f['points'] for f in fields if abs(f['time']-time)<1e-8)
        max_components = [max(abs(p['stress_MPa'][i]) for p in values) for i in range(6)]
        results.append({'time':time,'points':len(values),'max_abs_components_MPa':dict(zip(
            ('xx','yy','zz','xy','xz','yz'),max_components)),
            'max_von_mises_MPa':max(p['von_mises_MPa'] for p in values),
            'max_peeq':max(p['peeq'] for p in values),
            'points_with_peeq_above_1e_10':sum(p['peeq']>1e-10 for p in values)})
    return {'scope':'two central columns, integration points, global XYZ, no stress convergence claim',
            'qualification_status':'not_evaluated','phases':results}
