from dataclasses import asdict
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from oxypanel import projects
from oxypanel.cli import main
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical import manifest
from oxypanel.mechanical_case import Material, MechanicalCase, file_digest, read_json, write_json, read_geometry
from oxypanel.mechanical_limits import assess_limits
from oxypanel.model import InputError
from oxypanel.variant_study import (
    assert_mass_scales, compare_summary, create_from_project, export_from_project,
    launch_from_project, read_package, resume_from_project, thickness_cases, validate_thicknesses,
)


def plate(path, hole=False):
    body = 'M0 0H100V80H0Z M30 20H50V50H30Z' if hole else 'M0 0H100V80H0Z'
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 80"><path fill-rule="evenodd" d="{body}"/></svg>')
    return path


def prepared(tmp_path, hole=False, gravity=None, yield_range=None, without_yield=False):
    tmp_path.mkdir(parents=True, exist_ok=True)
    root = tmp_path/'project'
    projects.new_project(root, plate(tmp_path/'motif.svg', hole), {'panel_width_mm':100,'panel_height_mm':80,'thickness_mm':3})
    projects.analyze_project(root)
    if gravity is not None or yield_range is not None or without_yield:
        current = projects.snapshot(root)['project']
        mechanical = current['mechanical']
        if gravity is not None:
            mechanical['loads']['pressure_MPa'] = 0.0
            mechanical['loads']['gravity_m_s2'] = list(gravity)
        if yield_range is not None:
            mechanical['material'].update(yield_strength_MPa=250, yield_strength_source='donnée fictive de test, hors certificat',
                                           yield_thickness_min_mm=yield_range[0], yield_thickness_max_mm=yield_range[1])
        if without_yield:
            # Generic material of the projects created before the default grade.
            mechanical['material'] = asdict(Material())
        projects.configure(root, current['settings'], mechanical, current['raster'])
        projects.analyze_project(root)
    return root


def write_result(out, case, geometry, mode):
    stress = 12 / case.thickness_mm
    normal = 0.2 / case.thickness_mm
    results = {
        'mass_kg': geometry.area * case.thickness_mm * case.material.density_kg_m3 * 1e-9,
        'max_displacement_mm': normal, 'min_uz_mm': -normal, 'max_uz_mm': 0.0,
        'max_von_mises_MPa': stress, 'stress_method': 'méthode de test, pas une extraction solveur',
        'applied_force_N': [component * geometry.area for component in case.surface_traction()],
        'balance': {'passed': True, 'relative_force_error': 0.001, 'relative_moment_error': 0.001},
        'model_assessment': assess_limits(case.material, case.loads, case.thickness_mm, stress, normal),
    }
    out.mkdir(parents=True, exist_ok=False)
    record = {'schema_version':1,'execution_status':'completed','numerical_status':'satisfactory',
              'qualification_status':'not_evaluated','solver':'aster','case':case.to_dict(),
              'results':results,'timings':{'solver_seconds':0.25,'total_seconds':0.4}}
    if mode == 'run':
        write_json(out/'run.json', record)
        manifest(out)
        return
    level = out/'level-1'
    level.mkdir()
    write_json(level/'run.json', record)
    manifest(level)
    write_json(out/'study.json', {'schema_version':1,'kind':'MechanicalStudy','execution_status':'completed',
        'numerical_status':'satisfactory','qualification_status':'not_evaluated','solver':'aster','case':case.to_dict(),
        'runs':[{'directory':'level-1','execution_status':'completed','numerical_status':'satisfactory','results':results}],
        'convergence':[{'passed':True,'characteristic_relative_change':0.001}]})
    manifest(out)


def runner(plan):
    seen = []

    def run(case_path, solver, out, mode, emit):
        case, source = MechanicalCase.load(case_path)
        seen.append(case.thickness_mm)
        action = plan(case, seen)
        if action == 'interrupt':
            raise KeyboardInterrupt()
        if action == 'fail':
            raise OSError('panne simulée')
        if action == 'cancel':
            Path(case_path).parents[2].joinpath('cancel.requested').write_text('annulation\n')
        emit({'level': 1})
        write_result(out, case, read_geometry(case, source), mode)
    run.seen = seen
    return run


def study_of(snapshot):
    identifier = snapshot['variant_study_id']
    return next(item for item in snapshot['variant_studies'] if item['id'] == identifier)


