"""Record provenance and actual accepted increments for a finished PRO88 series."""
import argparse
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from oxypanel.mechanical_case import file_digest, write_json


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    folder=args.study.resolve().parent
    p=json.loads((folder/'protocol.json').read_text())
    study=json.loads(args.study.read_text())
    if file_digest(folder/'protocol.json') != study['protocol_sha256']:
        raise ValueError('Protocole modifié')
    if any(file_digest(ROOT/n)!=h for n,h in p['source_sha256'].items()):
        raise ValueError('Sources différentes du protocole préparé')
    if any(file_digest(ROOT/n)!=h for n,h in p['reference_sha256'].items()):
        raise ValueError('Référence modifiée')
    runs=[]
    for row in study['results']:
        sub=folder/row['id']
        meta=json.loads((sub/'calculix/run.json').read_text())
        if meta != row['execution']:
            raise ValueError('Métadonnées incohérentes')
        record={'id':row['id'],'execution_status':meta['execution_status'],
                'seconds':meta['wall_seconds_including_container'],'resources':meta['resources']}
        if meta['completed_without_solver_error']:
            entries=[]
            for line in (sub/'calculix/panel.sta').read_text().splitlines():
                words=line.split()
                if len(words)==7 and all(word.isdigit() for word in words[:4]):
                    entries.append({'step':int(words[0]),'increment':int(words[1]),
                                    'time':float(words[4]),'dt':float(words[6])})
            times=[r['time'] for r in entries]
            if (not entries or abs(times[-1]-2)>1e-7 or
                    any(not 0<b-a<=.0250001 for a,b in zip([0.]+times,times)) or
                    any(not 0<r['dt']<=.0250001 for r in entries)):
                raise ValueError('Historique des incréments incomplet ou pas excessif')
            if {r['step'] for r in entries}!={1,2} or not any(abs(t-1)<1e-7 for t in times):
                raise ValueError('Étape complète absente')
            record.update(accepted_increments=len(entries),max_actual_step=max(r['dt'] for r in entries),
                          force_error=row['assessment']['force_error'],moment_error=row['assessment']['moment_error'],
                          surface_node_count=row['surface_node_count'],surface_triangles=row['surface_triangles'])
        runs.append(record)
    raw={str(path.relative_to(ROOT)):file_digest(path) for path in sorted(folder.rglob('*')) if path.is_file()}
    result={'task':'PRO88-SPATIAL-FOLLOWUP','source_hashes_match_protocol':True,
            'reference_hashes_unchanged':True,'runs':runs,'curve':study['curve'],
            'edge_convergence_status':study['edge_convergence_status'],
            'global_spatial_convergence_status':study['global_spatial_convergence_status'],
            'qualification_status':'not_evaluated','ui_modified':False,'raw_artifacts_sha256':raw}
    write_json(args.out,result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('raw_artifacts_sha256','curve')},indent=2))


if __name__=='__main__':
    main()
