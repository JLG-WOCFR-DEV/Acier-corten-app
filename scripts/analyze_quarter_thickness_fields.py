"""PRO119: conservative thickness profiles from existing PRO117/118 fields; no solver."""
import argparse
import bisect
import csv
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'scripts'))
from oxypanel.mechanical_case import read_json, write_json, file_digest
from oxypanel.model import InputError
from run_quarter_plate_diagnostic import read
from run_quarter_thickness_diagnostic import verify
from verify_quarter_refinement_csv import verify as verify_csv

BASE = ROOT/'artifacts/pro118-quarter-thickness-2026-09-27'
REFERENCE = ROOT/'artifacts/pro117-quarter-edge-2026-09-27/edge'
PROOF = ROOT/'docs/verification/pro118-quarter-thickness/verification.json'
Z = tuple(i/8-.5 for i in range(9))
XY = (0., 7.5, 9.875, 9.96875, 9.984375, 10.)
ACTIVE = 1e-10
PROTOCOL = ROOT/'docs/mechanics/PRO119_THICKNESS_PROFILES_PROTOCOL.md'


def require(value, message):
    if not value:
        raise InputError(message)


def bucket(value, edges):
    require(math.isfinite(value) and edges[0] <= value <= edges[-1], 'Coordonnée hors domaine')
    return min(len(edges)-2, bisect.bisect_right(edges,value)-1)


def profiles(topology, fields):
    """Bins align with BOTH meshes: no element is cut by a volume-counting bin."""
    axes = topology['grading']['vertex_axes_mm']
    require(axes[0] == axes[1] and set(XY) <= set(axes[0]) and set(Z) <= set(axes[2]), 'Tranches non alignées sur les éléments')
    require([p['time'] for p in fields] == [1.,2.], 'Phases incomplètes')
    expected = {(e,g) for e in range(1,len(topology['elements'])+1) for g in range(1,28)}
    results = []
    previous = None
    for phase in fields:
        points = phase['points']
        require(len(points) == len(expected) and {(p['element'],p['point']) for p in points} == expected, 'Couverture des points incomplète')
        groups = {(i,j): [] for i in range(len(Z)-1) for j in range(len(XY)-1)}
        current = {}
        for p in points:
            xyz, weight, peeq = p['xyz_mm'], p['weight_mm3'], p['peeq']
            require(len(xyz) == 3 and len(p['stress_MPa']) == 6, 'Champ incomplet')
            require(all(math.isfinite(v) for v in xyz+[weight,peeq]+p['stress_MPa']), 'Champ non fini')
            require(weight > 0 and peeq >= 0 and min(xyz[:2]) >= 0, 'Poids, plasticité ou domaine invalide')
            i,j = bucket(xyz[2],Z),bucket(max(xyz[:2]),XY)
            groups[(i,j)].append(p)
            key=(p['element'],p['point'])
            current[key]=p
            if previous is not None:
                q=previous[key]
                require(xyz == q['xyz_mm'] and weight == q['weight_mm3'], 'Point déplacé entre phases')
                require(peeq >= q['peeq']-ACTIVE, 'Plasticité cumulée décroissante')
        bins=[]
        for (i,j), subset in groups.items():
            volume=math.fsum(p['weight_mm3'] for p in subset)
            exact=(Z[i+1]-Z[i])*(XY[j+1]**2-XY[j]**2)
            require(subset and math.isclose(volume,exact,rel_tol=1e-10,abs_tol=1e-12), 'Volume de tranche incohérent')
            peak=max(subset,key=lambda p:p['peeq'])
            item={'z_limits_mm':[Z[i],Z[i+1]],'max_xy_limits_mm':[XY[j],XY[j+1]],
                'points':len(subset),'quadrature_volume_mm3':volume,'analytic_volume_mm3':exact,
                'plastic_volume_mm3':math.fsum(p['weight_mm3'] for p in subset if p['peeq']>ACTIVE),
                'peeq_integral_mm3':math.fsum(p['weight_mm3']*p['peeq'] for p in subset),
                'max_peeq':peak['peeq'],'max_peeq_position_mm':peak['xyz_mm'],
                'mean_stress_MPa':[math.fsum(p['weight_mm3']*p['stress_MPa'][k] for p in subset)/volume for k in range(6)]}
            if previous is not None:
                increments=[(p['peeq']-previous[(p['element'],p['point'])]['peeq'],p['weight_mm3']) for p in subset]
                item['unloading_peeq_integral_increase_mm3']=math.fsum(d*w for d,w in increments)
                item['unloading_active_volume_mm3']=math.fsum(w for d,w in increments if d>ACTIVE)
            bins.append(item)
        total={key:math.fsum(b[key] for b in bins) for key in ('quadrature_volume_mm3','plastic_volume_mm3','peeq_integral_mm3')}
        if previous is not None:
            total.update({key:math.fsum(b[key] for b in bins) for key in ('unloading_peeq_integral_increase_mm3','unloading_active_volume_mm3')})
        results.append({'time':phase['time'],'bins':bins,'total':total})
        previous=current
    return results