def test_thickness_list_is_refused_instead_of_repaired():
    assert validate_thicknesses([3, 1, 2]) == [3, 1, 2]
    for values in ([1], [1, 1], [1, 1.0], [1, 2, 2, 3, 4, 5, 6, 7, 8], [1, float('nan')],
                   [1, float('inf')], [1, -2], [1, True], [1, '2'], None, (1, 2)):
        with pytest.raises(InputError):
            validate_thicknesses(values)


def test_saved_mechanical_changes_mark_the_batch_as_historical(tmp_path):
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])
    assert study_of(created)['configuration_matches_active'] is True
    project = created['project']
    project['mechanical']['loads']['pressure_MPa'] *= 2
    changed = projects.configure(root, project['settings'], project['mechanical'], project['raster'])
    batch = changed['variant_studies'][0]
    assert batch['revision_matches_active'] is True
    assert batch['configuration_matches_active'] is False
    assert batch['context']['loads']['pressure_MPa'] != project['mechanical']['loads']['pressure_MPa']


def test_a_valid_result_cannot_be_swapped_between_variants(tmp_path):
    import shutil
    from oxypanel.variant_study import variant_view
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])
    identifier = created['variant_study_id']
    launch_from_project(root, identifier, runner=runner(lambda case, seen: 'ok'))
    directory = root/'variant-studies'/identifier
    left = directory/'variants/01/attempt-1/result'
    right = directory/'variants/02/attempt-1/result'
    shutil.copytree(right, left, dirs_exist_ok=True)
    reopened = projects.snapshot(root)['variant_studies'][0]
    assert reopened['batch_complete'] is False
    assert reopened['variants'][0]['mass_kg'] is None
    assert 'tentative' in reopened['variants'][0]['missing_reason']
    with pytest.raises(InputError, match='tentative'):
        variant_view(root, identifier, 1)


def test_variants_freeze_everything_except_thickness_and_recompute_weight(tmp_path):
    root = prepared(tmp_path, gravity=(0, -9.81, 0))
    created = create_from_project(root, 1, 'aster', 'study', [1, 2])
    cases = thickness_cases(root, created['variant_study_id'])
    assert [case.thickness_mm for case in cases] == [1, 2]
    assert cases[0].loads == cases[1].loads
    assert cases[0].material == cases[1].material == cases[0].material
    assert cases[0].support == cases[1].support
    assert cases[0].mesh == cases[1].mesh and cases[0].resources == cases[1].resources
    light, heavy = cases[0].surface_traction(), cases[1].surface_traction()
    assert light[2] == heavy[2] == 0
    assert heavy[1] == pytest.approx(2 * light[1])
    assert created['project']['settings']['thickness_mm'] == 3
    assert created['project']['history'] == []
    estimate = study_of(created)['estimate']
    assert estimate['maximum_solver_runs'] == 8
    assert estimate['solver_cpus'] == 2 and estimate['solver_memory_mb'] == 3072
    assert estimate['solver_timeout_seconds'] == 360
    assert estimate['mesh_timeout_seconds'] != estimate['solver_timeout_seconds']


def test_pressure_force_does_not_follow_thickness(tmp_path):
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'calculix', 'run', [1.5, 3])
    thin, thick = thickness_cases(root, created['variant_study_id'])
    assert thin.surface_traction()[2] == pytest.approx(thick.surface_traction()[2])
    assert thin.surface_traction()[2] != 0


def test_queue_keeps_successes_stops_on_cancel_and_resumes_explicitly(tmp_path):
    root = prepared(tmp_path)
    before = read_json(root/'project.json')
    created = create_from_project(root, 1, 'aster', 'run', [1, 2, 3])
    identifier = created['variant_study_id']
    messages = []

    def plan(case, seen):
        if case.thickness_mm == 2:
            return 'fail'
        return 'ok'

    failed = launch_from_project(root, identifier, messages.append, runner(plan))
    rows = {row['thickness_mm']: row for row in study_of(failed)['variants']}
    assert rows[1]['status'] == 'completed' and rows[1]['mass_kg']
    assert rows[2]['status'] == 'failed' and rows[2]['mass_kg'] is None
    assert rows[3]['status'] == 'completed'
    assert study_of(failed)['batch_complete'] is False
    assert study_of(failed)['execution_status'] == 'partial'
    assert any(message['message'] == 'variante 1/3, niveau 1' for message in messages)
    assert_mass_scales(study_of(failed))
    after = read_json(root/'project.json')
    assert after['settings'] == before['settings']
    assert after['mechanical'] == before['mechanical']
    assert after['history'] == []
    geometry = root/'variant-studies'/identifier/'inputs'/'geometry.wkt'
    frozen = geometry.read_bytes()
    resumed = resume_from_project(root, identifier, runner=runner(lambda case, seen: 'ok'))
    resumed_rows = {row['thickness_mm']: row for row in study_of(resumed)['variants']}
    assert resumed_rows[2]['status'] == 'completed' and resumed_rows[2]['attempts'] == 2
    assert resumed_rows[1]['attempts'] == 1
    assert (root/'variant-studies'/identifier/'variants'/'02'/'attempt-1').is_dir()
    assert (root/'variant-studies'/identifier/'variants'/'02'/'attempt-2'/'result'/'run.json').is_file()
    assert geometry.read_bytes() == frozen
    assert study_of(resumed)['batch_complete'] is True
    assert study_of(resumed)['qualification_status'] == 'not_evaluated'


