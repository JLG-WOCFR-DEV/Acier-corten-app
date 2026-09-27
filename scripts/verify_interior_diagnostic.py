"""Read-only PRO100 verification of preserved outputs and CSV displacement extrema."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from oxypanel.mechanical_case import file_digest,write_json
from oxypanel.model import InputError


def require(value,message):
    if not value:raise InputError(message)


def verify(folder):
    data=json.loads((folder/'study.json').read_text());p=json.loads((folder/'protocol.json').read_text())
    require(data['protocol_sha256']==file_digest(folder/'protocol.json'),'Protocole non lié au résultat')
    for name,sha in data['raw_artifacts_sha256'].items():
        path=folder/name
        require(not Path(name).is_absolute() and path.resolve().is_relative_to(folder.resolve()),'Artefact externe')
        require(file_digest(path)==sha,'Artefact modifié : '+name)
    for name,sha in p['source_sha256'].items():require(file_digest(ROOT/name)==sha,'Source modifiée : '+name)
    for name,sha in p['reference']['source_files_sha256'].items():require(file_digest(ROOT/name)==sha,'Référence modifiée : '+name)
    for name,sha in p['input_sha256'].items():require(file_digest(folder/'interior'/name)==sha,'Entrée modifiée : '+name)
    require(data['execution']['image_id']==p['reference']['image_id'],'Image différente')
    require(data['execution']['resources']==p['resources'],'Ressources différentes')
    require(data['global_spatial_convergence_status']=='not_evaluated' and data['qualification_status']=='not_evaluated' and data['reference_edge_status']=='not_converged','Promotion de statut interdite')
    result={'study_sha256':file_digest(folder/'study.json'),'raw_hashes_match':True,'source_hashes_match':True,
            'execution_status':data['execution']['execution_status'],'extraction_status':data['extraction_status'],
            'global_spatial_convergence_status':'not_evaluated','qualification_status':'not_evaluated','solver_runs':0}
    if data['extraction_status']!='complete':return result
    require(data['execution']['completed_without_solver_error'],'Exécution non réussie')
    comparison=data['comparison'];rows=list(csv.DictReader((folder/'common-nodes.csv').open()))
    require(len(rows)==2*comparison['common_nodes'],'Nombre de lignes incohérent')
    recomputed=[]
    for phase in comparison['phases']:
        group=[r for r in rows if r['phase']==phase['phase']]
        positions={(r['x_mm'],r['y_mm'],r['z_mm']) for r in group}
        require(len(group)==len(positions)==comparison['common_nodes'],'Positions manquantes ou dupliquées')
        maximum=zmaximum=0.;scale=zscale=1e-6
        for row in group:
            values=[float(row[k]) for k in ('x_mm','y_mm','z_mm','a_ux_mm','a_uy_mm','a_uz_mm','b_ux_mm','b_uy_mm','b_uz_mm')]
            require(all(math.isfinite(v) for v in values),'Valeur non finie')
            a,b=values[3:6],values[6:9];delta=[v-u for u,v in zip(a,b)]
            norm=math.sqrt(sum(v*v for v in delta))
            for axis,v in zip('xyz',delta):require(math.isclose(v,float(row['delta_u'+axis+'_mm']),rel_tol=1e-12,abs_tol=1e-15),'Différence CSV incorrecte')
            require(math.isclose(norm,float(row['norm_delta_mm']),rel_tol=1e-12,abs_tol=1e-15),'Norme CSV incorrecte')
            maximum=max(maximum,norm);zmaximum=max(zmaximum,abs(delta[2]))
            scale=max(scale,math.sqrt(sum(v*v for v in a)),math.sqrt(sum(v*v for v in b)));zscale=max(zscale,abs(a[2]),abs(b[2]))
        metrics={'max_vector_delta_mm':maximum,'relative_vector_delta':maximum/scale,'max_uz_delta_mm':zmaximum,'relative_uz_delta':zmaximum/zscale}
        for name,value in metrics.items():require(math.isclose(value,phase['all_common'][name],rel_tol=1e-12,abs_tol=1e-15),'Maximum ou normalisation incorrects : '+name)
        recomputed.append({'phase':phase['phase'],**metrics})
    require(comparison['first_nodes']==comparison['common_nodes'],'La référence doit être entièrement incluse')
    result.update(csv_rows=len(rows),extrema_recomputed=recomputed,csv_sha256=file_digest(folder/'common-nodes.csv'))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--study',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();result=verify(args.study.resolve().parent);write_json(args.out,result);print(json.dumps(result,indent=2))


if __name__=='__main__':main()
