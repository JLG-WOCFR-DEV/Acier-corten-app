import importlib.util
from pathlib import Path

import pytest

from oxypanel.mechanical_case import MechanicalCase, read_geometry, read_json, write_json
from oxypanel.mechanical_study import TOLERANCES
from oxypanel.model import InputError

spec=importlib.util.spec_from_file_location('atelier_campaign',Path(__file__).resolve().parents[1]/'scripts/run_atelier_verification.py')
campaign=importlib.util.module_from_spec(spec);spec.loader.exec_module(campaign)


def test_prepared_campaign_uses_exact_catalog_sources_and_fixed_loads(tmp_path):
    folder=tmp_path/'campaign';protocol=campaign.prepare(folder)
    assert protocol['maximum_solver_runs']==16 and protocol['tolerances']==TOLERANCES
    assert [job['id'] for job in protocol['jobs']]==['solid','frondes','fentes','ramures']
    for job in protocol['jobs']:
        case,source=MechanicalCase.load(folder/job['case']);geometry=read_geometry(case,source)
        assert case.width_mm==900 and case.height_mm==1800 and case.thickness_mm==3
        assert case.loads.pressure_MPa==1e-5 and case.loads.gravity_m_s2==(0.,0.,0.)
        assert case.support=='clamped_perimeter' and case.mesh.max_levels==4
        assert case.resources.memory_mb==3072 and case.resources.timeout_seconds==360
        assert source.read_bytes()==(campaign.ROOT/'examples'/source.name).read_bytes()
        assert geometry.area>0 and geometry.geom_type=='Polygon'
    summary=campaign.summarize(folder)
    assert all(row['execution_status']=='not_started' for row in summary['rows'])


def test_changed_protocol_or_case_is_refused_before_any_solver(tmp_path):
    folder=tmp_path/'campaign';campaign.prepare(folder)
    path=folder/'inputs/solid.json';case=read_json(path);case['thickness_mm']=1;write_json(path,case)
    with pytest.raises(InputError,match='modifiés'):campaign.run(folder)
    assert not (folder/'solid').exists()


def test_existing_outputs_are_never_overwritten_or_relaunched(tmp_path,monkeypatch):
    folder=tmp_path/'campaign';protocol=campaign.prepare(folder)
    for job in protocol['jobs']:
        out=folder/job['output'];out.mkdir(parents=True)
        (out/'study.json').write_text('interrupted output without a valid manifest')
    def forbidden(*args,**kwargs):raise AssertionError('No solver should run')
    monkeypatch.setattr(campaign,'run_study',forbidden)
    result=campaign.run(folder)
    assert all(row['execution_status']=='proof_refused' and row['numerical_status']=='insufficient' for row in result['rows'])


def test_serialized_load_vectors_match_but_changed_loads_do_not(tmp_path):
    import json
    from oxypanel.mechanical import manifest
    folder=tmp_path/'campaign';protocol=campaign.prepare(folder);job=protocol['jobs'][0]
    out=folder/job['output'];out.mkdir(parents=True)
    case,_=MechanicalCase.load(folder/job['case'])
    # Failed result is intentionally retained; Python tuples become JSON arrays.
    data={'case':case.to_dict(),'solver':'aster','execution_status':'failed','numerical_status':'insufficient',
          'reason':'synthetic failure for serialization check','runs':[],'convergence':[]}
    write_json(out/'study.json',data);manifest(out)
    result=campaign.summarize(folder)['rows'][0]
    assert result['execution_status']=='failed' and result['reason']==data['reason']
    data['case']['loads']['pressure_MPa']=0.1;write_json(out/'study.json',data);manifest(out)
    assert campaign.summarize(folder)['rows'][0]['execution_status']=='proof_refused'


def test_pinned_runtime_refuses_new_calculations_but_allows_historical_summary(tmp_path,monkeypatch):
    folder=tmp_path/'campaign';campaign.prepare(folder)
    protocol=read_json(folder/'protocol.json');protocol['engine_sha256']='a'*64;protocol['maximum_solver_runs']=8
    write_json(folder/'protocol.json',protocol)
    frozen=read_json(folder/'preparation.json')
    frozen['files']['protocol.json']=campaign.file_digest(folder/'protocol.json');write_json(folder/'preparation.json',frozen)
    monkeypatch.setattr(campaign,'engine_digest',lambda:'b'*64)
    with pytest.raises(InputError,match='moteur diffère'):campaign.run(folder)
    assert not (folder/'solid').exists()
    assert campaign.summarize(folder)['new_solver_runs_policy']=='at most 8, fixed protocol'
