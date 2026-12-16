"""Shared 3-D fictitious plate, clamped perimeter, pressure then unloading.

Independent experimental adapters; no nonlinear flag is added to production shells.
"""
import json
import math
from pathlib import Path

from .bending_reference import OFFSETS, read_phases
from .mechanical_case import write_json
from .model import InputError

SIDE = 20.0
THICKNESS = 1.0
YOUNG = 210_000.0
YIELD = 250.0
# R3.01.01: Aster nodes 13--16 are vertical midsides, 17--20 upper
# midsides. CalculiX puts the upper midsides before the vertical ones.
ASTER_HEXA20 = tuple(range(12))+(16,17,18,19,12,13,14,15)


def mesh_and_load(mesh, pressure_MPa, *, element_limit=1024):
    if type(element_limit) is not int or not 1<=element_limit<=5408:
        raise InputError('Budget expérimental requis entre 1 et 5 408 éléments')
    if (not isinstance(mesh,(tuple,list)) or len(mesh)!=3 or
            any(type(n) is not int or n<2 or n%2 for n in mesh) or
            mesh[0]!=mesh[1] or math.prod(mesh)>element_limit):
        raise InputError(f'Maillage carré pair, au plus {element_limit} éléments requis')
    if (isinstance(pressure_MPa,bool) or not isinstance(pressure_MPa,(float,int)) or
            not math.isfinite(pressure_MPa) or not 0<abs(pressure_MPa)<=5):
        raise InputError('Pression signée non nulle, au plus 5 MPa pour ce protocole')
    nx,ny,nz=mesh
    keys={}
    elements=[]
    forces={}
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                conn=[]
                for dx,dy,dz in OFFSETS:
                    key=(2*i+dx,2*j+dy,2*k+dz)
                    if key not in keys:
                        keys[key]=len(keys)+1
                    conn.append(keys[key])
                elements.append(conn)
                if k==nz-1:
                    # Exact consistent Q8 face loads: corners -A/12, midsides A/3.
                    area=SIDE**2/(nx*ny)
                    for index in (4,5,6,7,12,13,14,15):
                        weight=-area/12 if index<8 else area/3
                        node=conn[index]
                        forces[node]=forces.get(node,0.)-pressure_MPa*weight
    nodes={n:(SIDE*(i/(2*nx)-.5),SIDE*(j/(2*ny)-.5),THICKNESS*(k/(2*nz)-.5))
           for (i,j,k),n in keys.items()}
    fixed=[n for (i,j,k),n in keys.items() if i in (0,2*nx) or j in (0,2*ny)]
    probes=[n for (i,j,k),n in keys.items() if k==nz and (i==nx or j==ny)]
    return {'nodes':nodes,'elements':elements,'root':fixed,'probes':probes,
            'center':keys[(nx,ny,nz)],'force_z_N':forces,'mesh':list(mesh),
            'side_mm':SIDE,'thickness_mm':THICKNESS,'pressure_MPa':pressure_MPa,
            'young_MPa':YOUNG,'poisson':0.,'yield_MPa':YIELD,
            'material':'fictitious elastic-perfectly-plastic, no certificate',
            'frame':'XYZ, midplane Z=0, positive pressure loads top face towards negative Z'}


def calculix_deck(topology):
    t=topology
    lines=['*HEADING','Fictitious clamped solid plate, pressure then unload','*NODE']
    lines += [f'{n}, {x:.16g}, {y:.16g}, {z:.16g}' for n,(x,y,z) in t['nodes'].items()]
    lines += ['*ELEMENT, TYPE=C3D20, ELSET=PLATE']
    for e,conn in enumerate(t['elements'],1):
        lines += [f'{e}, '+', '.join(map(str,conn[:15]))+',',', '.join(map(str,conn[15:]))]
    for name,members in [('ROOT',t['root']),('PROBES',t['probes'])]:
        lines += [f'*NSET, NSET={name}']
        lines += [', '.join(map(str,members[i:i+12])) for i in range(0,len(members),12)]
    lines += ['*MATERIAL, NAME=FICTIONAL','*ELASTIC',f'{YOUNG}, 0',
              '*PLASTIC',f'{YIELD}, 0','*SOLID SECTION, ELSET=PLATE, MATERIAL=FICTIONAL',
              '*BOUNDARY','ROOT, 1, 3']
    for factor in (1.,0.):
        lines += ['*STEP, INC=200','*STATIC','0.05, 1, 0.00001, 0.05','*CLOAD, OP=NEW']
        lines += [f'{n}, 3, {f*factor:.16g}' for n,f in t['force_z_N'].items()]
        lines += ['*NODE PRINT, NSET=PROBES, FREQUENCY=1','U',
                  '*NODE PRINT, NSET=ROOT, FREQUENCY=1','RF','*END STEP']
    return '\n'.join(lines)+'\n'


