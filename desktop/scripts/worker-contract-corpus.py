"""Capture real dispatcher responses in isolated projects, without starting solvers."""
from contextlib import redirect_stdout
from datetime import date
from copy import deepcopy
import io
import json
import os
import sys
from pathlib import Path
import tempfile
from unittest import mock
import uuid

from oxypanel.desktop_worker import dispatch


def _fake_reinforcement_solver(case, work, solver, store=None):
    """Deterministic field peaking at the free end of the island; added metal there lowers it."""
    import numpy as np
    import shapely
    from shapely.geometry import Point

    tip = (125.0, 150.0)
    reference = {}

    def solve(geometry, mesh_mm, label):
        reference.setdefault('area', geometry.area)
        grid = np.array(np.meshgrid(np.arange(1.0, 200.0, mesh_mm), np.arange(1.0, 300.0, mesh_mm))).reshape(2, -1).T
        nodes = grid[shapely.contains_xy(geometry, grid[:, 0], grid[:, 1])]
        near = geometry.intersection(Point(tip).buffer(60)).area
        scale = 0.3 * (1 + max(geometry.area - reference['area'], 0) / 400.0) ** -1 if near else 0.3
        uz = -scale * np.exp(-((np.hypot(nodes[:, 0] - tip[0], nodes[:, 1] - tip[1]) / 70.0) ** 2))
        return {'max_displacement_mm': float(np.abs(uz).max()), 'nodes': nodes, 'uz': uz,
                'summary': {'label': label, 'mesh_mm': float(mesh_mm), 'max_displacement_mm': float(np.abs(uz).max()),
                            'mass_kg': None, 'run_sha256': '0' * 64, 'directory': None}}

    return solve


def _fake_calculation(case_path, solver, out):
    """A finished run written without any solver: its figures follow the thickness and mean nothing."""
    from oxypanel.mechanical import manifest, physical_digest
    from oxypanel.mechanical_case import MechanicalCase, read_geometry, write_json
    from oxypanel.mechanical_limits import assess_limits

    case, source = MechanicalCase.load(case_path)
    geometry = read_geometry(case, source)
    area, stress, deflection = geometry.area, 12 / case.thickness_mm, 0.2 / case.thickness_mm
    force = [part * area for part in case.surface_traction()]
    out.mkdir(parents=True)
    corners = [(0, 0), (case.width_mm, 0), (case.width_mm, case.height_mm), (0, case.height_mm)]
    nodes = {str(tag): [float(x), float(y), 0.0] for tag, (x, y) in enumerate(corners, 1)}
    write_json(out / 'mesh.json', {'nodes': nodes, 'triangles': [[1, 2, 3], [1, 3, 4]]})
    write_json(out / 'fields.json', {
        'nodes_mm': nodes, 'displacements_mm': {tag: [0.0, 0.0, -deflection if tag == '3' else 0.0] for tag in nodes},
        'stresses': {'components': ['NXX', 'NYY', 'NXY', 'MXX', 'MYY', 'MXY', 'QX', 'QY'], 'method': 'valeur fictive du corpus',
                     'values': {tag: [stress * case.thickness_mm, 0, 0, 0, 0, 0, 0, 0] for tag in nodes}}})
    record = {'schema_version': 1, 'execution_status': 'completed', 'numerical_status': 'satisfactory',
              'qualification_status': 'not_evaluated', 'solver': solver, 'case': case.to_dict(),
              'physical_sha256': physical_digest(case, geometry), 'artifacts': {'mesh': 'mesh.json', 'fields': 'fields.json'},
              'results': {'units': case.units, 'coordinates': 'X right, Y up, Z normal', 'numerical_status': 'satisfactory',
                          'warnings': [], 'mass_kg': area * case.thickness_mm * case.material.density_kg_m3 * 1e-9,
                          'max_displacement_mm': deflection, 'min_uz_mm': -deflection, 'max_uz_mm': 0.0,
                          'max_von_mises_MPa': stress, 'stress_method': 'valeur fictive du corpus, sans solveur',
                          'applied_force_N': force,
                          'reaction_force_N': [-part for part in force],
                          'applied_moment_Nmm': [0.0, 0.0, 0.0], 'reaction_moment_Nmm': [0.0, 0.0, 0.0],
                          'balance': {'passed': True, 'relative_force_error': 0.001, 'relative_moment_error': 0.001},
                          'model_assessment': assess_limits(case.material, case.loads, case.thickness_mm, stress, deflection)},
              'timings': {'solver_seconds': 0.25, 'total_seconds': 0.4}}
    write_json(out / 'run.json', record)
    manifest(out)
    return record


