import json
from pathlib import Path
import numpy as np
import pytest
from shapely.geometry import box
from oxypanel.mesh_diagnostics import triangle_defects,write_defect_report
from oxypanel.failure_diagnostics import mesh_quality_failure


def test_defects_have_exact_coordinates_and_keep_all_failure_reasons():
    points=np.array([[[0.,0.],[10.,0.],[10.,.01]],[[20.,0.],[21.,0.],[20.,1.]],[[0.,0.],[0.,1.],[1.,0.]]])
    angles=np.array([[.05,90,89.95],[45,45,90],[45,90,45]])
    d=triangle_defects(points,[[1,2,3],[4,5,6],[7,8,9]],angles,np.array([.05,.5,-.5]),np.array([False,True,False]))
    assert d['count']==3 and not d['truncated']
    rows={r['triangle_index']:r for r in d['items']}
    assert rows[0]['vertices_mm']==points[0].tolist()
    assert rows[0]['codes']==['angle_at_or_below_one_degree']
    assert rows[1]['codes']==['centroid_outside_metal']
    assert rows[2]['codes']==['degenerate_or_inverted']
    assert d['items'][0]['triangle_index']==2


def test_report_size_is_bounded_and_nonfinite_angle_is_json_null():
    points=np.repeat(np.array([[[0.,0.],[1.,0.],[0.,1.]]]),105,axis=0)
    angles=np.ones((105,3));angles[0,0]=np.nan
    d=triangle_defects(points,[[1,2,3]]*105,angles,np.ones(105),np.zeros(105,dtype=bool))
    assert d['count']==105 and len(d['items'])==100 and d['truncated']
    assert d['items'][0]['minimum_angle_deg'] is None
    json.dumps(d,allow_nan=False)
    assert triangle_defects(points[:1],[[1,2,3]],np.full((1,3),60.),np.ones(1),np.zeros(1,dtype=bool))['count']==0


def test_html_preserves_y_up_and_reuses_outline_for_zoom(tmp_path):
    p=np.array([[[1.,20.],[2.,20.],[1.,21.]]])
    d=triangle_defects(p,[[1,2,3]],np.array([[.5,89.5,90]]),np.ones(1),np.zeros(1,dtype=bool))
    path=tmp_path/'defects.html';write_defect_report(path,box(0,0,100,200),d)
    h=path.read_text()
    assert 'viewBox="0 -200 100 200"' in h and 'scale(1,-1)' in h
    assert h.count('id="metal"')==1 and h.count('<details>')==1
    assert '<script' not in h and 'Triangle 1' in h
    issue=mesh_quality_failure([{'directory':'mesh-attempt-1','algorithm':6,'quality':{'triangle_defects':d,'minimum_angle_deg':.5}}])
    assert 'mesh-attempt-1/defects.html' in issue['evidence']


@pytest.mark.mesh
def test_refused_real_mesh_writes_linked_report(tmp_path):
    import subprocess,sys
    source=tmp_path/'thin.wkt';source.write_text('POLYGON ((0 0,100 0,100 0.05,0 0))')
    out=tmp_path/'mesh'
    result=subprocess.run([sys.executable,'-m','oxypanel.mesh_worker',str(source),str(out),'--size','40','--height','200'],capture_output=True,text=True,timeout=20)
    assert result.returncode==0,result.stderr
    q=json.loads((out/'quality.json').read_text())
    assert not q['passed_basic_checks'] and q['triangle_defects']['count']>0
    issue=mesh_quality_failure([{'directory':'mesh','algorithm':6,'quality':q}])
    assert 'mesh/defects.html' in issue['evidence'] and (out/'defects.html').is_file()
