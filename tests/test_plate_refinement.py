import importlib.util
import json
from pathlib import Path
import pytest

from oxypanel.plate_refinement import POINTS, compare_levels, sample
from oxypanel.solid_plate_reference import mesh_and_load, aster_decks, prepare as prepare_case
from oxypanel.mechanical_case import file_digest
from oxypanel.model import InputError


def assessment(t,scale=1.,residual=0.):
    # Physical, symmetric synthetic field independent of node numbering.
    values=[-scale*(1-(t['nodes'][n][0]/10)**2)*(1-(t['nodes'][n][1]/10)**2) for n in t['probes']]
    return {'loaded_probe_z_mm':values,'residual_probe_z_mm':[v*residual for v in values],
            'center_loaded_z_mm':-scale,'center_residual_z_mm':-scale*residual,'balance_pass':True}


def levels(pressure=.2,scales=(1,1,1),residual=0.):
    return [(t,assessment(t,s,residual)) for t,s in zip(
        [mesh_and_load(m,pressure) for m in [(4,4,2),(8,8,4),(12,12,6)]],scales)]


def test_physical_positions_match_three_meshes_despite_different_ids():
    cases=levels()
    assert len(POINTS)==17
    fields=[sample(t,a,'loaded_probe_z_mm') for t,a in cases]
    assert fields[0]==fields[1]==fields[2]
    assert len({t['center'] for t,_ in cases})==3
    report=compare_levels(cases)
    assert report['convergence_status']=='displacement_criterion_met'
    assert report['qualification_status']=='not_evaluated'


@pytest.mark.parametrize('fault',['missing','truncated','nonfinite','duplicate'])
def test_incomplete_or_invalid_samples_refused(fault):
    t,a=levels()[0]
    if fault=='missing':t['nodes'][t['center']]=(1,1,0)
    if fault=='truncated':a['loaded_probe_z_mm'].pop()
    if fault=='nonfinite':a['loaded_probe_z_mm'][0]=float('nan')
    if fault=='duplicate':t['probes'][0]=t['probes'][1]
    with pytest.raises(InputError):sample(t,a,'loaded_probe_z_mm')


def test_load_and_residual_convergence_are_separate_and_zero_is_bounded():
    assert compare_levels(levels(scales=(.5,.8,1)))['convergence_status']=='not_converged'
    cases=levels(4.,residual=.01)
    assert compare_levels(cases)['convergence_status']=='displacement_criterion_met'
    t,a=cases[-1];a['residual_probe_z_mm']=[v*2 for v in a['residual_probe_z_mm']]
    a['center_residual_z_mm']*=2
    report=compare_levels(cases)
    assert report['variations'][-1]['relative_field_change']['residual']==pytest.approx(.5)
    assert report['convergence_status']=='not_converged'
    assert compare_levels(levels(4.))['convergence_status']=='not_converged'
    elastic=compare_levels(levels())
    assert elastic['variations'][-1]['relative_field_change']['residual']==0


def test_third_mesh_has_valid_aster_records_and_required_size():
    t=mesh_and_load((12,12,6),4.)
    assert len(t['elements'])==864
    assert max(map(len,aster_decks(t)[0].splitlines()))<=80
    t,a=levels()[-1];a['balance_pass']=False
    cases=levels();cases[-1]=(t,a)
    assert compare_levels(cases)['convergence_status']=='not_converged'


def runner():
    path=Path(__file__).resolve().parents[1]/'scripts/run_plate_refinement.py'
    spec=importlib.util.spec_from_file_location('refinement_runner',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize('fault',[None,'input','raw','metadata','adapter'])
def test_historical_reuse_requires_recorded_inputs_outputs_and_same_adapter(tmp_path,monkeypatch,fault):
    module=runner();baseline=tmp_path/'baseline';sub=baseline/'elastic-L1'
    prepare_case(sub,(4,4,2),.2);dest=sub/'calculix';dest.mkdir()
    inputs={name:file_digest(sub/name) for name in ['panel.inp','panel.mail','panel.comm','panel.export','topology.json']}
    meta={'solver':'calculix','input_sha256':{'panel.inp':inputs['panel.inp']},'completed_without_solver_error':True}
    if fault=='metadata':meta['completed_without_solver_error']=False
    (dest/'run.json').write_text(json.dumps(meta));(dest/'panel.dat').write_text('recorded raw result')
    reference=tmp_path/'reference';reference.mkdir()
    (reference/'protocol.json').write_text(json.dumps({'jobs':[{'case':'elastic-L1','solver':'calculix',
        'input_sha256':inputs,'mesh':[4,4,2],'pressure_MPa':.2,'load_case':'elastic','level':1}]}))
    prefix='artifacts/pro73-plate-pilot-export-2026-09-25/elastic-L1/calculix/'
    (reference/'verification.json').write_text(json.dumps({'raw_artifact_hashes':{prefix+name:file_digest(dest/name) for name in ['run.json','panel.dat']}}))
    monkeypatch.setattr(module,'read_solver',lambda *a: [])
    monkeypatch.setattr(module,'assess',lambda *a: {'test_only':True})
    if fault=='input':(sub/'panel.inp').write_text('changed')
    if fault=='raw':(dest/'panel.dat').write_text('changed')
    if fault=='adapter':monkeypatch.setattr(module,'calculix_deck',lambda *a:'changed')
    if fault:
        with pytest.raises(InputError):module.historical_levels(baseline,reference)
    else:
        values,hashes=module.historical_levels(baseline,reference)
        assert len(values)==1 and len(hashes)==2


def test_missing_run_leaves_study_unassessed_and_does_not_read_results(tmp_path,monkeypatch):
    module=runner();(tmp_path/'protocol.json').write_text('{}')
    monkeypatch.setattr(module,'validate',lambda *a:{})
    monkeypatch.setattr(module,'run_pilot',lambda *a,**kw:{'results':[],'status':'insufficient'})
    result=module.run(tmp_path,{})
    assert result['convergence_status']=='not_evaluated' and result['curves']==[]


def test_actual_three_mesh_residual_is_not_mislabeled_converged():
    data=json.loads((Path(__file__).parent/'fixtures/plate-refinement-history.json').read_text())
    cases=[]
    for row in data['levels']:
        t=row['topology'];t['nodes']={int(n):xyz for n,xyz in t['nodes'].items()}
        cases.append((t,row['assessment']))
    report=compare_levels(cases)
    assert report['convergence_status']=='not_converged'
    assert report['qualification_status']=='not_evaluated'
    last=report['variations'][-1]['relative_field_change']
    assert last['loaded']==pytest.approx(.03654745,abs=1e-8)
    assert last['residual']==pytest.approx(.51701535,abs=1e-8)