def test_cancellation_does_not_start_the_next_variant(tmp_path):
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])

    def plan(case, seen):
        return 'cancel' if len(seen) == 1 else 'ok'

    done = launch_from_project(root, created['variant_study_id'], runner=runner(plan))
    statuses = [row['status'] for row in study_of(done)['variants']]
    assert statuses == ['completed', 'not_started']
    assert study_of(done)['execution_status'] == 'cancelled'
    assert study_of(done)['batch_complete'] is False


def test_keyboard_interrupt_keeps_only_started_work(tmp_path):
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])
    done = launch_from_project(root, created['variant_study_id'], runner=runner(lambda case, seen: 'interrupt'))
    statuses = [row['status'] for row in study_of(done)['variants']]
    assert statuses == ['cancelled', 'not_started']
    assert study_of(done)['batch_complete'] is False


def test_reopen_marks_a_dead_running_batch_and_does_not_resume_it(tmp_path):
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])
    identifier = created['variant_study_id']
    path = root/'variant-studies'/identifier/'study.json'
    stored = read_json(path)
    stored['execution_status'] = 'running'
    stored['variants'][0]['status'] = 'running'
    stored['variants'][1]['status'] = 'pending'
    from oxypanel.variant_study import _write_stored
    _write_stored(path.parent, stored)
    before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*.json')}
    reopened = projects.snapshot(root)
    study = next(item for item in reopened['variant_studies'] if item['id'] == identifier)
    assert study['execution_status'] == 'interrupted'
    assert [row['status'] for row in study['variants']] == ['interrupted', 'not_started']
    assert study['batch_complete'] is False
    assert {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*.json')} == before
    from oxypanel.variant_study import comparison_from_project
    comparison_from_project(root, identifier, 1, 2, with_views=False)
    assert {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*.json')} == before
    with pytest.raises(InputError, match='reprise'):
        launch_from_project(root, identifier, runner=runner(lambda case, seen: 'ok'))


def test_live_lock_is_not_declared_interrupted(tmp_path):
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])
    identifier = created['variant_study_id']
    path = root/'variant-studies'/identifier/'study.json'
    stored = read_json(path)
    stored['execution_status'] = 'running'
    from oxypanel.variant_study import _write_stored
    _write_stored(path.parent, stored)
    lock = root/'variant-studies'/identifier/'.running.lock'
    code = 'import fcntl,sys,time; f=open(sys.argv[1],"a+"); fcntl.flock(f,fcntl.LOCK_EX); print("held",flush=True); time.sleep(30)'
    process = subprocess.Popen([sys.executable, '-c', code, str(lock)], stdout=subprocess.PIPE, text=True)
    try:
        assert process.stdout.readline().strip() == 'held'
        study = next(item for item in projects.snapshot(root)['variant_studies'] if item['id'] == identifier)
        assert study['execution_status'] == 'running'
    finally:
        process.send_signal(signal.SIGTERM)
        process.wait(timeout=5)


def test_project_writer_refuses_a_second_mutation(tmp_path):
    root = prepared(tmp_path)
    code = 'import fcntl,sys,time; f=open(sys.argv[1],"a+"); fcntl.flock(f,fcntl.LOCK_EX); print("held",flush=True); time.sleep(30)'
    process = subprocess.Popen([sys.executable, '-c', code, str(root/'.writer.lock')], stdout=subprocess.PIPE, text=True)
    try:
        assert process.stdout.readline().strip() == 'held'
        current = projects.snapshot(root)['project']
        with pytest.raises(InputError, match='écriture'):
            projects.configure(root, current['settings'], current['mechanical'], current['raster'])
    finally:
        process.send_signal(signal.SIGTERM)
        process.wait(timeout=5)