def center_profiles(rows):
    output=[]
    for phase in ('loaded','unloaded'):
        line=[]
        for r in rows:
            xyz=[float(r[a+'_mm']) for a in 'xyz']
            if r['phase']==phase and xyz[0]==xyz[1]==0:
                values=[float(r[p+'_u'+a+'_mm']) for p in ('a','b') for a in 'xyz']
                require(all(math.isfinite(v) for v in xyz+values), 'Profil central non fini')
                line.append({'z_mm':xyz[2], 'reference_u_mm':values[:3], 'candidate_u_mm':values[3:],
                             'delta_u_mm':[b-a for a,b in zip(values[:3],values[3:])]})
        require(len(line)==17 and {p['z_mm'] for p in line}=={i/16-.5 for i in range(17)}, 'Profil central incomplet ou dupliqué')
        output.append({'phase':phase,'points':sorted(line,key=lambda p:p['z_mm'])})
    return output


def calculate():
    proof=read_json(PROOF)
    require(file_digest(BASE/'study.json')==proof['study_sha256'], 'Étude différente de sa preuve')
    require(verify(BASE)==proof, 'Relecture source différente')
    arithmetic=verify_csv(BASE)
    require(arithmetic['local_status']=='insufficient', 'Statut source inattendu')
    s=read_json(BASE/'study.json')
    data={}
    for role,folder in (('reference_z8',REFERENCE),('candidate_z16',BASE/'thickness')):
        t,_,_,fields,_=read(folder)
        data[role]=profiles(t,fields)
        prior=s['comparison']['reference_fields' if role=='reference_z8' else 'candidate_fields']['phases']
        for new,old in zip(data[role],prior):
            for k,old_key in (('quadrature_volume_mm3','quadrature_volume_mm3'),('plastic_volume_mm3','estimated_plastic_volume_mm3'),('peeq_integral_mm3','peeq_volume_integral_mm3')):
                require(math.isclose(new['total'][k],old['regions']['all'][old_key],rel_tol=1e-10,abs_tol=1e-12), 'Sommes différentes de l’étude source')
    with (BASE/'common-nodes.csv').open(newline='') as f:
        centers=center_profiles(list(csv.DictReader(f)))
    files=[Path(__file__),PROTOCOL,PROOF,BASE/'study.json',BASE/'common-nodes.csv',ROOT/'scripts/verify_quarter_refinement_csv.py']
    files += [folder/name for folder in (REFERENCE,BASE/'thickness') for name in ('topology.json','calculix/panel.dat','calculix/run.json')]
    result={'id':'PRO119-THICKNESS-PROFILES-v1','solver_runs':0,'source_pair_status':'insufficient',
        'global_spatial_convergence_status':'not_evaluated','qualification_status':'not_evaluated',
        'scope':'quarter volumes; common geometric bins, not matched Gauss points; diagnostic only',
        'z_boundaries_mm':Z,'max_xy_boundaries_mm':XY,'plasticity_noise_floor':ACTIVE,
        'profiles':data,'center_profiles':centers,'csv_verification':arithmetic,
        'files_sha256':{str(p.relative_to(ROOT)):file_digest(p) for p in files}}
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--verify', action='store_true')
    args=parser.parse_args()
    out=args.out.resolve()
    result=calculate()
    if args.verify:
        require(read_json(out/'diagnostic.json') == json.loads(json.dumps(result)), 'Diagnostic réextrait différent')
        print({'solver_runs':0, 'diagnostic_sha256':file_digest(out/'diagnostic.json'), 'reextraction_identical':True})
    else:
        out.mkdir(parents=True,exist_ok=False)
        write_json(out/'diagnostic.json',result)
        print({k:[p['total'] for p in v] for k,v in result['profiles'].items()})
