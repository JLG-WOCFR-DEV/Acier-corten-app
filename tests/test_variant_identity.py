import json

import pytest

from oxypanel import projects, variant_identity as identity, variant_study as batches
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import file_digest
from oxypanel.model import InputError
from test_variant_study import prepared, runner


def setup(tmp_path):
    root = prepared(tmp_path)
    result = batches.create_from_project(root, 1, 'aster', 'run', [1, 3])
    key = result['variant_study_id']
    return root, key, root/'variant-studies'/key


def row(result, key):
    return next(v for v in result['variant_studies'] if v['id'] == key)


def test_names_reopen_undo_redo_conflict_without_changing_calculations(tmp_path):
    root, key, folder = setup(tmp_path)
    from oxypanel import review_journal
    saved_project = (root/'project.json').read_bytes()
    context = review_journal.inspect(root)
    before = file_digest(folder/'study.json')
    original = row(projects.snapshot(root), key)
    names = {'name': 'Essai feuillage', 'variants': {'1':'Fine', '2':'Rigide'}}
    response = dispatch({'operation':'rename_variant_study','path':str(root),'study':key,'expected_version':0,'names':names})
    shown = row(response, key)
    assert shown['name'] == 'Essai feuillage'
    assert shown['variants'][1]['name'] == 'Rigide'
    assert file_digest(folder/'study.json') == before
    assert shown['result_signature_sha256'] == original['result_signature_sha256']
    assert row(projects.snapshot(root), key)['name'] == names['name']
    with pytest.raises(InputError, match='changé'):
        identity.edit(root, key, 0, names)
    undone = row(identity.edit(root, key, 1, direction=-1), key)
    assert undone['name'] == original['name'] and undone['identity']['can_redo']
    assert row(identity.edit(root, key, 2, direction=1), key)['name'] == names['name']
    identity.edit(root, key, 3, direction=-1)
    new = row(identity.edit(root, key, 4, {**names,'name':'Autre choix'}), key)
    assert not new['identity']['can_redo']
    assert (root/'project.json').read_bytes() == saved_project
    assert review_journal.inspect(root)['epochs'] == context['epochs']
    assert review_journal.inspect(root)['state_sha256'] == context['state_sha256']


def test_duplicate_frozen_inputs_without_results_after_project_changes(tmp_path):
    root, key, folder = setup(tmp_path)
    fake = runner(lambda case, seen: None)
    batches.launch_from_project(root, key, runner=fake)
    original = (folder/'study.json').read_bytes()
    current = projects.snapshot(root)['project']
    current['mechanical']['loads']['pressure_MPa'] = 0.2
    projects.configure(root,current['settings'],current['mechanical'],current['raster'])
    (folder/'inputs'/'extra.txt').write_text('not in manifest')
    response = dispatch({'operation':'duplicate_variant_study','path':str(root),'study':key})
    copy_id = response['variant_study_id']
    shown = row(response, copy_id)
    copy = root/'variant-studies'/copy_id
    assert copy_id != key and shown['execution_status'] == 'created'
    assert shown['identity']['origin']['parent_study_id'] == key
    assert shown['identity']['origin']['source']['source']['original_name'] == 'motif.svg'
    assert shown['configuration_matches_active'] is False
    assert all(v['attempts'] == 0 and v['mass_kg'] is None for v in shown['variants'])
    assert not (copy/'inputs'/'extra.txt').exists()
    assert (folder/'study.json').read_bytes() == original
    for name in ('geometry.wkt','base-case.json','cases/01.json','cases/02.json'):
        assert file_digest(copy/'inputs'/name) == file_digest(folder/'inputs'/name)
    # Running the independent copy consumes its own frozen cases, not the modified project.
    copied_runner = runner(lambda case, seen: None)
    batches.launch_from_project(root, copy_id, runner=copied_runner)
    assert copied_runner.seen == [1, 3]
    assert (folder/'study.json').read_bytes() == original


def test_duplicate_rejects_tampering_before_publication_and_running_lot(tmp_path):
    root, key, folder = setup(tmp_path)
    with batches._running(folder):
        with pytest.raises(InputError,match='fin du calcul'):
            identity.duplicate(root,key)
    (folder/'inputs'/'geometry.wkt').write_text('tampered')
    with pytest.raises(InputError,match='modifié'):
        identity.duplicate(root,key)
    assert len(list((root/'variant-studies').glob('variant-study-*'))) == 1


def test_legacy_names_and_corrupt_metadata_do_not_rewrite_inputs(tmp_path):
    root, key, folder = setup(tmp_path)
    (folder/'identity.json').unlink()
    assert row(projects.snapshot(root),key)['identity']['version'] == 0
    (folder/'identity.json').write_text(json.dumps({'schema_version':99}))
    displayed = row(projects.snapshot(root),key)
    assert displayed['execution_status'] == 'created'
    assert displayed['identity']['read_error']
    with pytest.raises(InputError,match='incompatible'):
        identity.edit(root,key,0,{'name':'x','variants':{'1':'a','2':'b'}})
    assert json.loads((folder/'identity.json').read_text())['schema_version'] == 99


def test_invalid_names_and_failed_write_preserve_previous_identity(tmp_path,monkeypatch):
    root, key, folder = setup(tmp_path)
    before = (folder/'identity.json').read_bytes()
    for names in ({'name':'','variants':{'1':'a','2':'b'}}, {'name':'x','variants':{'1':'a'}},
                  {'name':'x\ny','variants':{'1':'a','2':'b'}}):
        with pytest.raises(InputError):
            identity.edit(root, key, 0, names)

    def fail(*args, **kwargs):
        raise OSError('disk full')

    from oxypanel import review_journal
    monkeypatch.setattr(review_journal,'_exclusive',fail)
    with pytest.raises(OSError):
        identity.edit(root, key, 0, {'name': 'x', 'variants': {'1': 'a', '2': 'b'}})
    assert (folder/'identity.json').read_bytes() == before


def test_export_keeps_names_and_escapes_html(tmp_path):
    root,key,folder = setup(tmp_path)
    identity.edit(root,key,0,{'name':'<script>lot</script>','variants':{'1':'Fine','2':'Rigide'}})
    destination=tmp_path/'export'
    batches.export_from_project(root,key,destination)
    summary=batches.read_package(destination)
    assert summary['name']=='<script>lot</script>'
    assert 'Fine' in (destination/'variants.csv').read_text()
    assert '<script>lot</script>' not in (destination/'report.html').read_text()
    assert '&lt;script&gt;' in (destination/'report.html').read_text()


def test_a_sheet_is_named_with_a_decimal_comma():
    study = {'panel': 1, 'variants': [{'index': 1, 'thickness_mm': 1.5}, {'index': 2, 'thickness_mm': 3.0}]}
    assert identity.defaults(study)['variants'] == {'1': 'Tôle 1,5 mm', '2': 'Tôle 3 mm'}