def aster_decks(topology):
    t=topology
    mail=['TITRE','Fictitious clamped solid plate','FINSF','COOR_3D']
    mail += [f'N{n} '+ ' '.join(f'{v:.16g}' for v in xyz) for n,xyz in t['nodes'].items()]
    mail += ['FINSF','HEXA20']
    # The ASTER text mesh reader uses 80-column records. HEXA20 connectivity
    # must continue on a second line as node labels grow; never truncate it.
    for e,conn in enumerate(t['elements'],1):
        conn=[conn[i] for i in ASTER_HEXA20]
        mail += [f'M{e} '+' '.join(f'N{n}' for n in conn[:10]),
                 '  '+' '.join(f'N{n}' for n in conn[10:])]
    mail += ['FINSF','GROUP_MA','PLATE']+[f'M{e}' for e in range(1,len(t['elements'])+1)]+['FINSF']
    for name,members in [('ROOT',t['root']),('PROBES',t['probes'])]:
        mail += ['GROUP_NO',name]+[f'N{n}' for n in members]+['FINSF']
    mail += ['FIN']
    loads=',\n'.join(f"_F(NOEUD='N{n}', FZ={f!r})" for n,f in t['force_z_N'].items())
    comm=f'''DEBUT()
import json
mesh=LIRE_MAILLAGE(FORMAT='ASTER', UNITE=20)
model=AFFE_MODELE(MAILLAGE=mesh,AFFE=_F(GROUP_MA='PLATE',PHENOMENE='MECANIQUE',MODELISATION='3D'))
steel=DEFI_MATERIAU(ELAS=_F(E={YOUNG},NU=0.),ECRO_LINE=_F(SY={YIELD},D_SIGM_EPSI=0.))
mat=AFFE_MATERIAU(MAILLAGE=mesh,AFFE=_F(TOUT='OUI',MATER=steel))
fix=AFFE_CHAR_MECA(MODELE=model,DDL_IMPO=_F(GROUP_NO='ROOT',DX=0.,DY=0.,DZ=0.))
load=AFFE_CHAR_MECA(MODELE=model,FORCE_NODALE=({loads},))
inst=DEFI_LIST_REEL(DEBUT=0.,INTERVALLE=_F(JUSQU_A=2.,NOMBRE=40))
ramp=DEFI_FONCTION(NOM_PARA='INST',VALE=(0.,0.,1.,1.,2.,0.))
res=STAT_NON_LINE(MODELE=model,CHAM_MATER=mat,
 EXCIT=(_F(CHARGE=fix),_F(CHARGE=load,FONC_MULT=ramp)),
 COMPORTEMENT=_F(RELATION='VMIS_ISOT_LINE',DEFORMATION='PETIT'),
 INCREMENT=_F(LIST_INST=inst),NEWTON=_F(MATRICE='TANGENTE',REAC_ITER=1),
 CONVERGENCE=_F(RESI_GLOB_RELA=1e-6,ITER_GLOB_MAXI=30),
 SOLVEUR=_F(METHODE='MUMPS',RESI_RELA=1e-6))
res=CALC_CHAMP(reuse=res,RESULTAT=res,FORCE='REAC_NODA')
disp=POST_RELEVE_T(ACTION=_F(INTITULE='u',OPERATION='EXTRACTION',RESULTAT=res,NOM_CHAM='DEPL',GROUP_NO='PROBES',TOUT_ORDRE='OUI',NOM_CMP=('DX','DY','DZ')))
reac=POST_RELEVE_T(ACTION=_F(INTITULE='r',OPERATION='EXTRACTION',RESULTAT=res,NOM_CHAM='REAC_NODA',GROUP_NO='ROOT',TOUT_ORDRE='OUI',NOM_CMP=('DX','DY','DZ')))
for name,table in [('fort.80',disp),('fort.81',reac)]:
 with open(name,'w') as out:
  json.dump(table.EXTR_TABLE().values(),out,allow_nan=False)
FIN()
'''
    export='''P actions make_etude
P version stable
P mode interactif
P memory_limit 2560
P time_limit 345
F comm panel.comm D 1
F mmed panel.mail D 20
F mess panel.mess R 6
F libr aster-displacements.txt R 80
F libr aster-reactions.txt R 81
'''
    return '\n'.join(mail)+'\n',comm,export


def prepare(folder,mesh,pressure_MPa):
    topology=mesh_and_load(mesh,pressure_MPa)
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=False)
    (folder/'panel.inp').write_text(calculix_deck(topology))
    mail,comm,export=aster_decks(topology)
    for name,data in [('panel.mail',mail),('panel.comm',comm),('panel.export',export)]:
        (folder/name).write_text(data)
    write_json(folder/'topology.json',topology)
    return topology


def load_topology(folder):
    t=json.loads((Path(folder)/'topology.json').read_text())
    t['nodes']={int(n):xyz for n,xyz in t['nodes'].items()}
    t['force_z_N']={int(n):f for n,f in t['force_z_N'].items()}
    return t


