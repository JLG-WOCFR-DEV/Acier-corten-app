import csv
import importlib.util
from pathlib import Path
import pytest
from oxypanel.mechanical_case import file_digest, write_json
from oxypanel.model import InputError


def module():
    path = Path(__file__).resolve().parents[1]/'scripts/verify_quarter_refinement_csv.py'
    spec = importlib.util.spec_from_file_location('refinement_csv', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def case(tmp_path, monkeypatch):
    m = module()
    monkeypatch.setattr(m, 'ROOT', tmp_path)
    ident = 'PRO118-QUARTER-THICKNESS-v1'
    monkeypatch.setitem(m.SPECS, ident, ('reference', 'old', 'new', 'thickness_sensitivity_status', 'thickness_displacement_criterion_met'))
    old, folder = tmp_path/'reference', tmp_path/'candidate'
    (old/'old').mkdir(parents=True)
    (folder/'new').mkdir(parents=True)
    write_json(old/'old/topology.json', {'nodes': {'1': [0,0,0], '2': [1,0,0]}})
    write_json(old/'study.json', {'raw_artifacts_sha256': {'old/topology.json': file_digest(old/'old/topology.json')}})
    write_json(folder/'new/topology.json', {'nodes': {'1': [0,0,0], '2': [1,0,0], '3': [0,0,.5]}})
    write_json(folder/'protocol.json', {'id': ident, 'tolerance': .01, 'reference_study_sha256': file_digest(old/'study.json')})
    rows=[]
    for phase in ('loaded','unloaded'):
        for x in (-1.,0.,1.):
            rows.append(dict(phase=phase,x_mm=x,y_mm=0,z_mm=0,a_ux_mm=0,a_uy_mm=0,a_uz_mm=1,
                b_ux_mm=0,b_uy_mm=0,b_uz_mm=1.005,delta_ux_mm=0,delta_uy_mm=0,delta_uz_mm=.005,norm_delta_mm=.005))
    with (folder/'common-nodes.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    phases=[]
    for phase,time in (('loaded',1.),('unloaded',2.)):
        phases.append({'phase':phase,'time':time,'vector_scale_mm':1.005,'uz_scale_mm':1.005,
            'all_common':{'nodes':3,'max_vector_delta_mm':.005,'max_uz_delta_mm':.005,'relative_vector_delta':.005/1.005,
                'relative_uz_delta':.005/1.005,'vector_position_mm':[-1,0,0],'uz_position_mm':[-1,0,0],'vector_components_mm':[0,0,.005]}})
    study={'id':ident,'extraction_status':'complete','protocol_sha256':file_digest(folder/'protocol.json'),
        'global_spatial_convergence_status':'not_evaluated','qualification_status':'not_evaluated','historical_full_pair_status':'above_1_percent',
        'comparison':{'nodes':{'first_nodes':3,'second_nodes':4,'common_nodes':3,'first_coverage':1.,'second_coverage':.75,'phases':phases},
            'thickness_sensitivity_status':'thickness_displacement_criterion_met'},
        'raw_artifacts_sha256':{name:file_digest(folder/name) for name in ('new/topology.json','common-nodes.csv')}}
    write_json(folder/'study.json',study)
    return m,folder,study,rows


def test_analytic_csv_and_distinct_node_coverage(case):
    m,folder,_,_=case
    result=m.verify(folder)
    assert result['csv_rows']==6 and result['solver_runs']==0
    assert result['phases_recomputed'][1]['relative_vector_delta']==pytest.approx(.005/1.005)


@pytest.mark.parametrize('fault',['duplicate','missing','nan','delta','norm','phase','position'])
def test_corrupt_rows_rejected_even_with_updated_digest(case,fault):
    m,folder,study,rows=case
    if fault=='duplicate': rows[1]=dict(rows[0])
    if fault=='missing': rows.pop()
    if fault=='nan': rows[0]['b_uz_mm']='nan'
    if fault=='delta': rows[0]['delta_uz_mm']=.006
    if fault=='norm': rows[0]['norm_delta_mm']=.006
    if fault=='phase': rows[0]['phase']='unexpected'
    if fault=='position': rows[0]['x_mm']=-2
    with (folder/'common-nodes.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    study['raw_artifacts_sha256']['common-nodes.csv']=file_digest(folder/'common-nodes.csv')
    write_json(folder/'study.json',study)
    with pytest.raises(InputError): m.verify(folder)


@pytest.mark.parametrize('fault',['global','coverage','max_position','scale','local','components'])
def test_summary_claims_checked_against_data(case,fault):
    m,folder,study,_=case
    n=study['comparison']['nodes']
    if fault=='global': study['qualification_status']='qualified'
    if fault=='coverage': n['second_coverage']=1.
    if fault=='max_position': n['phases'][0]['all_common']['vector_position_mm']=[2,0,0]
    if fault=='scale': n['phases'][0]['vector_scale_mm']=2.
    if fault=='local': study['comparison']['thickness_sensitivity_status']='insufficient'
    if fault=='components': n['phases'][0]['all_common']['vector_components_mm']=[]
    write_json(folder/'study.json',study)
    with pytest.raises(InputError): m.verify(folder)


def test_an_honest_failed_criterion_remains_a_verifiable_result(case):
    m,folder,study,rows=case
    for r in rows:
        r.update(b_uz_mm=1.02,delta_uz_mm=.02,norm_delta_mm=.02)
    with (folder/'common-nodes.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    for p in study['comparison']['nodes']['phases']:
        p.update(vector_scale_mm=1.02,uz_scale_mm=1.02)
        p['all_common'].update(max_vector_delta_mm=.02,max_uz_delta_mm=.02,relative_vector_delta=.02/1.02,
            relative_uz_delta=.02/1.02,vector_components_mm=[0,0,.02])
    study['comparison']['thickness_sensitivity_status']='insufficient'
    study['raw_artifacts_sha256']['common-nodes.csv']=file_digest(folder/'common-nodes.csv')
    write_json(folder/'study.json',study)
    assert m.verify(folder)['local_status']=='insufficient'
