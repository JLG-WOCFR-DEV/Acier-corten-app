"""Verifier regressions with a known 3-4-5 vector, independent of any solver."""
import csv
import importlib.util
import json
from pathlib import Path
import pytest
from oxypanel.mechanical_case import file_digest,write_json
from oxypanel.model import InputError


def verifier():
    p=Path(__file__).resolve().parents[1]/'scripts/verify_interior_diagnostic.py'
    spec=importlib.util.spec_from_file_location('interior_verifier',p)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def fixture(root):
    protocol={'source_sha256':{},'reference':{'source_files_sha256':{},'image_id':'fixture'},'input_sha256':{},'resources':{}}
    write_json(root/'protocol.json',protocol)
    names=['phase','x_mm','y_mm','z_mm','a_ux_mm','a_uy_mm','a_uz_mm','b_ux_mm','b_uy_mm','b_uz_mm','delta_ux_mm','delta_uy_mm','delta_uz_mm','norm_delta_mm','region']
    with (root/'common-nodes.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(names)
        for phase in ('loaded','unloaded'):w.writerow([phase,0,0,0,0,0,0,3,4,0,3,4,0,5,'interior'])
    data={'protocol_sha256':file_digest(root/'protocol.json'),'raw_artifacts_sha256':{'common-nodes.csv':file_digest(root/'common-nodes.csv')},
          'execution':{'image_id':'fixture','resources':{},'execution_status':'completed','completed_without_solver_error':True},
          'extraction_status':'complete','global_spatial_convergence_status':'not_evaluated','qualification_status':'not_evaluated','reference_edge_status':'not_converged',
          'comparison':{'common_nodes':1,'first_nodes':1,'phases':[{'phase':phase,'all_common':{'max_vector_delta_mm':5,'relative_vector_delta':1,'max_uz_delta_mm':0,'relative_uz_delta':0}} for phase in ('loaded','unloaded')]}}
    write_json(root/'study.json',data)
    return data


def test_recompute_345_vector_without_running_solver(tmp_path):
    fixture(tmp_path);result=verifier().verify(tmp_path)
    assert result['csv_rows']==2 and result['solver_runs']==0
    assert [p['max_vector_delta_mm'] for p in result['extrema_recomputed']]==[5,5]
    assert result['global_spatial_convergence_status']=='not_evaluated'


@pytest.mark.parametrize('mutation',['summary','delta','nan','promotion','partial','image'])
def test_corrupt_claim_refused_even_with_refreshed_csv_hash(tmp_path,mutation):
    data=fixture(tmp_path);csv_path=tmp_path/'common-nodes.csv'
    if mutation=='summary':data['comparison']['phases'][0]['all_common']['relative_vector_delta']=.01
    if mutation=='delta':csv_path.write_text(csv_path.read_text().replace(',3,4,0,5,interior',',3,9,0,5,interior'))
    if mutation=='nan':csv_path.write_text(csv_path.read_text().replace('loaded,0,0,0','loaded,nan,0,0'))
    if mutation=='promotion':data['global_spatial_convergence_status']='converged'
    if mutation=='partial':data['comparison']['first_nodes']=2
    if mutation=='image':data['execution']['image_id']='other'
    data['raw_artifacts_sha256']['common-nodes.csv']=file_digest(csv_path)
    write_json(tmp_path/'study.json',data)
    with pytest.raises(InputError):verifier().verify(tmp_path)