def test_yield_outside_range_keeps_stress_and_drops_ratio(tmp_path):
    root = prepared(tmp_path, yield_range=(2, 3))
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])
    done = launch_from_project(root, created['variant_study_id'], runner=runner(lambda case, seen: 'ok'))
    rows = {row['thickness_mm']: row for row in study_of(done)['variants']}
    assert rows[1]['max_von_mises_MPa'] is not None and rows[1]['yield_ratio'] is None
    assert 'hors' in rows[1]['yield_reason']
    assert rows[2]['yield_ratio'] is not None
    compared = compare_summary(study_of(done), 1, 2)
    assert compared['superposition_allowed'] is True
    assert compared['yield_comparison_allowed'] is False
    assert compared['shared_stress_max_MPa'] == max(rows[1]['max_von_mises_MPa'], rows[2]['max_von_mises_MPa'])


def test_changed_evidence_is_not_presented_as_a_result(tmp_path):
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])
    launch_from_project(root, created['variant_study_id'], runner=runner(lambda case, seen: 'ok'))
    proof = next((root/'variant-studies'/created['variant_study_id']).glob('variants/01/attempt-1/result/run.json'))
    proof.write_text(proof.read_text().replace('satisfactory', 'changed'))
    reopened = projects.snapshot(root)
    study = next(item for item in reopened['variant_studies'] if item['id'] == created['variant_study_id'])
    assert study['batch_complete'] is False
    assert study['variants'][0]['mass_kg'] is None
    assert 'Preuve' in study['variants'][0]['missing_reason']
    compared = compare_summary(study, 1, 2)
    assert compared['superposition_allowed'] is False


def test_export_distinguishes_absence_from_zero_and_stays_outside_the_project(tmp_path):
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])
    with pytest.raises(InputError, match='hors'):
        export_from_project(root, created['variant_study_id'], root/'inside')
    destination = tmp_path/'export'
    exported = export_from_project(root, created['variant_study_id'], destination)
    csv = (destination/'variants.csv').read_text()
    assert 'mass_kg' in csv.splitlines()[0]
    assert csv.splitlines()[1].split(',')[5] == ''
    assert 'absent' in (destination/'report.html').read_text()
    assert exported['batch_complete'] is False
    with pytest.raises(InputError):
        create_from_project(root, 1, 'aster', 'run', [1, 1, 2])


def test_package_opens_after_the_project_is_gone_and_refuses_tampering(tmp_path):
    import csv
    import shutil
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])
    identifier = created['variant_study_id']
    stored = read_json(root/'variant-studies'/identifier/'study.json')
    stored['variants'][0]['reason'] = 'texte "a, b" <hors>'
    write_json(root/'variant-studies'/identifier/'study.json', stored)
    destination = tmp_path/'export'
    export_from_project(root, identifier, destination)
    copied = tmp_path/'copie'
    shutil.copytree(destination, copied)
    shutil.rmtree(root)
    opened = read_package(copied)
    assert opened['batch_complete'] is False
    assert opened['qualification_status'] == 'not_evaluated'
    report = (copied/'report.html').read_text(encoding='utf-8')
    assert 'absent' in report and '&lt;hors&gt;' in report and '<hors>' not in report
    assert 'uz min (mm, signé)' in report
    row = next(csv.DictReader((copied/'variants.csv').open(encoding='utf-8')))
    assert row['reason'] == 'texte "a, b" <hors>'
    assert row['mass_kg'] == ''
    tampered = tmp_path/'tronque'
    shutil.copytree(copied, tampered)
    geometry = tampered/'geometry.wkt'
    geometry.write_text(geometry.read_text()[:-1])
    with pytest.raises(InputError, match='Empreinte'):
        read_package(tampered)


