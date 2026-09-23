"""Explicit long campaign; never launched by the fast pytest suite."""
import argparse
from dataclasses import replace
from pathlib import Path
import time
import numpy as np
from oxypanel.mechanical import run_case, run_study, manifest
from oxypanel.mechanical_case import MechanicalCase, Loads, read_json, write_json
from oxypanel.mechanical_study import compare_studies, relative_change
from oxypanel.doctor import diagnose

ROOT=Path(__file__).resolve().parents[1]


def run(out, solvers, panels=False):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    write_json(out/'doctor.json',diagnose())
    summary={'schema_version':1,'scope':'experimental_numerical_verification','qualification_status':'not_evaluated',
             'studies':[],'comparisons':[],'properties':[],'refusals':[]}
    started=time.perf_counter()
    names=['beam','square']+(['perforated','slots','bridge','botanical','dense'] if panels else [])
    for name in names:
        for solver in solvers:
            path=ROOT/'examples'/'mechanical'/(name+'.json')
            try:
                study=run_study(path,solver,out/(name+'-'+solver))
                item={'case':name,'solver':solver,'execution_status':study['execution_status'],'numerical_status':study['numerical_status']}
                summary['studies'].append(item)
                print(item,flush=True)
            except (OSError,ValueError) as exc:
                summary['refusals'].append({'case':name,'solver':solver,'reason':str(exc)})
        if len(solvers)==2 and all((out/(name+'-'+s)/'study.json').exists() for s in solvers):
            try:
                comparison=compare_studies(out/(name+'-'+solvers[0]),out/(name+'-'+solvers[1]),out/(name+'-comparison'))
                summary['comparisons'].append({'case':name,**comparison})
            except (OSError,ValueError) as exc:
                summary['comparisons'].append({'case':name,'numerical_status':'insufficient','reason':str(exc)})
        write_json(out/'summary.json',summary)
    # Linearity, inversion and field symmetry on a common mesh, independent of convergence.
    path=ROOT/'examples'/'mechanical'/'square.json';base,_=MechanicalCase.load(path)
    for solver in solvers:
        baseline=read_json(out/('square-'+solver)/'level-1'/'run.json')
        if baseline['execution_status']!='completed':continue
        original=read_json(out/('square-'+solver)/'level-1'/'samples.json')
        u=np.array([r['u_mm'] for r in original]);scale=np.linalg.norm(u,axis=1).max()
        for factor in (-1,2):
            target=out/f'square-{solver}-load-{factor}'
            result=run_case(path,solver,target,override=replace(base,loads=Loads(base.loads.pressure_MPa*factor)))
            error=None
            if result['execution_status']=='completed':
                v=np.array([r['u_mm'] for r in read_json(target/'samples.json')])
                error=float(np.linalg.norm(v-factor*u,axis=1).max()/(abs(factor)*scale))
            summary['properties'].append({'solver':solver,'property':'signed_linearity','factor':factor,'relative_error':error,
                                          'passed':error is not None and error<1e-4 and result['results']['balance']['passed']})
        study=read_json(out/('square-'+solver)/'study.json')
        finest=read_json(out/('square-'+solver)/study['runs'][-1]['directory']/'samples.json')
        mapping={tuple(row['xy_mm']):row['u_mm'][2] for row in finest}
        symmetry=max(abs(z-mapping[(base.width_mm-x,y)]) for (x,y),z in mapping.items())/max(abs(z) for z in mapping.values())
        summary['properties'].append({'solver':solver,'property':'transverse_field_symmetry','relative_error':float(symmetry),
                                      'tolerance':.01,'passed':bool(symmetry<=.01)})
        # Separate oriented self-weight; never silently folded into the pressure example.
        gravity=run_case(path,solver,out/f'square-{solver}-gravity',override=replace(base,loads=Loads(0,[0,-9.81,0])))
        summary['properties'].append({'solver':solver,'property':'in_plane_gravity_balance','passed':gravity['execution_status']=='completed' and gravity.get('results',{}).get('balance',{}).get('passed',False)})
    summary['elapsed_seconds']=time.perf_counter()-started
    references=[x for x in summary['studies'] if x['case'] in ('beam','square')]
    comparisons=[x for x in summary['comparisons'] if x['case'] in ('beam','square')]
    summary['reference_passed']=(
        {(x['case'],x['solver']) for x in references}=={(name,solver) for name in ('beam','square') for solver in solvers}
        and all(x['numerical_status']=='satisfactory' for x in references)
        and len(summary['properties'])==4*len(solvers) and all(p['passed'] for p in summary['properties'])
        and (len(solvers)==1 or len(comparisons)==2 and all(c['numerical_status']=='satisfactory' for c in comparisons)))
    write_json(out/'summary.json',summary);manifest(out)
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--solver',choices=['both','aster','calculix'],default='both');p.add_argument('--panels',action='store_true')
    args=p.parse_args();result=run(args.out,['aster','calculix'] if args.solver=='both' else [args.solver],args.panels)
    raise SystemExit(0 if result['reference_passed'] else 1)
