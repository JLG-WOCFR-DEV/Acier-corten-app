"""Full-integration solid plate diagnostics: raw integration points, no smoothing."""
import math
import re
from .solid_plate_reference import calculix_deck, read_calculix
from .model import InputError


def field_deck(topology):
    # FREQUENCY applies to all output cards: deliberately retain only step ends.
    return calculix_deck(topology).replace('*END STEP\n',
        '*EL PRINT, ELSET=PLATE, GLOBAL=YES, FREQUENCY=200\nS, PEEQ, COORD\n*END STEP\n')


def point_geometry(topology,element,point):
    if not 1<=element<=len(topology['elements']) or not 1<=point<=27:
        raise InputError('Point C3D20 inconnu')
    conn=topology['elements'][element-1]
    low=topology['nodes'][conn[0]]
    high=topology['nodes'][conn[6]]
    size=[b-a for a,b in zip(low,high)]
    if any(v<=0 for v in size):
        raise InputError('Brique structurée invalide')
    # CalculiX 2.20 gauss.f gauss3d3: X fastest, then Y, then Z.
    indices=((point-1)%3,((point-1)//3)%3,(point-1)//9)
    gauss=(-math.sqrt(3/5),0.,math.sqrt(3/5))
    weights=(5/9,8/9,5/9)
    xyz=[a+(1+gauss[i])*h/2 for a,h,i in zip(low,size,indices)]
    return xyz,math.prod(size)/8*math.prod(weights[i] for i in indices)


HEADER=re.compile(r'^\s*(.*?)\s*for set PLATE and time\s+(\S+)\s*$')
KINDS={'stresses(elem,integ.pnt.,sxx,syy,szz,sxy,sxz,syz)':('S',6),
       'equivalentplasticstrain(elem,integ.pnt.,pe)':('PEEQ',1),
       'globalcoordinates(elem,integ.pnt.,x,y,z)':('COORD',3)}


def read_fields(text,topology,*,history=False,elements=None,group='PLATE'):
    if group not in ('PLATE','WATCH'):
        raise InputError('Groupe de champ inconnu')
    selected=list(range(1,len(topology['elements'])+1)) if elements is None else list(elements)
    if (not selected or len(set(selected))!=len(selected) or
            any(type(e) is not int or not 1<=e<=len(topology['elements']) for e in selected)):
        raise InputError('Sélection d’éléments invalide')
    header=HEADER if group=='PLATE' else re.compile(r'^\s*(.*?)\s*for set WATCH and time\s+(\S+)\s*$')
    nodal_lines=[]
    blocks={}
    current=None
    nodal=False
    for line in text.splitlines():
        if 'for set' in line:
            match=header.match(line)
            if match:
                title,time=match.groups()
                title=''.join(title.lower().split())
                if title not in KINDS:
                    raise InputError('Convention de champ inconnue')
                kind,width=KINDS[title]
                try:
                    time=float(time.replace('D','E'))
                except ValueError as exc:
                    raise InputError('Instant de champ invalide') from exc
                if not math.isfinite(time) or not 0<time<=2:
                    raise InputError('Instant de champ hors protocole')
                if not history and time not in (1.,2.):
                    raise InputError('Seules les fins de charge et décharge sont attendues')
                if (time,kind) in blocks:
                    raise InputError('Champ dupliqué')
                current=blocks[(time,kind)]={}
                nodal=False
            else:
                nodal=True
                current=None
                nodal_lines.append(line)
        elif nodal:
            nodal_lines.append(line)
        elif line.strip():
            if current is None:
                raise InputError('Champ sans en-tête')
            words=line.split()
            try:
                if len(words)!=width+2:
                    raise ValueError()
                key=(int(words[0]),int(words[1]))
                values=[float(v.replace('D','E')) for v in words[2:]]
            except ValueError as exc:
                raise InputError('Ligne de champ invalide') from exc
            if key in current or not all(math.isfinite(v) for v in values):
                raise InputError('Point dupliqué ou non fini')
            if kind=='PEEQ' and values[0]<0:
                raise InputError('Plasticité négative')
            current[key]=values
    phases=read_calculix('\n'.join(nodal_lines),topology)
    times=[p['time'] for p in phases]
    if not history and times!=[1.,2.]:
        raise InputError('Fins de pas nodales incomplètes')
    if set(blocks)!={(t,k) for t in times for k in ('S','PEEQ','COORD')}:
        raise InputError('Champs incomplets')
    expected={(e,p) for e in selected for p in range(1,28)}
    if any(set(rows)!=expected for rows in blocks.values()):
        raise InputError('27 points complets par élément requis')
    fields=[]
    for time in times:
        points=[]
        for key in sorted(expected):
            xyz,weight=point_geometry(topology,*key)
            printed=blocks[(time,'COORD')][key]
            if any(abs(a-b)>1e-5 for a,b in zip(xyz,printed)):
                raise InputError('Position de point incompatible')
            stress=blocks[(time,'S')][key]
            xx,yy,zz,xy,xz,yz=stress
            vm=math.sqrt(((xx-yy)**2+(yy-zz)**2+(zz-xx)**2)/2+3*(xy*xy+xz*xz+yz*yz))
            points.append({'element':key[0],'point':key[1],'xyz_mm':xyz,'weight_mm3':weight,
                           'stress_MPa':stress,'von_mises_MPa':vm,'peeq':blocks[(time,'PEEQ')][key][0]})
        fields.append({'time':time,'points':points})
    return phases,fields


def region(xyz):
    x,y,_=xyz
    edge_x=abs(x)>=7.5
    edge_y=abs(y)>=7.5
    if edge_x and edge_y:
        return 'corners'
    if edge_x or edge_y:
        return 'edge_bands'
    if abs(x)<=2.5 and abs(y)<=2.5:
        return 'center'
    return 'interior'


def summarize(fields):
    output=[]
    for phase in fields:
        points=phase['points']
        regions={}
        for name in ('all','corners','edge_bands','center','interior'):
            subset=points if name=='all' else [p for p in points if region(p['xyz_mm'])==name]
            volume=sum(p['weight_mm3'] for p in subset)
            active=[p for p in subset if p['peeq']>1e-10]
            maximum=max(subset,key=lambda p:p['peeq'])
            regions[name]={'points':len(subset),'quadrature_volume_mm3':volume,
                'max_peeq':maximum['peeq'],'max_peeq_xyz_mm':maximum['xyz_mm'],
                'max_von_mises_MPa':max(p['von_mises_MPa'] for p in subset),
                'active_points':len(active),'estimated_plastic_volume_mm3':sum(p['weight_mm3'] for p in active),
                'peeq_volume_integral_mm3':sum(p['peeq']*p['weight_mm3'] for p in subset)}
        output.append({'time':phase['time'],'regions':regions})
    return {'phases':output,'units':{'stress':'MPa','peeq':'dimensionless','coordinates':'mm'},
            'scope':'27 Gauss points per C3D20; fixed spatial regions; volumes estimated by quadrature',
            'convergence_status':'not_evaluated','qualification_status':'not_evaluated'}
