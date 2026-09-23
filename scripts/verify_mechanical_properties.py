"""Verify linearity, symmetry, gravity and thickness variants after convergence."""
from dataclasses import replace
from pathlib import Path
import argparse
import numpy as np
from oxypanel.mechanical import run_case, manifest
from oxypanel.mechanical_case import MechanicalCase, Loads, read_json, write_json


def run(reference_root,out):
    root=Path(reference_root).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    summary={'schema_version':1,'qualification_status':'not_evaluated','checks':[],'variants':[]}
    def save():write_json(out/'summary.json',summary)
    for name in ('square','perforated'):
        path=Path('examples/mechanical')/(name+'.json');case,_=MechanicalCase.load(path)
        for solver in ('aster','calculix'):
            study=read_json(root/(name+'-'+solver)/'study.json')
            base_folder=root/(name+'-'+solver)/'level-1'
            base=read_json(base_folder/'run.json');samples=read_json(base_folder/'samples.json')
            u=np.array([s['u_mm'] for s in samples]);scale=float(np.linalg.norm(u,axis=1).max())
            for factor in (-1,2):
                target=out/f'{name}-{solver}-factor-{factor}'
                run=run_case(path,solver,target,override=replace(case,loads=Loads(case.loads.pressure_MPa*factor)))
                error=None
                if run['execution_status']=='completed':
                    v=np.array([s['u_mm'] for s in read_json(target/'samples.json')])
                    error=float(np.linalg.norm(v-factor*u,axis=1).max()/(abs(factor)*scale))
                item={'case':name,'solver':solver,'check':'linearity','factor':factor,'relative_error':error,
                      'passed':bool(error is not None and error<=1e-4 and run['results']['balance']['passed']),
                      'scope':'linéarité à maillage identique, indépendante de la précision analytique du maillage choisi'}
                summary['checks'].append(item);print(item,flush=True);save()
            target=out/f'{name}-{solver}-gravity'
            run=run_case(path,solver,target,override=replace(case,loads=Loads(0,[0,-9.81,0])))
            item={'case':name,'solver':solver,'check':'oriented_gravity','passed':run['execution_status']=='completed' and run.get('results',{}).get('balance',{}).get('passed',False)}
            summary['checks'].append(item);print(item,flush=True);save()
            if name=='square':
                finest=root/(name+'-'+solver)/study['runs'][-1]['directory']
                samples=read_json(finest/'samples.json');field=read_json(finest/'fields.json');loads=read_json(finest/'decks/loads.json')
                mapping={tuple(s['xy_mm']):s['u_mm'][2] for s in samples};peak=max(abs(v) for v in mapping.values())
                symmetry=max(abs(z-mapping[(case.width_mm-x,y)]) for (x,y),z in mapping.items())/peak
                edges=np.zeros(4)
                for tag in loads[solver+'_constraints']:
                    x,y,z=field['nodes_mm'][tag];force=field['reactions_raw'][tag][2]
                    if solver=='calculix':force-=loads['calculix'].get(tag,[0,0,0])[2]
                    sides=[abs(x)<1e-7,abs(x-case.width_mm)<1e-7,abs(y)<1e-7,abs(y-case.height_mm)<1e-7]
                    for i,on_edge in enumerate(sides):
                        if on_edge:edges[i]+=force/sum(sides)
                reaction_error=float(max(abs(edges[0]-edges[1]),abs(edges[2]-edges[3]))/abs(loads['applied_force_N'][2]))
                item={'case':name,'solver':solver,'check':'symmetry','field_relative_error':symmetry,
                      'edge_reactions_N':edges.tolist(),'reaction_relative_error':reaction_error,
                      'convention':'réaction transverse par bord ; demi-contribution des coins à chaque bord adjacent',
                      'passed':max(symmetry,reaction_error)<=.01}
                summary['checks'].append(item);print(item,flush=True);save()
        if name=='perforated':
            for thickness in (2,4,5):
                target=out/f'{name}-aster-thickness-{thickness}'
                result=run_case(path,'aster',target,override=replace(case,thickness_mm=thickness))
                summary['variants'].append({'thickness_mm':thickness,'execution_status':result['execution_status'],
                    'numerical_status':result['numerical_status'],'results':result.get('results'),
                    'solver_seconds':result.get('timings',{}).get('solver_seconds'),'directory':target.name,
                    'note':'Calcul isolé de comparaison ; la convergence propre à chaque épaisseur reste à étudier'})
                print('thickness',thickness,result['execution_status'],flush=True);save()
    summary['passed']=all(x['passed'] for x in summary['checks']) and all(x['execution_status']=='completed' for x in summary['variants'])
    save();manifest(out);return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--reference-root',required=True);p.add_argument('--out',required=True);args=p.parse_args()
    raise SystemExit(0 if run(args.reference_root,args.out)['passed'] else 1)
