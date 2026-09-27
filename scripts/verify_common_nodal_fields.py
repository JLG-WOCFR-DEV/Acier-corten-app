"""Recompute PRO97 summary extrema from the portable CSV and check input hashes."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from oxypanel.mechanical_case import file_digest,write_json


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagnostic',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();data=json.loads(args.diagnostic.read_text());folder=args.diagnostic.parent
    assert file_digest(folder/'common-nodes.csv')==data['csv_sha256']
    assert file_digest(ROOT/'scripts/analyze_common_nodal_fields.py')==data['analysis_source_sha256']
    assert file_digest(ROOT/'docs/mechanics/PRO97_NODAL_DIAGNOSTIC.md')==data['protocol_sha256']
    for ref in data['references'].values():
        for name,sha in ref['source_files_sha256'].items():assert file_digest(ROOT/name)==sha,name
    with (folder/'common-nodes.csv').open() as stream:rows=list(csv.DictReader(stream))
    for pair in data['pairs']:
        assert pair['global_spatial_convergence_status']=='not_evaluated'
        for phase in pair['phases']:
            group=[r for r in rows if r['pair']==pair['pair'] and r['phase']==phase['phase']]
            assert len(group)==pair['common_nodes']
            assert len({(r['x_mm'],r['y_mm'],r['z_mm']) for r in group})==len(group)
            computed=[];scale=1e-6;zscale=1e-6
            for row in group:
                a=[float(row['a_u'+axis+'_mm']) for axis in 'xyz'];b=[float(row['b_u'+axis+'_mm']) for axis in 'xyz']
                d=[v-u for u,v in zip(a,b)];norm=math.sqrt(sum(v*v for v in d))
                assert all(math.isfinite(v) for v in [*a,*b,*d,norm])
                for axis,value in zip('xyz',d):assert math.isclose(value,float(row['delta_u'+axis+'_mm']),rel_tol=1e-12,abs_tol=1e-15)
                assert math.isclose(norm,float(row['norm_delta_mm']),rel_tol=1e-12,abs_tol=1e-15)
                scale=max(scale,*(math.sqrt(sum(v*v for v in u)) for u in (a,b)));zscale=max(zscale,abs(a[2]),abs(b[2]))
                computed.append((norm,abs(d[2])))
            actual=phase['all_common']
            assert math.isclose(max(x[0] for x in computed),actual['max_vector_delta_mm'],rel_tol=1e-12,abs_tol=1e-15)
            assert math.isclose(max(x[1] for x in computed),actual['max_uz_delta_mm'],rel_tol=1e-12,abs_tol=1e-15)
            assert math.isclose(max(x[0] for x in computed)/scale,actual['relative_vector_delta'],rel_tol=1e-12,abs_tol=1e-15)
            assert math.isclose(max(x[1] for x in computed)/zscale,actual['relative_uz_delta'],rel_tol=1e-12,abs_tol=1e-15)
    assert data['solver_runs']==0 and data['global_spatial_convergence_status']=='not_evaluated'
    result={'input_hashes_match':True,'csv_rows':len(rows),'extrema_and_normalization_recomputed':True,
            'diagnostic_sha256':file_digest(args.diagnostic),'csv_sha256':data['csv_sha256'],
            'solver_runs':0,'qualification_status':'not_evaluated'}
    write_json(args.out,result);print(json.dumps(result,indent=2))


if __name__=='__main__':main()
