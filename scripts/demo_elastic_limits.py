#!/usr/bin/env python3
"""Reproducible 3/1 mm comparison; deliberately artificial loading/material data.

A static elastic run at each thickness. This does NOT simulate 100000 cycles,
plasticity, residual deformation or fatigue. The output demonstrates the alerts.
"""
import argparse
from pathlib import Path
from oxypanel import projects
from oxypanel.mechanical_case import write_json


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--solver',choices=['calculix','aster'],action='append',required=True)
    args=parser.parse_args()
    source=Path(__file__).resolve().parents[1]/'examples/mechanical/elastic-limit-square.svg'
    snap=projects.new_project(args.out,source,{'panel_width_mm':100,'panel_height_mm':100})
    root,p=projects.load(args.out);p['name']='Démonstration limites — 3 mm / 1 mm';projects.save(root,p)
    m=p['mechanical'];m['mesh']['size_mm']=5
    m['material'].update(name='Acier de démonstration non qualifié',yield_strength_MPa=235,
        yield_strength_source='Valeur fictive de démonstration 235 MPa ; aucune nuance ni certification réelle',
        yield_thickness_min_mm=1,yield_thickness_max_mm=3)
    m['loads'].update(pressure_MPa=.1,gravity_m_s2=[0,0,0],application='repeated',cycles=100000)
    rows=[]
    for thickness in (3,1):
        _,p=projects.load(root);s=p['settings'];s['thickness_mm']=thickness
        projects.configure(root,s,m,p['raster']);projects.analyze_project(root)
        for solver in dict.fromkeys(args.solver):
            print(f'Calcul statique {solver}, t={thickness} mm',flush=True)
            snap=projects.calculate_project(root,1,solver,study=False);run=snap['runs'][0]
            if run['execution_status']!='completed':raise RuntimeError(f'Calcul échoué : {run["report_path"]}')
            results=run['results'];a=results['model_assessment']
            row={'id':run['id'],'solver':solver,'thickness_mm':thickness,'mass_kg':results['mass_kg'],
                 'max_displacement_mm':results['max_displacement_mm'],'max_von_mises_MPa':results['max_von_mises_MPa'],
                 'model_assessment':a,'numerical_status':run['numerical_status']}
            rows.append(row)
            print(f'  σVM={row["max_von_mises_MPa"]:.6g} MPa ; u={row["max_displacement_mm"]:.6g} mm ; {a["status"]}',flush=True)
    write_json(root/'demo-summary.json',{'purpose':'artificial_static_cases_not_material_qualification_or_fatigue_life',
        'pressure_MPa':.1,'cycles_metadata_only':100000,'study':False,'runs':rows})
    print(root.resolve())


if __name__=='__main__':main()