def test_complete_package_keeps_signed_uz_and_rejects_a_swapped_thickness(tmp_path):
    import shutil
    root = prepared(tmp_path, without_yield=True)
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])
    done = launch_from_project(root, created['variant_study_id'], runner=runner(lambda case, seen: 'ok'))
    study = study_of(done)
    assert all(row['yield_ratio'] is None for row in study['variants'])
    destination = tmp_path/'complet'
    geometry = file_digest(root/'variant-studies'/created['variant_study_id']/'inputs'/'geometry.wkt')
    exported = export_from_project(root, created['variant_study_id'], destination, 'complete', {
        'field': 'stress', 'amplification': 1, 'local_scale': False, 'range': 'commune',
        'camera': {'position': [0, 0, 10], 'target': [50, 40, 0]},
        'variants': [{'index': 1, 'thickness_mm': 1, 'min_uz_mm': -0.2, 'max_uz_mm': 0, 'max_displacement_mm': 0.2, 'max_von_mises_MPa': 12}],
    })
    assert exported['contents'] == 'complete'
    assert file_digest(destination/'geometry.wkt') == geometry
    report = (destination/'report.html').read_text(encoding='utf-8')
    assert 'Limite élastique absente' in report
    assert '-0.2' in report
    assert 'ne prouve' in report
    moved = tmp_path/'ailleurs'
    shutil.copytree(destination, moved)
    assert read_package(moved)['batch_complete'] is True
    first = moved/'results'/'01'/'attempt'/'1'/'run.json'
    second = moved/'results'/'02'/'attempt'/'1'/'run.json'
    first_bytes, second_bytes = first.read_bytes(), second.read_bytes()
    first.write_bytes(second_bytes)
    second.write_bytes(first_bytes)
    study_path = moved/'study.json'
    stored = read_json(study_path)
    stored['variants'][0]['attempts'][-1]['result_sha256'] = file_digest(first)
    stored['variants'][1]['attempts'][-1]['result_sha256'] = file_digest(second)
    write_json(study_path, stored)
    manifest(moved)
    with pytest.raises(InputError, match='autre épaisseur'):
        read_package(moved)
    outside = tmp_path/'dehors.wkt'
    outside.write_text('POLYGON EMPTY\n')
    fresh = tmp_path/'chemin'
    shutil.copytree(destination, fresh)
    case_path = fresh/'cases'/'01.json'
    case = read_json(case_path)
    case['source'] = str(outside)
    case['source_sha256'] = file_digest(outside)
    write_json(case_path, case)
    stored = read_json(fresh/'study.json')
    stored['variants'][0]['case_sha256'] = file_digest(case_path)
    write_json(fresh/'study.json', stored)
    manifest(fresh)
    with pytest.raises(InputError, match='hors'):
        read_package(fresh)


def test_old_revision_remains_frozen_when_the_drawing_changes(tmp_path):
    root = prepared(tmp_path, hole=True)
    created = create_from_project(root, 1, 'calculix', 'study', [2, 3])
    identifier = created['variant_study_id']
    digest = file_digest(root/'variant-studies'/identifier/'inputs'/'geometry.wkt')
    current = projects.snapshot(root)['project']
    current['settings']['thickness_mm'] = 4
    projects.configure(root, current['settings'], current['mechanical'], current['raster'])
    projects.analyze_project(root)
    study = next(item for item in projects.snapshot(root)['variant_studies'] if item['id'] == identifier)
    assert study['revision_matches_active'] is False
    assert file_digest(root/'variant-studies'/identifier/'inputs'/'geometry.wkt') == digest
    assert study['active_thickness_mm'] == 4


def test_worker_and_cli_expose_versioned_commands_without_launching(tmp_path, capsys):
    root = prepared(tmp_path)
    response = dispatch({'operation':'create_variant_study','path':str(root),'panel':1,'solver':'aster','mode':'run','thicknesses':[1, 3]})
    assert response['variant_study_id'].startswith('variant-study-')
    assert study_of(response)['execution_status'] == 'created'
    with pytest.raises(ValueError):
        dispatch({'operation':'unknown'})
    code = main(['variant-study-create','--project',str(root),'--panel','1','--solver','aster','--mode','run','--thicknesses','1,1'])
    assert code == 2
    captured = capsys.readouterr()
    assert 'refus' in captured.err


def test_study_mode_keeps_convergence_separate_from_execution(tmp_path):
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'aster', 'study', [1, 2])
    done = launch_from_project(root, created['variant_study_id'], runner=runner(lambda case, seen: 'ok'))
    study = study_of(done)
    assert study['mode'] == 'study' and study['batch_complete'] is True
    assert study['numerical_status'] == 'per_variant'
    assert all(row['convergence']['passed'] is True for row in study['variants'])
    assert study['qualification_status'] == 'not_evaluated'


