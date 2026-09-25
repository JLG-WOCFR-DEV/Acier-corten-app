import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from oxypanel.bending_reference import Strip, deck, read_phases, section_quadrature
from oxypanel.model import InputError


@pytest.mark.parametrize('factor', [0,.5,-.5,1.25,-1.25])
def test_section_quadrature_finds_the_applied_moment_and_converges(factor):
    strip=Strip(); moment=factor*strip.yield_moment_Nmm
    result=section_quadrature(strip,moment,64)
    assert result['integrated_moment_Nmm'] == pytest.approx(moment,abs=1e-10)
    ref=result['reference']
    if abs(factor)<=1:
        assert result['residual_tip_z_mm'] == 0
        assert result['tip_z_mm'] == pytest.approx(ref['tip_z_mm'],abs=1e-12)
    else:
        assert result['residual_tip_z_mm'] == pytest.approx(ref['residual_tip_z_mm'],rel=.001)
        coarse=section_quadrature(strip,moment,4)
        assert abs(coarse['residual_tip_z_mm']-ref['residual_tip_z_mm']) > abs(result['residual_tip_z_mm']-ref['residual_tip_z_mm'])


def test_sixteen_layers_cannot_alone_explain_the_recorded_residual_error():
    strip=Strip()
    result=section_quadrature(strip,1.25*strip.yield_moment_Nmm,16)
    assert abs(result['residual_tip_z_mm']/result['reference']['residual_tip_z_mm']-1) < .01


@pytest.mark.parametrize('layers',[True,0,3,258,2.5])
def test_quadrature_bounds(layers):
    with pytest.raises(InputError):
        section_quadrature(Strip(),100,layers)


def groups_from_deck(text):
    groups={};current=None
    for line in text.splitlines():
        if line.startswith('*NSET, NSET='):
            current=line.split('=')[-1];groups[current]=[]
        elif line.startswith('*'):
            current=None
        elif current:
            groups[current].extend(int(n.strip()) for n in line.split(','))
    return groups


@pytest.mark.parametrize('mode',['midline','center'])
def test_actual_support_groups_remove_exactly_all_six_rigid_body_modes(mode):
    text,topology=deck(Strip(),100,(4,2,4),root_vertical=mode)
    groups=groups_from_deck(text); rows=[]
    for group,dof in [('ROOT',0),('SYM',1),('ROOTZ',2)]:
        for n in groups[group]:
            x,y,z=topology['nodes'][n]
            rows.append([[1,0,0,0,z,-y],[0,1,0,-z,0,x],[0,0,1,y,-x,0]][dof])
    assert np.linalg.matrix_rank(rows)==6
    assert len(groups['ROOTZ']) == (1 if mode=='center' else 5)


def test_invalid_support_is_refused():
    with pytest.raises(InputError):
        deck(Strip(),100,(4,2,4),root_vertical='free')


def test_existing_default_deck_is_unchanged():
    text,_=deck(Strip(),1.25*Strip().yield_moment_Nmm,(16,2,16))
    # Fingerprint fixed in PRO71's v2 protocol before the new support option.
    assert hashlib.sha256(text.encode()).hexdigest() == '4e27dc1128dc93b41b0630504c111a2ad6ab098b579384b932c532ca2ba3b96f'


def diagnostic_module():
    path=Path(__file__).resolve().parents[1]/'scripts/run_bending_diagnostics.py'
    spec=importlib.util.spec_from_file_location('bending_diagnostics',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_failed_baseline_is_not_reused(tmp_path):
    module=diagnostic_module()
    text,_=deck(Strip(),1.25*Strip().yield_moment_Nmm,(16,2,16))
    (tmp_path/'panel.inp').write_text(text);(tmp_path/'calculix').mkdir()
    (tmp_path/'calculix/run.json').write_text(json.dumps({'execution_status':'failed'}))
    with pytest.raises(InputError,match='référence existante'):
        module.verified_baseline(tmp_path)


def baseline_fixture(folder):
    """Synthetic failed-physics result, solely for orchestration tests."""
    folder.mkdir();(folder/'calculix').mkdir()
    text,topology=deck(Strip(),1.25*Strip().yield_moment_Nmm,(16,2,16))
    (folder/'panel.inp').write_text(text)
    rows=[]
    for time in (1,2):
        rows.append(f'displacements (vx,vy,vz) for set PROBES and time {time}')
        rows.extend(f'{n} 0 0 0' for n in topology['probes'])
        rows.append(f'forces (fx,fy,fz) for set ROOT and time {time}')
        rows.extend(f'{n} 0 0 0' for n in topology['root'])
    dat='\n'.join(rows)+'\n'
    (folder/'calculix/panel.dat').write_text(dat)
    (folder/'phases.json').write_text(json.dumps(read_phases(dat,topology)))
    (folder/'calculix/run.json').write_text(json.dumps({
        'execution_status':'completed','completed_without_solver_error':True,
        'image_id':'synthetic-test-image','input_sha256':{'panel.inp':hashlib.sha256(text.encode()).hexdigest()}}))
    return folder


def test_preparation_does_not_solve_and_fixes_separate_diagnostic_changes(tmp_path,monkeypatch):
    module=diagnostic_module()
    monkeypatch.setattr(module,'execute',lambda *a,**k: pytest.fail('No solve during preparation'))
    protocol=module.prepare(tmp_path/'prepared',baseline_fixture(tmp_path/'baseline'))
    width,root,narrow=protocol['jobs']
    assert width['strip']==root['strip'] and width['mesh']==(16,4,16)
    assert root['root_vertical']=='center' and root['mesh']==(16,2,16)
    assert narrow['strip']['width_mm']==1
    assert narrow['moment_Nmm']==pytest.approx(root['moment_Nmm']/5)
    assert narrow['root_vertical']=='midline' and narrow['mesh']==root['mesh']
    assert not protocol['baseline']['assessment']['reference_and_balance_pass']


@pytest.mark.parametrize('status',['cancelled','timed_out'])
def test_diagnostics_stop_after_interruption(tmp_path,monkeypatch,status):
    module=diagnostic_module();folder=tmp_path/'prepared'
    protocol=module.prepare(folder,baseline_fixture(tmp_path/'baseline'));calls=[]
    def execute(*args,**kwargs):
        calls.append(args)
        return {'execution_status':status,'completed_without_solver_error':False}
    monkeypatch.setattr(module,'execute',execute)
    summary=module.run(folder,protocol)
    assert len(calls)==1 and len(summary['not_started'])==2
    assert not summary['execution_complete']
    assert summary['numerical_status']=='diagnostic_only'


def test_changed_input_and_inconsistent_baseline_are_refused(tmp_path,monkeypatch):
    module=diagnostic_module();folder=tmp_path/'prepared';baseline=baseline_fixture(tmp_path/'baseline')
    protocol=module.prepare(folder,baseline)
    (folder/protocol['jobs'][0]['id']/'panel.inp').write_text('changed')
    monkeypatch.setattr(module,'execute',lambda *a,**k: pytest.fail('Changed input must not run'))
    with pytest.raises(InputError,match='Entrée modifiée'):
        module.run(folder,protocol)
    (baseline/'phases.json').write_text('[]')
    with pytest.raises(InputError,match='divergent'):
        module.verified_baseline(baseline)