def aster_rows(path,expected,coordinates=None):
    data=json.loads(Path(path).read_text())
    keys=('INST','NOEUD','DX','DY','DZ')
    if coordinates is not None:
        keys+=('COOR_X','COOR_Y','COOR_Z')
    if not all(k in data for k in keys) or len({len(data[k]) for k in keys})!=1:
        raise InputError('Table non linéaire Aster incomplète')
    grouped={}
    for time,node,x,y,z,*position in zip(*(data[k] for k in keys)):
        if not isinstance(time,(float,int)) or not math.isfinite(time) or not 0<=time<=2+1e-10:
            raise InputError('Instant Aster invalide')
        if isinstance(node,str):
            node=node.strip()
        if isinstance(node,str) and node.startswith('N'):
            node=node[1:]
        if not isinstance(node,str) or not node.isascii() or not node.isdigit():
            raise InputError('Identifiant de nœud Aster invalide')
        n=int(node)
        values=(x,y,z)
        if coordinates is not None and (n not in coordinates or any(
            type(a) not in (int,float) or not math.isfinite(a) or abs(a-b)>1e-8
            for a,b in zip(position,coordinates[n]))):
            raise InputError('Coordonnées de nœud Aster incompatibles')
        if not all(type(v) in (int,float) and math.isfinite(v) for v in values):
            raise InputError('Composante Aster non finie')
        rows=grouped.setdefault(round(time,10),{})
        if n in rows:
            raise InputError('Nœud/instant Aster dupliqué')
        rows[n]=values
    if 1. not in grouped or 2. not in grouped:
        raise InputError('Charge ou décharge Aster non terminée')
    for rows in grouped.values():
        if set(rows)!=set(expected):
            raise InputError('Nœuds Aster manquants ou inattendus')
    grouped.pop(0.,None)
    return grouped


def cross(a,b):
    x,y,z=a
    fx,fy,fz=b
    return [y*fz-z*fy,z*fx-x*fz,x*fy-y*fx]


def read_solver(folder,solver,topology):
    folder=Path(folder)/solver
    t=topology
    if solver=='calculix':
        phases=read_calculix((folder/'panel.dat').read_text(),t)
    elif solver=='aster':
        u=aster_rows(folder/'aster-displacements.txt',t['probes'],t['nodes'])
        r=aster_rows(folder/'aster-reactions.txt',t['root'],t['nodes'])
        if set(u)!=set(r):
            raise InputError('Instants Aster incompatibles')
        phases=[]
        for time in sorted(u):
            forces=[sum(v[i] for v in r[time].values()) for i in range(3)]
            moments=[cross(t['nodes'][n],v) for n,v in r[time].items()]
            phases.append({'time':time,'probe_z_mm':[u[time][n][2] for n in t['probes']],
                           'root_force_N':forces,'root_moment_Nmm':[sum(v[i] for v in moments) for i in range(3)]})
    else:
        raise InputError('Solveur inconnu')
    return phases


def read_calculix(text,t):
    phases=read_phases(text,t)
    for phase in phases:
        factor=phase['time'] if phase['time']<=1 else 2-phase['time']
        # RF includes applied nodal loads. Recover support reactions.
        for n in t['root']:
            load=[0.,0.,factor*t['force_z_N'].get(n,0.)]
            moment=cross(t['nodes'][n],load)
            phase['root_force_N']=[a-b for a,b in zip(phase['root_force_N'],load)]
            phase['root_moment_Nmm']=[a-b for a,b in zip(phase['root_moment_Nmm'],moment)]
    return phases


def assess(topology,phases):
    t=topology
    scale=abs(t['pressure_MPa'])*SIDE**2
    force_error=moment_error=0.
    for phase in phases:
        factor=phase['time'] if phase['time']<=1 else 2-phase['time']
        total=[0.,0.,-t['pressure_MPa']*SIDE**2*factor]
        force_error=max(force_error,math.sqrt(sum((a+b)**2 for a,b in zip(phase['root_force_N'],total)))/scale)
        moment_error=max(moment_error,math.sqrt(sum(v*v for v in phase['root_moment_Nmm']))/(scale*SIDE))
    peak=next(p for p in phases if abs(p['time']-1)<1e-8)
    end=next(p for p in phases if abs(p['time']-2)<1e-8)
    idx=t['probes'].index(t['center'])
    return {'center_loaded_z_mm':peak['probe_z_mm'][idx],'center_residual_z_mm':end['probe_z_mm'][idx],
            'loaded_probe_z_mm':peak['probe_z_mm'],'residual_probe_z_mm':end['probe_z_mm'],
            'force_error':force_error,'moment_error':moment_error,
            'balance_pass':force_error<=.01 and moment_error<=.01,
            'convergence_status':'not_evaluated','qualification_status':'not_evaluated'}
