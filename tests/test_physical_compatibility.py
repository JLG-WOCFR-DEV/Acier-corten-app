"""Synthetic comparison fixtures; no solver or mechanical qualification."""
from dataclasses import replace
from pathlib import Path
import pytest
from shapely.geometry import box
from oxypanel.mechanical_case import MechanicalCase, Material, Loads, file_digest, write_json, read_json
from oxypanel.mechanical import manifest, physical_digest
from oxypanel.mechanical_study import compare_studies
from oxypanel.physical_compatibility import numeric_physical_digest
from oxypanel.model import InputError


def case(density=7850, **changes):
    return MechanicalCase('synthetic', 'source.wkt', 100, 200, 3,
                          'clamped_perimeter', Loads(.01),
                          material=Material(density_kg_m3=density), **changes)


def study(folder, c, geometry=None, status='satisfactory'):
    geometry=geometry if geometry is not None else box(0,0,100,200)
    level=folder/'level-1';level.mkdir(parents=True)
    (level/'source.wkt').write_text(geometry.wkt)
    c=replace(c,source_sha256=file_digest(level/'source.wkt'))
    write_json(level/'case.json',c.to_dict())
    fingerprint=physical_digest(c,geometry)
    write_json(level/'run.json',{'case':c.to_dict(),'physical_sha256':fingerprint})
    write_json(level/'samples.json',[{'xy_mm':[0.,0.],'u_mm':[0.,0.,1.]}])
    manifest(level)
    write_json(folder/'study.json',{'schema_version':1,'case':c.to_dict(),'physical_sha256':fingerprint,
        'solver':'aster','numerical_status':status,'runs':[{'directory':'level-1','execution_status':'completed',
        'results':{'max_displacement_mm':1.}}]})
    manifest(folder)


def test_numeric_identity_preserves_legacy_and_exact_physics():
    a,b=case(7850),case(7850.0);g=box(0,0,100,200)
    assert physical_digest(a,g)!=physical_digest(b,g)
    assert numeric_physical_digest(a,g)==numeric_physical_digest(b,g)
    for changed in (replace(a,thickness_mm=3.000000001),replace(a,loads=Loads(-.01)),
                    replace(a,material=replace(a.material,density_kg_m3=7850.000000001)),
                    replace(a,material=replace(a.material,name='Autre matière')),
                    replace(a,support='clamped_bottom')):
        assert numeric_physical_digest(a,g)!=numeric_physical_digest(changed,g)
    assert numeric_physical_digest(a,g)!=numeric_physical_digest(a,g.difference(box(20,20,30,30)))


@pytest.mark.parametrize('status',['satisfactory','not_converged'])
def test_verified_old_studies_compare_without_rewriting_files(tmp_path,status):
    a,b=tmp_path/'a',tmp_path/'b';study(a,case());study(b,case(7850.0),status=status)
    before={str(p):p.read_bytes() for root in (a,b) for p in root.rglob('*') if p.is_file()}
    result=compare_studies(a,b,tmp_path/'out')
    assert result['physical_compatibility']['scheme']=='normalized_numbers_v1'
    assert len(set(result['physical_compatibility']['historical_sha256']))==2
    assert result['characteristic_relative_error']==result['max_field_difference_over_peak']==0
    assert result['numerical_status']==('satisfactory' if status=='satisfactory' else 'insufficient')
    assert result['qualification_status']=='not_evaluated'
    assert before=={name:Path(name).read_bytes() for name in before}


def test_matching_legacy_id_remains_compatible(tmp_path):
    a,b=tmp_path/'a',tmp_path/'b';study(a,case());study(b,case())
    assert compare_studies(a,b,tmp_path/'out')['physical_compatibility']['scheme']=='legacy_sha256'


@pytest.mark.parametrize('change',['density','geometry','pressure','support','thickness'])
def test_real_physical_differences_still_refused(tmp_path,change):
    a,b=tmp_path/'a',tmp_path/'b';study(a,case());c=case(7850.0);g=box(0,0,100,200)
    if change=='density':c=replace(c,material=replace(c.material,density_kg_m3=7851))
    elif change=='geometry':g=g.difference(box(20,20,30,30))
    elif change=='pressure':c=replace(c,loads=Loads(-.01))
    elif change=='support':c=replace(c,support='clamped_bottom')
    elif change=='thickness':c=replace(c,thickness_mm=2)
    study(b,c,g)
    with pytest.raises(InputError,match='incompatibles'):compare_studies(a,b,tmp_path/'out')
    assert not (tmp_path/'out').exists()


@pytest.mark.parametrize('damage',['source_not_listed','source_changed','path_escape','case_changed','bool_density','root_case_changed','run_identity_changed'])
def test_numeric_equivalence_requires_complete_bound_evidence(tmp_path,damage):
    a,b=tmp_path/'a',tmp_path/'b';study(a,case());study(b,case(7850.0));level=b/'level-1'
    if damage=='source_not_listed':
        inventory=read_json(level/'manifest.json');del inventory['files']['source.wkt'];write_json(level/'manifest.json',inventory)
    elif damage=='source_changed':
        (level/'source.wkt').write_text(box(0,0,100,190).wkt);manifest(level)
    elif damage in ('path_escape','case_changed','bool_density'):
        data=read_json(level/'case.json')
        if damage=='path_escape':data['source']='../outside.wkt'
        else:data['material']['density_kg_m3']=True if damage=='bool_density' else 7800
        write_json(level/'case.json',data);manifest(level)
    elif damage=='root_case_changed':
        data=read_json(b/'study.json');data['case']['thickness_mm']=4;write_json(b/'study.json',data)
    else:
        data=read_json(level/'run.json');data['physical_sha256']='0'*64;write_json(level/'run.json',data);manifest(level)
    manifest(b)
    with pytest.raises((InputError,OSError)):compare_studies(a,b,tmp_path/'out')
    assert not (tmp_path/'out').exists()