def test_incompatible_methods_are_explained_before_superposition():
    summary = {'id':'variant-study-0123456789ab','execution_status':'completed','mode':'run','variants':[
        {'index':1,'thickness_mm':1,'status':'completed','missing_reason':None,'stress_method':'faces','max_von_mises_MPa':10,'yield_ratio':0.1},
        {'index':2,'thickness_mm':2,'status':'completed','missing_reason':None,'stress_method':'gauss','max_von_mises_MPa':4,'yield_ratio':0.2},
    ]}
    compared = compare_summary(summary, 1, 2)
    assert compared['superposition_allowed'] is False
    assert compared['shared_stress_max_MPa'] is None
    assert any('extraction' in item for item in compared['differences'])


def test_zero_stress_keeps_a_finite_shared_scale():
    summary = {'id':'variant-study-0123456789ab','execution_status':'completed','mode':'study','variants':[
        {'index':1,'thickness_mm':1,'status':'completed','missing_reason':None,'stress_method':'faces','max_von_mises_MPa':0,'yield_ratio':None,'yield_reason':'absente'},
        {'index':2,'thickness_mm':2,'status':'completed','missing_reason':None,'stress_method':'faces','max_von_mises_MPa':0,'yield_ratio':None,'yield_reason':'absente'},
    ]}
    compared = compare_summary(summary, 1, 2)
    assert compared['superposition_allowed'] is True
    assert compared['shared_stress_max_MPa'] == 0
    assert compared['yield_comparison_allowed'] is False


@pytest.mark.docker
def test_real_solvers_scale_mass_and_separate_gravity_from_pressure(tmp_path):
    solid = prepared(tmp_path/'solid')
    created = create_from_project(solid, 1, 'aster', 'run', [2, 3])
    done = launch_from_project(solid, created['variant_study_id'])
    study = study_of(done)
    assert study['batch_complete'] is True
    assert_mass_scales(study)
    assert study['qualification_status'] == 'not_evaluated'
    for row in study['variants']:
        assert row['balance_passed'] is True
        assert row['applied_force_N'][2] != 0 and abs(row['applied_force_N'][1]) < 1e-8
    holed = prepared(tmp_path/'holed', hole=True)
    holed_run = launch_from_project(holed, create_from_project(holed, 1, 'aster', 'run', [2, 3])['variant_study_id'])
    assert_mass_scales(study_of(holed_run))
    assert study_of(holed_run)['batch_complete'] is True
    heavy = prepared(tmp_path/'gravity', gravity=(0, -9.81, 0))
    gravity = launch_from_project(heavy, create_from_project(heavy, 1, 'aster', 'run', [2, 3])['variant_study_id'])
    grows = {row['thickness_mm']: row for row in study_of(gravity)['variants']}
    assert abs(grows[2]['applied_force_N'][2]) < 1e-8
    assert grows[3]['applied_force_N'][1] == pytest.approx(1.5 * grows[2]['applied_force_N'][1], rel=1e-6)
    check = prepared(tmp_path/'calculix')
    other = launch_from_project(check, create_from_project(check, 1, 'calculix', 'run', [2, 3])['variant_study_id'])
    assert study_of(other)['batch_complete'] is True
    assert_mass_scales(study_of(other))
    assert study['variants'][0]['stress_method'] != study_of(other)['variants'][0]['stress_method']


def test_comparison_signature_changes_when_same_attempt_evidence_is_refused(tmp_path):
    root = prepared(tmp_path)
    created = create_from_project(root, 1, 'aster', 'run', [1, 2])
    done = launch_from_project(root, created['variant_study_id'], runner=runner(lambda case, seen: 'ok'))
    first = study_of(done)
    signature = first['result_signature_sha256']
    assert len(signature) == 64
    assert compare_summary(first, 1, 2)['result_signature_sha256'] == signature
    assert all(row['solver_seconds'] == .25 for row in first['variants'])
    directory = root/'variant-studies'/created['variant_study_id']
    stored = read_json(directory/'study.json')
    path = directory/stored['variants'][0]['attempts'][-1]['directory']/'result'/'run.json'
    path.write_text('{}')
    second = next(item for item in projects.snapshot(root)['variant_studies'] if item['id']==first['id'])
    assert second['id'] == first['id']
    assert second['result_signature_sha256'] != signature
    assert second['variants'][0]['mass_kg'] is None
    assert not compare_summary(second, 1, 2)['superposition_allowed']
