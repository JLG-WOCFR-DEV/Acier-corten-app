from html.parser import HTMLParser
from pathlib import Path
import pytest
from oxypanel import projects, review_package
from oxypanel.mechanical import manifest
from oxypanel.mechanical_case import digest, read_json, write_json
from oxypanel.motif_catalog import open_motif
from oxypanel.model import InputError


@pytest.fixture
def project(tmp_path):
    root=tmp_path/'project';open_motif(root,'atelier-canopee');projects.analyze_project(root)
    return root


def attach_run(root):
    built=projects.build_case(root,1);project=built['project'];case=built['case'].to_dict()
    job=root/'calculations/calculation-fixture';result=job/'result';result.mkdir(parents=True)
    write_json(job/'input-case.json',case)
    write_json(result/'run.json',{'schema_version':1,'kind':'MechanicalRun','solver':'aster','case':case,
        'execution_status':'completed','numerical_status':'not_evaluated',
        'results':{'mass_kg':1,'max_displacement_mm':.1,'max_von_mises_MPa':1}})
    (result/'report.html').write_text('<html><p>Fixture de lecture, aucun solveur exécuté</p></html>')
    manifest(result)
    project['history'].append({'id':'calculation-fixture','directory':'calculations/calculation-fixture',
        'revision':project['active_revision'],'configuration_sha256':digest({'settings':project['settings'],'mechanical':project['mechanical']}),
        'panel':1,'solver':'aster','study':False,'created_utc':'2026-09-25T00:00:00+00:00','execution_status':'completed'})
    projects.save(root,project)
    return result


def test_relocated_package_keeps_complete_geometry_and_relative_links(project,tmp_path):
    output=tmp_path/'review';projects.export_review(project,output)
    project.rename(tmp_path/'project-unavailable')
    moved=tmp_path/'moved';output.rename(moved)
    assert review_package.inspect_review(moved)['pieces']==3
    assert '2760 mm hors tout' in (moved/'overview-dimensioned.svg').read_text()
    assert '<image ' not in (moved/'overview-dimensioned.svg').read_text()
    class Links(HTMLParser):
        def handle_starttag(self,tag,attrs):
            for key,value in attrs:
                if key in ('src','href'):
                    assert '://' not in value and (moved/value).is_file(),value
    for file in ('index.html','geometry-report.html'):Links().feed((moved/file).read_text())
    assert (moved/'panel-01.wkt').is_file()


def test_result_export_copies_only_manifest_files_and_keeps_case_binding(project,tmp_path):
    result=attach_run(project);secret=tmp_path/'private.txt';secret.write_text('not part of the result')
    (result/'untracked.txt').write_text('untracked')
    (result/'untracked-link.txt').symlink_to(secret)
    output=tmp_path/'review';projects.export_review(project,output)
    assert not (output/'calculation-fixture/untracked.txt').exists()
    assert not (output/'calculation-fixture/untracked-link.txt').exists()
    assert review_package.inspect_review(output)['mechanical_runs']==1
    path=output/'calculation-fixture/run.json';run=read_json(path);run['case']['thickness_mm']=8;write_json(path,run)
    manifest(path.parent);manifest(output)
    with pytest.raises(InputError,match='Dimensions du calcul'):review_package.inspect_review(output)


def test_corrupt_geometry_and_inconsistent_piece_are_refused(project,tmp_path):
    output=tmp_path/'review';projects.export_review(project,output)
    payload=read_json(output/'review.json');payload['pieces'][0]['mass_kg']+=1;write_json(output/'review.json',payload);manifest(output)
    with pytest.raises(InputError,match='Pièce incompatible'):review_package.inspect_review(output)
    (output/'panel-01.wkt').unlink()
    with pytest.raises(InputError,match='absent ou modifié'):review_package.inspect_review(output)


def test_interruption_does_not_publish_a_complete_looking_folder(project,tmp_path,monkeypatch):
    def fail(*args):raise OSError('publication interrompue')
    monkeypatch.setattr(review_package,'write_index',fail)
    output=tmp_path/'review'
    with pytest.raises(InputError,match='préparation conservée'):projects.export_review(project,output)
    assert not output.exists()
    assert len(list(tmp_path.glob('.review.preparing-*')))==1


def test_untracked_required_documents_or_path_escape_are_not_verified(project,tmp_path):
    output=tmp_path/'review';projects.export_review(project,output)
    path=output/'manifest.json';index=read_json(path);del index['files']['review.json'];write_json(path,index)
    with pytest.raises(InputError,match='Inventaire de revue incomplet'):review_package.inspect_review(output)
    with pytest.raises(InputError,match='Chemin'):review_package.inside(output,'../project/project.json')


@pytest.mark.parametrize('missing',['workshop-profile.json','geometry-report.html','overview.svg'])
def test_missing_linked_document_cannot_receive_verified_status(project,tmp_path,missing):
    output=tmp_path/'review';projects.export_review(project,output)
    (output/missing).unlink()
    manifest(output)  # A partial package with an internally consistent inventory.
    with pytest.raises(InputError,match='Inventaire de revue incomplet'):
        review_package.inspect_review(output)


def test_geometry_files_must_also_belong_to_root_inventory(project,tmp_path):
    output=tmp_path/'review';projects.export_review(project,output)
    path=output/'manifest.json';inventory=read_json(path)
    del inventory['files']['panel-01.svg'];write_json(path,inventory)
    with pytest.raises(InputError,match='Inventaire de revue incomplet'):
        review_package.inspect_review(output)


def test_calculation_files_must_belong_to_portable_inventory(project,tmp_path):
    attach_run(project);output=tmp_path/'review';projects.export_review(project,output)
    path=output/'manifest.json';inventory=read_json(path)
    del inventory['files']['calculation-fixture/run.json'];write_json(path,inventory)
    with pytest.raises(InputError,match='Inventaire de revue incomplet'):
        review_package.inspect_review(output)


@pytest.mark.parametrize('field,value',[
    ('supplier_profile_confirmed',True),('qualification_status','qualified')])
def test_review_does_not_verify_unsupported_qualification_claims(project,tmp_path,field,value):
    output=tmp_path/'review';projects.export_review(project,output)
    path=output/'review.json';review=read_json(path);review[field]=value;write_json(path,review);manifest(output)
    with pytest.raises(InputError,match='Qualification ou profil atelier'):
        review_package.inspect_review(output)


def test_workshop_profile_is_checked_not_only_hashed(project,tmp_path):
    output=tmp_path/'review';projects.export_review(project,output)
    path=output/'workshop-profile.json';profile=read_json(path);profile['status']='confirmed';write_json(path,profile);manifest(output)
    with pytest.raises(InputError,match='Qualification ou profil atelier'):
        review_package.inspect_review(output)
