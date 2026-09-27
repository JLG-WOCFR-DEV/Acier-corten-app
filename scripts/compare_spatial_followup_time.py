"""Reproduce the post-hoc PRO77/PRO88 fixed-mesh time-step diagnostic, no solver."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from oxypanel.mechanical_case import file_digest,write_json
from oxypanel.plate_fields import read_fields
from oxypanel.plate_surface import split_displacements
from oxypanel.solid_plate_reference import load_topology,assess
from oxypanel.graded_plate import compare_reference


def main():
    old=ROOT/'artifacts/pro77-edge-refinement-2026-09-25/edge-2'
    new=ROOT/'artifacts/pro88-spatial-followup-2026-09-27/edge-2'
    proof=json.loads((ROOT/'docs/verification/pro77-edge-refinement-2026-09-25/verification.json').read_text())['raw_artifacts_sha256']
    for n in ('panel.inp','topology.json','calculix/run.json','calculix/panel.dat'):
        if file_digest(old/n)!=proof[str((old/n).relative_to(ROOT))]:
            raise ValueError('Référence temporelle modifiée')
    t=load_topology(new)
    if t!=load_topology(old):
        raise ValueError('Maillages différents')
    p0,f0=read_fields((old/'calculix/panel.dat').read_text(),t)
    text,_=split_displacements((new/'calculix/panel.dat').read_text(),t)
    p1,f1=read_fields(text,t)
    change=compare_reference((t,assess(t,p0)),t,assess(t,p1),scope='post-hoc step-size comparison on fixed edge-2 mesh; no new acceptance gate')
    fields=[]
    for a,b in zip(f0,f1):
        pairs=list(zip(a['points'],b['points']))
        if a['time']!=b['time'] or any((x['element'],x['point'],x['xyz_mm'])!=(y['element'],y['point'],y['xyz_mm']) for x,y in pairs):
            raise ValueError('Points de comparaison différents')
        scale=max(max(x['peeq'] for x,y in pairs),max(y['peeq'] for x,y in pairs),1e-10)
        fields.append({'time':a['time'],'points':len(pairs),
                       'max_peeq_relative_change':max(abs(x['peeq']-y['peeq']) for x,y in pairs)/scale,
                       'max_stress_component_difference_over_yield':max(abs(i-j) for x,y in pairs for i,j in zip(x['stress_MPa'],y['stress_MPa']))/250})
    result={'scope':change['scope'],'displacements':change['relative_common_field_change'],'fields':fields,
            'qualification_status':'not_evaluated','sources_sha256':{str((base/n).relative_to(ROOT)):file_digest(base/n)
                for base in (old,new) for n in ('panel.inp','topology.json','calculix/run.json','calculix/panel.dat')}}
    write_json(ROOT/'docs/verification/pro88-spatial-followup/temporal-level2-diagnostic.json',result)


if __name__=='__main__':
    main()