def capture_corpus(base):
    os.environ['XDG_DATA_HOME'] = str(base / 'data')
    # drafts.library_root() reads XDG_DATA_HOME only on Linux: macOS derives it from HOME.
    if sys.platform == 'darwin':
        os.environ['HOME'] = str(base / 'data')
    records = []

    def call(operation, **fields):
        request = {'operation': operation, **fields}
        stream = io.StringIO()
        with redirect_stdout(stream):
            response = dispatch(request)
        events = [json.loads(line)['data'] for line in stream.getvalue().splitlines() if line]
        records.append({'request': request, 'response': response, 'progress': events})
        return response

    def native_call(operation, identifier, expected=None, **fields):
        from oxypanel.worker_commands import run
        request = {'operation':operation, **fields}
        stream = io.StringIO()
        with redirect_stdout(stream):
            response = run(request, identifier, expected, dispatch)
        events = [json.loads(line)['data'] for line in stream.getvalue().splitlines() if line]
        records.append({'request':{**request, **({'expected_context':expected} if expected else {})}, 'response':response, 'progress':events})
        return response

    source = base / 'motif.svg'
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300"><path fill-rule="evenodd" d="M0 0H200V300H0Z M20 20H180V280H20Z M70 100H130V200H70Z"/></svg>'
    source.write_text(svg)
    root = str(base / 'project')
    current = call('new_project', path=root, source=str(source), settings={'panel_width_mm': 200, 'panel_height_mm': 300})
    current = call('configure', path=root, **{key: current['project'][key] for key in ('settings', 'mechanical', 'raster')})
    # A site block with horizontal stiffeners: configure, analyze and the views carry it through their contracts.
    from oxypanel.site_conditions import default_site
    site = {**default_site(), 'horizontal_stiffeners': {'count': 1, 'profile': 'Tube carré 40 × 40 × 3 mm'}}
    current = call('configure', path=root, site=site,
                   **{key: current['project'][key] for key in ('settings', 'mechanical', 'raster')})
    current = call('analyze', path=root)
    call('open_project', path=root)
    call('preview_import', path=root, expected_updated_utc=current['project']['updated_utc'],
         expected_source_sha256=current['project']['source']['sha256'],
         expected_revision=current['project']['active_revision'], panel=1,
         settings=current['project']['settings'], raster=current['project']['raster'])
    p = current['project']
    prepared = call('prepare_import_candidate', path=root, expected_updated_utc=p['updated_utc'],
                    expected_source_sha256=p['source']['sha256'], expected_revision=p['active_revision'],
                    settings=p['settings'], mechanical=p['mechanical'], raster=p['raster'], normalize_svg=False)
    current = call('apply_import_candidate', path=root, candidate=prepared['id'], candidate_sha256=prepared['sha256'],
                   expected_updated_utc=p['updated_utc'], expected_source_sha256=p['source']['sha256'],
                   expected_revision=p['active_revision'])
    call('view_3d', path=root, panel=1)
    call('stability_cycle', path=root, panel=1, run_id='absent', imperfection_mm=0.4, shape='global_quadratic_bow')
    call('stability_modes', path=root, panel=1, run_id='absent')
    parameters = {'start': [10, 150], 'end': [80, 150], 'width_mm': 10}
    call('preview_correction', path=root, panel=1, correction='bridge', parameters=parameters)
    proposal = call('propose_correction', path=root, panel=1, correction='bridge', parameters=parameters)
    call('propose_junction_variants', path=root, panel=1, zone_mm=[18, 18, 15, 15], radii_mm=[2.5, 4.5],
         preserved_zones=[[140, 220, 30, 40]])
    comp = call('propose_composition_variants', path=root, panel=1, family='bamboo', base_seed=1, dense_zones='bottom',
                cane_count=3)
    if len(comp['variants']) >= 2:
        call('derive_composition_variant', path=root, panel=1, action='vary_rhythm',
             source_parameters=comp['variants'][0]['parameters'], rhythm_step=1)
        call('derive_composition_variant', path=root, panel=1, action='combine_band',
             source_parameters=comp['variants'][0]['parameters'],
             partner_parameters=comp['variants'][1]['parameters'],
             keep_band='bottom', split_y_ratio=0.5)
        lib_dir = str(base / 'comp-lib')
        saved_entry = call('save_composition_library_entry', path=root, panel=1, title='Bambou corpus',
                           parameters=comp['variants'][0]['parameters'],
                           provenance={'source': 'corpus-test', 'rights': 'reusable_library',
                                       'provider': 'oxypanel.composition', 'duration_ms': 12.5,
                                       'known_cost_eur': None, 'attempts': 9},
                           library_dir=lib_dir)
        call('list_composition_library', library_dir=lib_dir)
        call('create_project_from_composition', entry_id=saved_entry['id'],
             destination=str(base / 'copied-from-library'), library_dir=lib_dir)
    from PIL import Image, ImageDraw
    retouch_png = base / 'ai-retouch.png'
    canvas = Image.new('RGB', (400, 600), 'black')
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([40, 40, 360, 560], fill='white')
    draw.rectangle([140, 200, 260, 400], fill='white')
    # Widen left bridge in zone [15, 130, 80, 40] -> X=[30..190], Y=[260..340] px at 2 px/mm
    draw.rectangle([30, 280, 150, 320], fill='black')
    # Deliberate outside-zone drift that reinsert_ai_retouch must discard
    draw.rectangle([200, 60, 320, 120], fill='black')
    canvas.save(retouch_png)
    call('prepare_ai_retouch_handoff', path=root, panel=1, zone_mm=[15, 130, 80, 40],
         provider='chatgpt_image', prompt='Élargir la liaison à gauche', preserved_zones=[[140, 220, 30, 40]])
    call('reinsert_ai_retouch', path=root, panel=1, image_path=str(retouch_png), zone_mm=[15, 130, 80, 40],
         provider='chatgpt_image', prompt='Élargir la liaison à gauche', preserved_zones=[[140, 220, 30, 40]])
    situation = dict(observer_distance_mm=2000, observer_eye_mm=250, observer_offset_mm=0, walk_mm=0,
                     target_distance_mm=2000, target_width_mm=None, target_bottom_mm=50, target_top_mm=250,
                     target_offset_mm=0)
    call('measure_privacy', path=root, need=dict(post_width_mm=0, ground_clearance_mm=0, situations=[
        dict(situation, name='Rue', limit=dict(sense='at_most', visible_percent=15, tolerance_points=1)),
        dict(situation, name='Passage', walk_mm=500, limit=None),
    ]))
    call('compare_mechanical_solutions', path=root, panel=1, thicknesses_mm=[4, 5], benchmark_pressure_Pa=600)
    call('suggest_bridge', path=root, panel=1, expected_revision=current['project']['active_revision'])
    call('suggest_bridges', path=root, panel=1, expected_revision=current['project']['active_revision'])
    current = call('apply_correction', path=root, proposal=proposal['id'])
    call('undo', path=root)
    current = call('redo', path=root)
    # The bridged island hangs from the left rail; a fake solver stands in for CalculiX.
    from unittest.mock import patch
    with patch('oxypanel.reinforcement_search.mechanical_solver', _fake_reinforcement_solver):
        call('search_reinforcements', path=root, panel=1, target_mm=0.15, max_rounds=2, candidates_per_round=3,
             verify_mesh_mm=4)
    # Two openings joined by a 2 mm neck: the one-click repair bridges it without any calculation.
    neck_source = base / 'col.svg'
    neck_source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
                           '<path fill-rule="evenodd" d="M0 0H200V300H0Z M37 100H87V124H99V100H149V150H99V126H87V150H37Z"/></svg>')
    neck_root = str(base / 'col')
    call('new_project', path=neck_root, source=str(neck_source),
         settings={'panel_width_mm': 200, 'panel_height_mm': 300, 'ligament_alert_mm': 10, 'hole_alert_mm': 3})
    call('analyze', path=neck_root)
    call('repair_finding', path=neck_root, panel=1, code='CUTOUT_NECK', position_mm=[93, 125])
    # A project made from a mask keeps its image: traced again, the drawing loses the correction made since.
    from PIL import Image, ImageDraw
    mask_source, mask_root = base / 'masque.png', str(base / 'masque')
    picture = Image.new('L', (400, 600), 0)
    ImageDraw.Draw(picture).ellipse((100, 150, 300, 450), fill=255)
    picture.save(mask_source)
    call('new_project', path=mask_root, source=str(mask_source), image_brief=dict(
        spec=dict(width_mm=200, height_mm=300, thickness_mm=3, border_mm=20, bridge_mm=8, hole_mm=8, tolerance_mm=0.15,
                  process='laser', material='S355J2W', supplier='Oxymax'),
        prompt='Ovale', description='Ovale', target=80, tolerance=10))
    call('analyze', path=mask_root)
    thicker = call('propose_correction', path=mask_root, panel=1, correction='thicken',
                   parameters={'center': [100, 75], 'radius_mm': 15, 'amount_mm': 1})
    call('apply_correction', path=mask_root, proposal=thicker['id'])
    call('propose_correction', path=mask_root, panel=1, correction='retrace', parameters={})
    revision = current['project']['active_revision']
    for format in ('svg', 'dxf', 'step'):
        call('export_panel_' + format, path=root, panel=1, expected_revision=revision, destination=str(base / ('panel.' + format)))
    call('export_cutting_package', path=root, expected_revision=revision, quantity=2, destination=str(base / 'cutting.zip'))
    profile = call('load_workshop_profile', path=root)
    profile['profile']['name'] = 'Atelier de test'
    call('save_workshop_profile', path=root, expected=profile['etag'], profile=profile['profile'])
    values = deepcopy({key: current['project'][key] for key in ('settings', 'mechanical', 'raster')})
    values['settings']['thickness_mm'] = None
    identifier = str(uuid.uuid4())
    draft = dict(path=root, id=identifier, base_sha256=current['settings_base_sha256'], values=values)
    call('save_settings_draft', sequence=1, **draft)
    call('save_settings_draft', sequence=1, **draft)
    call('open_project', path=root)
    call('dismiss_settings_draft', path=root, id=identifier)
    current = call('adopt_recipe', path=root)
    call('evaluate_recipe', path=root)
    parameters = {'start': [10, 180], 'end': [80, 180], 'width_mm': 10}
    current = call('add_recipe_step', path=root, panel=1, correction='bridge', parameters=parameters)
    step = current['recipe']['steps'][-1]['id']
    call('update_recipe_step', path=root, step=step, enabled=False)
    call('update_recipe_step', path=root, step=step, enabled=True, parameters=parameters)
    call('preview_recipe_step', path=root, step=step)
    call('duplicate_recipe_step', path=root, step=step)
    call('designate_output', path=root, step=step)
    call('undo_recipe', path=root, direction=-1)
    call('undo_recipe', path=root, direction=1)
    current = call('apply_recipe', path=root)
    recipe_file = Path(root)/'recipes'/current['recipe']['id']/'recipe.json'
    recipe_file.write_text('{')
    current = call('recover_recipe', path=root)
    from oxypanel import worker_commands, review_journal, projects
    expected = review_journal.inspect(root)['state_sha256']
    def interrupted(request):
        project = projects.load(root)[1]
        project['name'] = 'Owned partial command'
        projects.save(root, project)
        raise RuntimeError('Owned corpus interruption')
    try:
        worker_commands.run({'operation':'configure','path':root}, 'corpus-interrupted', expected, interrupted)
    except RuntimeError:
        pass
    call('open_project', path=root)
    call('resolve_command', path=root, command_id='corpus-interrupted', mode='abandon')
    events = sorted((Path(root)/'review-journal'/'events').glob('*.json'))
    events[0].write_text('{')
    damaged = call('inspect_journal_recovery', path=root)
    call('repair_journal', path=root, expected_repair_context=damaged['recovery']['context_sha256'], project_copy='current')
    creation_path = str(base/'native-creation')
    checkpoint = review_journal._checkpoint
    def interrupt_creation(phase):
        if phase == 'creation_prepared':
            raise RuntimeError('Owned prepared creation')
    try:
        review_journal._checkpoint = interrupt_creation
        with redirect_stdout(io.StringIO()):
            worker_commands.run({'operation':'new_project','path':creation_path,'source':str(source)}, 'corpus-creation', None, dispatch)
    except RuntimeError:
        pass
    finally:
        review_journal._checkpoint = checkpoint
    created = call('inspect_project_creation', path=creation_path)
    call('resolve_project_creation', path=creation_path, expected_creation_context=created['creation']['context_sha256'], mode='finish')
    from oxypanel.project_creation import _folder as creation_folder
    receipt = creation_folder(Path(creation_path))
    (receipt/'intent.json').unlink()
    damaged_creation = call('inspect_project_creation_repair',path=str(receipt))
    call('resolve_project_creation_repair',path=str(receipt),expected_repair_context=damaged_creation['repair']['context_sha256'],mode='recover',project_copy='published')
    call('export_review', path=root, destination=str(base / 'review'))
    batch = call('create_variant_study', path=root, panel=1, solver='aster', mode='run', thicknesses=[1, 3])
    study = batch['variant_study_id']
    summary = next(row for row in batch['variant_studies'] if row['id'] == study)
    names = {'name': 'Essai', 'variants': summary['identity']['variants']}
    call('rename_variant_study', path=root, study=study, expected_version=summary['identity']['version'], names=names)
    call('variant_names_history', path=root, study=study, expected_version=1, direction=-1)
    call('variant_names_history', path=root, study=study, expected_version=2, direction=1)
    call('duplicate_variant_study', path=root, study=study)
    call('variant_comparison', path=root, study=study, index_a=1, index_b=2, with_views=False)
    call('export_variant_study', path=root, study=study, destination=str(base / 'variants'))
    backup = call('backup_project', path=root, destination=str(base / 'backup.zip'))
    restored = call('restore_project', archive=backup['archive'], destination=str(base / 'restored'))
    pair = call('project_result_choices', paths=[root, restored['directory']])['projects']
    call('compare_cuttings', **{side: {'path': row['path'], 'panel': 1, 'revision': row['geometry']['revision']}
                                for side, row in zip(('left', 'right'), pair)})
    # A target hidden by no more than the drawing: densified on the restored copy, the main project keeps its history.
    copy = restored['directory']
    call('measure_privacy', path=copy, need=dict(post_width_mm=0, ground_clearance_mm=0, situations=[
        dict(situation, name='Rue', target_width_mm=100, target_bottom_mm=100, target_top_mm=200,
             limit=dict(sense='at_most', visible_percent=5, tolerance_points=0))]))
    densified = call('propose_privacy_variants', path=copy, panel=1, preserved_zones=[[10, 10, 5, 5]])
    call('apply_privacy_variant', path=copy, kind=densified['variants'][0]['kind'],
         expected_revision=densified['base_revision'], panel=1, preserved_zones=[[10, 10, 5, 5]])
    current = call('open_project', path=root)
    call('duplicate_project', path=root, expected_updated_utc=current['project']['updated_utc'], name='Copie de test')
    adapted = dict(width_mm=current['project']['settings']['panel_width_mm']*1.016,
                   height_mm=current['project']['settings']['panel_height_mm']*1.016, mode='redistribute')
    call('preview_format', path=root, adaptation=adapted)
    call('preview_format', path=root, adaptation=dict(series=dict(layout='mirror', panels=2, source_panel=1,
         post_width_mm=60, play_mm=5, reading='left_to_right', anchor='center')))
    call('duplicate_project', path=root, expected_updated_utc=current['project']['updated_utc'], name='Copie adaptée',
         adaptation=adapted)
    catalog = call('motif_catalog')
    motif = next(row for row in catalog['entries'] if row.get('legacy', {}).get('kind') == 'trial')
    preset = next(row for row in catalog['entries'] if row.get('legacy', {}).get('kind') == 'preset')
    call('new_project_from_motif', path=str(base / 'catalog'), motif=motif['id'])
    call('new_project_from_trial', path=str(base / 'trial'), trial=motif['legacy']['id'])
    call('new_project_from_preset', path=str(base / 'preset'), preset=preset['legacy']['id'])
    call('create_motif_draft', motif=motif['id'], options={'thickness_mm': 3, 'density_kg_m3': 7850})
    native_call('create_motif_draft', 'corpus-managed-motif', motif=motif['id'])
    current = call('open_project', path=root)
    native_call('duplicate_project', 'corpus-managed-variant', current['journal_context_sha256'], path=root, expected_updated_utc=current['project']['updated_utc'], name='Variante native')
    call('list_drafts')
    spec = {'width_mm': 200, 'height_mm': 300, 'thickness_mm': 3, 'bridge_mm': 8, 'hole_mm': 3,
            'border_mm': 10, 'tolerance_mm': 0.15, 'material': 'acier', 'process': 'laser', 'supplier': 'à confirmer'}
    from unittest.mock import patch
    with patch("oxypanel.local_generation._complete", return_value=("fixture",svg)):
        call("generate_local_svg",prompt="Motif",spec=spec,target=30,tolerance=5)
    call('check_generated_svg', svg=svg, spec=spec)
    generated = call('create_generated_svg_draft', svg=svg, spec=spec, prompt='Créer ce motif', repair_disconnected=True)
    native_call('create_generated_svg_draft', 'corpus-managed-svg', svg=svg, spec=spec, prompt='Créer ce motif', repair_disconnected=True)
    previous_checkpoint = review_journal._checkpoint
    def interrupt_managed(phase):
        if phase=='creation_prepared':
            raise RuntimeError('Owned managed preparation')
    try:
        review_journal._checkpoint = interrupt_managed
        with redirect_stdout(io.StringIO()):
            worker_commands.run({'operation':'create_motif_draft','motif':motif['id']}, 'corpus-managed-pending', None, dispatch)
    except RuntimeError:
        pass
    finally:
        review_journal._checkpoint = previous_checkpoint
    call('list_drafts')
    from oxypanel import project_creation
    managed_destination = project_creation._destination({'operation':'create_motif_draft'},'corpus-managed-pending')
    managed_receipt = project_creation._folder(managed_destination)
    sorted((managed_receipt/'events').glob('*.json'))[-1].write_text('{')
    call('list_drafts')
    call('resume_cutting_workflow', path=generated['path'])
    # Recovery operations act solely on this script's disposable project.
    project_file = Path(root) / 'project.json'
    (Path(root) / 'project.pending.json').write_bytes(project_file.read_bytes())
    call('resume_pending_project', path=root)
    project_file.write_text('{broken')
    call('recover_project', path=root)
    call('doctor')
    from PIL import Image
    picture = base / 'framing.png'
    drawn = Image.new('RGB', (800, 400), 'black')
    for left in (250, 450):
        drawn.paste('white', (left, 100, left + 100, 300))
    drawn.save(picture)
    framed = call('new_project', path=str(base/'framing'), source=str(picture))
    # An image has no measured gaps before its tracing; its readings and its straightening have real answers.
    call('motif_gaps', path=framed['path'], motif='cut', reach=40)
    call('motif_gaps', path=str(base / 'catalog'), motif='cut', reach=40)
    settings = framed['project']['settings']
    call('suggest_readings', path=framed['path'], expected_source_sha256=framed['project']['source']['sha256'], settings=settings)
    placed = call('set_import_framing', path=framed['path'], expected_updated_utc=framed['project']['updated_utc'],
         expected_source_sha256=framed['project']['source']['sha256'],
         options={'mode':'crop','position_x':.5,'position_y':.5,'zoom':1,'margin':0},
         dimensions={'panel_width_mm':100,'panel_height_mm':200,'panels':3,'gap_mm':10})
    call('straighten_photo', path=framed['path'], expected_updated_utc=placed['project']['updated_utc'],
         expected_source_sha256=placed['project']['source']['sha256'], corners=[[0.1, 0.1], [0.9, 0.15], [0.85, 0.9], [0.12, 0.88]],
         dimensions={key: settings[key] for key in ('panel_width_mm', 'panel_height_mm', 'panels', 'gap_mm')})
    call('analyze', path=framed['path'])
    # Review decisions below are API fixtures in owned disposable files, never
    # a UI approval click or a decision about the user's project.
    review_source = base/'review-source.svg'
    review_source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    review_project = call('new_project', path=str(base/'review-project'), source=str(review_source), settings={'panel_width_mm':100,'panel_height_mm':200})
    review_project = call('analyze', path=review_project['path'])
    review_project=call('update_review_people',path=review_project['path'],expected_identity_sha256=review_project['review_people']['etag'],
                        change={'action':'create','name':'Auteur de recette'})
    reviewed = call('inspect_cutting_review', path=review_project['path'])['review']
    fields = {'path':review_project['path'], 'review_context_sha256':reviewed['context']['context_sha256'],
              'review_epoch':reviewed['epoch'], 'journal_id':reviewed['journal_id']}
    review_project = native_call('examine_cutting_item', 'corpus-review-items', review_project['journal_context_sha256'],
                                **fields, item_ids=[item['id'] for item in reviewed['items']], examined=True)
    native_call('accept_cutting_review', 'corpus-review-decision', review_project['journal_context_sha256'], **fields)
    dossier=call('load_dossier_inputs',path=review_project['path'])
    prepared=deepcopy(dossier['inputs'])
    count=review_project['project']['settings']['panels']
    prepared['quantities']={'panel_count':count,'values':list(range(1,count+1)),'unit':'piece'}
    call('save_dossier_inputs',path=review_project['path'],expected_dossier_sha256=dossier['etag'],inputs=prepared)
    call('export_cutting_package',path=review_project['path'],destination=str(base/'prepared-quantities.zip'),
         expected_revision=review_project['project']['active_revision'],quantities=prepared['quantities']['values'])
    current=call('load_dossier_inputs',path=review_project['path'])
    from oxypanel import dossier_inputs
    view=call('view_3d',path=review_project['path'],panel=1)
    study={key:'' for key in dossier_inputs.TEXT_FIELDS}
    study.update({key:None for key in dossier_inputs.NUMBER_FIELDS})
    study.update(rolling='unknown',method='unknown',limitsApplicable=False,materialCurve=None)
    binding=review_project['cutting_review']['context']['bindings']['panels'][0]
    row={'panel':1,'revision_id':review_project['project']['active_revision'],'geometry_sha256':binding['wkt_sha256'],
         'dimensions':{'width_mm':view['width_mm'],'height_mm':view['height_mm'],'thickness_mm':view['thickness_mm'],'unit':'mm'},
         'spec':{'axis':'vertical','positionMm':view['width_mm']/2,'angleDeg':90,'radiusMm':view['thickness_mm']*2},'repeat':False,'study':study}
    prepared=deepcopy(current['inputs']);prepared['bending']=[row]
    raw=json.dumps({'schema_version':2,'kind':'BendingStudyDraft','study':study})
    key='oxypanel:bending-study:v1:'+json.dumps([row['revision_id'],1,view['width_mm'],view['height_mm'],view['thickness_mm']],separators=(',',':'))
    call('save_dossier_inputs',path=review_project['path'],expected_dossier_sha256=current['etag'],inputs=prepared,
         local_copy={'kind':'bending','panel':1,'key':key,'raw':raw})
    profile=call('load_workshop_profile',path=review_project['path'])
    numeric=deepcopy(profile['profile']);numeric['schema_version']=3
    for key,rule in numeric['rules'].items():rule['measurement']=None
    numeric['rules']['bridges']['measurement']={'unit':'mm','value':8}
    numeric['name']='Atelier de recette'
    numeric['rules']['material'].update(value='S355 déclarée',source='Recette locale',date='2026-10-12')
    call('save_workshop_profile',path=review_project['path'],expected=profile['etag'],profile=numeric)
    from oxypanel import dossier_choices, projects, variant_study
    selected=dossier_choices.describe(projects.load(review_project['path'])[1])
    selected['choices']['pieces'][0]['bending_required']=True
    review_project=call('save_dossier_choices',path=review_project['path'],expected_choices_sha256=selected['etag'],choices=selected['choices'])
    dossier_review=call('inspect_dossier_review',path=review_project['path'])['review']
    fields={'path':review_project['path'],'review_context_sha256':dossier_review['context']['context_sha256'],
            'review_epoch':dossier_review['epoch'],'journal_id':dossier_review['journal_id']}
    for index,item in enumerate(dossier_review['items']):
        if item['requires_examination']:
            review_project=native_call('examine_dossier_item','corpus-dossier-item-'+str(index),review_project['journal_context_sha256'],
                                       **fields,item_id=item['id'],examined=True)
    review_project=native_call('accept_dossier_review','corpus-dossier-decision',review_project['journal_context_sha256'],**fields)
    review_project=call('update_review_people',path=review_project['path'],expected_identity_sha256=review_project['review_people']['etag'],
                        change={'action':'create','name':'Relectrice de recette'})
    decision=review_project['dossier_review']
    action_fields={**fields,'scope':'dossier','expected_identity_sha256':review_project['review_people']['etag'],
                   'record_sha256':decision['record_sha256']}
    review_project=native_call('second_review','corpus-second-review',review_project['journal_context_sha256'],**action_fields)
    ready=call('inspect_workshop_preparation',path=review_project['path'])
    review_project=native_call('freeze_workshop_pieces','corpus-frozen-pieces',review_project['journal_context_sha256'],path=review_project['path'],expected_revision=ready['revision'],expected_approval_sha256=ready['approval_sha256'])
    frozen_ref=review_project['project']['frozen_pieces'][-1]
    call('export_frozen_plan',directory=str(Path(review_project['path'])/frozen_ref['directory']),expected_manifest_sha256=frozen_ref['manifest_sha256'],destination=str(base/'plan.pdf'))
    package=call('export_frozen_package',directory=str(Path(review_project['path'])/frozen_ref['directory']),expected_manifest_sha256=frozen_ref['manifest_sha256'],destination=str(base/'workshop.zip'))
    call('inspect_workshop_package',file=package['file'],expected_archive_sha256=package['sha256'])
    export_project=native_call('prepare_workshop_export','corpus-prepare-export',review_project['journal_context_sha256'],
        path=review_project['path'],frozen_id=frozen_ref['id'],expected_manifest_sha256=frozen_ref['manifest_sha256'])
    export_row=export_project['workshop_exports']['entries'][0]
    export_project=native_call('resume_workshop_export','corpus-resume-export',export_project['journal_context_sha256'],
        path=review_project['path'],export_id=export_row['id'],expected_record_sha256=export_row['record_sha256'])
    export_project=native_call('publish_workshop_export','corpus-publish-export',export_project['journal_context_sha256'],
        path=review_project['path'],export_id=export_row['id'],expected_record_sha256=export_row['record_sha256'],destination=str(base/'journalled-workshop.zip'))
    export_row=export_project['workshop_exports']['entries'][0]
    call('workshop_delivery_summary',path=review_project['path'],export_id=export_row['id'],expected_archive_sha256=export_row['archive_sha256'])
    export_project=native_call('declare_workshop_sent','corpus-declare-sent',export_project['journal_context_sha256'],
        path=review_project['path'],export_id=export_row['id'],expected_record_sha256=export_row['record_sha256'],
        expected_archive_sha256=export_row['archive_sha256'],recipient='Atelier de recette',channel='email')
    declaration=export_project['workshop_delivery']['entries'][0]['declaration']
    export_project=native_call('record_supplier_response','corpus-supplier-reply',export_project['journal_context_sha256'],
        path=review_project['path'],transmission_id=declaration['id'],expected_archive_sha256=declaration['archive_sha256'],
        response_date=date.today().isoformat(),reference='OXY-CORPUS',quantity=2,decision='accepted',reservations='',
        confirmed_rules={'bridges':{'value':'Ponts de 6 mm','measurement':{'unit':'mm','value':6}}})
    supplier_reply=export_project['supplier_responses']['entries'][-1]
    export_project=native_call('prepare_workshop_export','corpus-prepare-cancel-export',export_project['journal_context_sha256'],
        path=review_project['path'],frozen_id=frozen_ref['id'],expected_manifest_sha256=frozen_ref['manifest_sha256'])
    cancelled=export_project['workshop_exports']['entries'][-1]
    review_project=native_call('cancel_workshop_export','corpus-cancel-export',export_project['journal_context_sha256'],
        path=review_project['path'],export_id=cancelled['id'],expected_record_sha256=cancelled['record_sha256'])
    call('inspect_workshop_exports',path=review_project['path'])
    call('inspect_frozen_pieces',directory=str(Path(review_project['path'])/review_project['project']['frozen_pieces'][-1]['directory']))
    call('inspect_review_history',path=review_project['path'],scope='dossier')
    review_project=native_call('revoke_review','corpus-revoke-review',review_project['journal_context_sha256'],**action_fields)
    # Copying confirmed rules marks the project dirty: keep it after every other step on this project.
    review_profile=call('load_workshop_profile',path=review_project['path'])
    native_call('apply_supplier_rules','corpus-apply-supplier-rules',review_project['journal_context_sha256'],
        path=review_project['path'],response_id=supplier_reply['id'],expected_profile_sha256=review_profile['etag'],confirmed_by='Recette')
    call('inspect_laser_zones', path=copy, panel=1)
    call('inspect_metal_width_map', path=copy, panel=1)
    call('supplier_questions', path=root)
    choices = {'series': ['bridges', 'tips', 'density'], 'step': 'narrow'}
    coupon = call('prepare_trial_coupon', path=copy, choices=choices)
    written = call('export_trial_coupon', path=copy, destination=str(Path(copy).parent / 'coupon.zip'), choices=choices,
                   expected_revision=coupon['revision'])
    call('record_coupon_reading', path=copy, coupon_id=written['coupon_id'], expected_archive_sha256=written['sha256'],
         reading={'measured_on': '2026-12-20', 'person': 'Recette', 'instrument': 'Pied à coulisse',
                  'rows': [{'id': 'P1', 'value': 3.9, 'uncertainty': 0.05, 'observation': 'Bord droit'}]})
    from PIL import Image
    Image.new('RGB', (64, 48), (130, 70, 40)).save(base / 'coupon.jpg')
    kept = call('add_coupon_photo', path=copy, coupon_id=written['coupon_id'], expected_archive_sha256=written['sha256'],
                source=str(base / 'coupon.jpg'), photo={'specimens': ['P1'], 'taken_on': '2026-12-20', 'person': 'Recette',
                                                        'permission': 'Accord fictif de recette', 'caption': 'Vue de face'})
    call('view_coupon_photos', path=copy, coupon_id=written['coupon_id'])
    call('withdraw_coupon_photo', path=copy, photo_id=kept['photo_id'])
    asked = call('load_dossier_inputs', path=copy)
    panels = projects.load(copy)[1]['settings']['panels']
    call('save_dossier_inputs', path=copy, expected_dossier_sha256=asked['etag'],
         inputs={**asked['inputs'], 'quantities': {'panel_count': panels, 'values': [2] * panels, 'unit': 'piece'}})
    counted = call('describe_sheet_lot', path=copy, coupon_id=written['coupon_id'])
    unknown = {'state': 'unknown', 'amount': None}
    call('record_supplier_quote', path=copy, coupon_id=written['coupon_id'], expected_lot_sha256=counted['sha256'],
         quote={'supplier': 'Atelier de recette', 'reference': 'RECETTE-1', 'received_on': '2026-12-20', 'currency': 'EUR', 'tax': 'excluded',
                'lines': {'fixed': unknown, 'material': {'state': 'included', 'amount': 120.5}, 'cutting': unknown, 'finish': unknown,
                          'transport': {'state': 'excluded', 'amount': None}}, 'total': 480, 'sheets': None, 'note': ''})
    call('describe_sheet_lot', path=copy, coupon_id=written['coupon_id'])
    # J2: incomplete series produces no threshold; once complete, dated update applies only after validation.
    call('propose_coupon_profile_update', path=copy, coupon_id=written['coupon_id'], expected_archive_sha256=written['sha256'])
    bridge_rows = [
        {'id': row['id'], 'value': row['nominal'], 'uncertainty': 0.05, 'observation': 'Intact'}
        for row in coupon['specimens'] if row['id'].startswith('P')
    ]
    call('record_coupon_reading', path=copy, coupon_id=written['coupon_id'], expected_archive_sha256=written['sha256'],
         reading={'measured_on': '2026-12-20', 'person': 'Recette', 'instrument': 'Pied à coulisse', 'rows': bridge_rows})
    proposed = call('propose_coupon_profile_update', path=copy, coupon_id=written['coupon_id'],
                    expected_archive_sha256=written['sha256'])
    call('apply_coupon_profile_update', path=copy, coupon_id=written['coupon_id'], expected_archive_sha256=written['sha256'],
         expected_profile_etag=proposed['profile_etag'], rule_keys=['bridges'], confirmed_by='Recette')
    # Last: a schema 5/6/7 save marks the project dirty, which later steps would refuse.
    from oxypanel.workshop_profile import upgrade_v7
    profile = call('load_workshop_profile', path=root)
    references = upgrade_v7(profile['profile'])
    for key, measurement in (('long_bridges', {'unit': 'mm', 'value': 12, 'length_mm': 100}),
                             ('open_area', {'unit': '%', 'value': 55}), ('handling', {'unit': 'kg', 'value': 30}), ('kerf', {'unit': 'mm', 'value': 0.2}),
                             ('placement', {'unit': 'mm', 'edge_mm': 15, 'spacing_mm': 10, 'edges_deducted': False,
                                            'spacing_covers_cut': True, 'rotations': 'half_turn', 'face': 'free'})):
        references['rules'][key]['measurement'] = measurement
    references['name'] = 'Atelier de recette'
    references['rules']['kerf'].update(value='Trait de 0,2 mm', source='Recette', date='2026-12-24', confirmed_by='Recette', status='confirmed')
    call('save_workshop_profile', path=root, expected=profile['etag'], profile=references)
    # Analysed again: the declared distances now give a mixed placement.
    call('analyze', path=root)
    call('describe_sheet_lot', path=root)
    call('supplier_questions', path=root)
    # The confirmed cut width gives way to a trial value, then comes back.
    profile = call('load_workshop_profile', path=root)
    trial = deepcopy(profile['profile'])
    trial['rules']['kerf'].update(value='Essai à 0,3 mm', status='provisional')
    call('save_workshop_profile', path=root, expected=profile['etag'], profile=trial)
    asked = call('threshold_origins', path=root)
    offer = next(row for row in asked['replaced'] if row['key'] == 'kerf')
    call('restore_workshop_rule', path=root, expected=asked['etag'], rule='kerf', history=offer['history'])
    call('threshold_origins', path=root)
    call('project_drawing', path=root)
    # Two thicknesses with a fabricated result each: the comparison reads them as it reads real ones.
    compared = {}
    for side, thickness in (('left', 3), ('right', 2)):
        made = call('new_project', path=str(base / side), source=str(review_source),
                    settings={'panel_width_mm': 100, 'panel_height_mm': 200, 'thickness_mm': thickness})
        call('analyze', path=made['path'])
        with mock.patch.object(projects, 'run_case', _fake_calculation):
            call('calculate', path=made['path'], panel=1, solver='aster', study=False)
        compared[side] = made['path']
    offered = call('project_result_choices', paths=list(compared.values()))['projects']
    chosen = {side: {'path': row['path'], 'run_id': row['runs'][0]['id'], 'signature': row['runs'][0]['signature']}
              for side, row in zip(compared, offered)}
    call('compare_project_results', **chosen, with_views=False)
    call('view_3d', path=compared['left'], panel=1, run_id=chosen['left']['run_id'])
    call('export_project_comparison', **chosen, destination=str(base / 'comparison'))
    # A thickness study whose second calculation breaks down, then is resumed.
    studied = compared['left']
    study = call('create_variant_study', path=studied, panel=1, solver='aster', mode='run', thicknesses=[2, 4])['variant_study_id']

    def breaks_down(case_path, solver, out):
        if variant_study.MechanicalCase.load(case_path)[0].thickness_mm == 4:
            raise OSError('panne fictive du corpus')
        return _fake_calculation(case_path, solver, out)

    with mock.patch.object(variant_study, 'run_case', breaks_down):
        call('launch_variant_study', path=studied, study=study)
    with mock.patch.object(variant_study, 'run_case', _fake_calculation):
        call('resume_variant_study', path=studied, study=study)
    call('variant_view', path=studied, study=study, index=2)
    call('variant_comparison', path=studied, study=study, index_a=1, index_b=2)
    return {'provenance': 'real Python desktop_worker.dispatch; disposable projects; no solver launch, calculation results are fabricated; review API fixtures only', 'records': records}


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='acier-contracts-') as temporary:
        # Canonical base: creation paths come back resolved, and macOS's TMPDIR sits under /var -> private/var.
        result = capture_corpus(Path(temporary).resolve())
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
