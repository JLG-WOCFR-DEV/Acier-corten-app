"""Re-read PRO92 inputs, raw fields, increments and comparison without a solver."""
import argparse
import json
from pathlib import Path
from run_thickness_diagnostic import ROOT,BASE,PROOF,check,extract,compare
from oxypanel.mechanical_case import file_digest,write_json


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();folder=args.study.resolve().parent
    p=json.loads((folder/'protocol.json').read_text())
    study=json.loads(args.study.read_text())
    if file_digest(folder/'protocol.json')!=study['protocol_sha256'] or file_digest(PROOF)!=p['reference_proof_sha256']:
        raise ValueError('Protocole ou preuve de référence modifié')
    check(ROOT,p['source_sha256']);check(ROOT,p['reference_sha256'])
    check(folder/'z8',p['input_sha256']);check(folder,study['raw_artifacts_sha256'])
    meta=json.loads((folder/'z8/calculix/run.json').read_text())
    if meta!=study['execution']:raise ValueError('Exécution différente du bilan')
    result={'task':'PRO92-THICKNESS','extraction_status':study['extraction_status'],
            'source_and_raw_hashes_verified':True,'reference_unchanged':True,
            'global_spatial_convergence_status':study['global_spatial_convergence_status'],
            'qualification_status':study['qualification_status'],'ui_modified':False,
            'study_sha256':file_digest(args.study),'execution':meta}
    if study['extraction_status']=='complete':
        if (not meta['completed_without_solver_error'] or meta['image_id']!=p['image_id']
                or meta['resources']!=p['resources']
                or meta['input_sha256']!={'panel.inp':p['input_sha256']['panel.inp']}):
            raise ValueError('Provenance ou fin de calcul incompatible')
        t0,a0,f0,_,s0=extract(BASE);t1,a1,f1,scene,s1=extract(folder/'z8')
        comparison=compare((t0,a0),(t1,a1))
        if (study['reference']!={'assessment':a0,'fields':f0,'increments':s0}
                or study['candidate']!={'assessment':a1,'fields':f1,'increments':s1}
                or study['comparison']!=comparison):
            raise ValueError('Champs ou comparaison différents des bruts')
        saved=json.loads((folder/'z8/surface.json').read_text())
        # Round trip normalizes tuple coordinates to their JSON representation.
        if saved!=json.loads(json.dumps(scene)):raise ValueError('Surface différente des nœuds calculés')
        field_changes=[]
        for first,second in zip(f0['phases'],f1['phases']):
            a,b=first['regions']['all'],second['regions']['all']
            field_changes.append({'time':first['time'],
                'relative_changes':{key:abs(a[key]-b[key])/max(abs(a[key]),abs(b[key]),1e-10)
                    for key in ('peeq_volume_integral_mm3','estimated_plastic_volume_mm3','max_peeq')},
                'maximum_peeq_positions_mm':[a['max_peeq_xyz_mm'],b['max_peeq_xyz_mm']]})
        result.update(comparison=comparison,accepted_increments=s1,
                      force_error=a1['force_error'],moment_error=a1['moment_error'],
                      surface_nodes=study['surface_nodes'],surface_triangles=study['surface_triangles'],
                      field_diagnostics={'phases':field_changes,'maxima_are_not_pointwise_comparisons':True})
    write_json(args.out,result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('execution','comparison')},indent=2))


if __name__=='__main__':main()
