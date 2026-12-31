"""Immutable thickness-variant batches. They do not change the active project configuration.

A MechanicalStudy remains the mesh-convergence object of one case. A VariantStudy
is a separate batch: one frozen geometry, one solver, several thicknesses.
Execution, numerical verification and physical qualification stay independent.
Elastic screening does not predict a permanent set or a fatigue life.
"""
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
import csv
import fcntl
import html
import json
import math
import os
import re
import shutil
import uuid

from .mechanical import manifest, run_case, run_study
from .mechanical_case import MechanicalCase, MeshSettings, digest, file_digest, number, read_json, write_json
from .mechanical_limits import assess_limits
from .mechanical_study import verified_json
from .model import InputError
from .site_conditions import fr
from .view3d import STANDARD_GRAVITY, result_payload

SCHEMA = 1
KIND = 'VariantStudy'
DEFAULT_THICKNESSES_MM = (1.0, 1.5, 2.0, 3.0)
MODES = ('run', 'study')
SOLVERS = ('aster', 'calculix')
ID_RE = re.compile(r'variant-study-[0-9a-f]{12}\Z')
TERMINAL = ('completed', 'partial', 'failed', 'cancelled', 'interrupted')
STORED_KEYS = {
    'schema_version', 'kind', 'id', 'created_utc', 'updated_utc', 'panel', 'revision_id',
    'solver', 'mode', 'thicknesses_mm', 'estimate', 'execution_status', 'batch_complete',
    'qualification_status', 'numerical_status', 'reason', 'inputs', 'context', 'context_sha256',
    'variants', 'pid',
}


def now():
    return datetime.now(timezone.utc).isoformat()


def validate_thicknesses(values):
    """Accept 2 to 8 finite, strictly positive, distinct thicknesses. Keep the given order."""
    if not isinstance(values, list) or not 2 <= len(values) <= 8:
        raise InputError('Une étude d’épaisseurs contient de 2 à 8 valeurs ; liste refusée')
    chosen = []
    for raw in values:
        thickness = number(raw, 'épaisseur', 1e-6)
        if any(abs(thickness - previous) <= 1e-9 for previous in chosen):
            raise InputError('Épaisseurs distinctes requises ; liste refusée')
        chosen.append(thickness)
    return chosen


def validate_request(solver, mode, thicknesses):
    if solver not in SOLVERS:
        raise InputError('Solveur explicite requis : aster ou calculix')
    if mode not in MODES:
        raise InputError('Mode requis : study (convergence) ou run (calcul isolé exploratoire)')
    return validate_thicknesses(thicknesses)


def estimate(thicknesses, mode, mesh, resources):
    levels = 1 if mode == 'run' else mesh.max_levels
    return {
        'variants': len(thicknesses),
        'levels_authorized_per_variant': levels,
        'maximum_solver_runs': len(thicknesses) * levels,
        'solver_cpus': resources.cpus,
        'solver_memory_mb': resources.memory_mb,
        'solver_timeout_seconds': resources.timeout_seconds,
        'mesh_timeout_seconds': mesh.timeout_seconds,
        'execution': 'sequential',
        'note': ('Coût maximal avant lancement. Limites solveur inchangées et délai Gmsh distinct. '
                 'Une étude peut s’arrêter plus tôt si ses critères de convergence sont atteints. '
                 'Aucune de ces limites n’est une qualification physique.'),
    }


def _identifier(root):
    for _ in range(8):
        identifier = 'variant-study-' + uuid.uuid4().hex[:12]
        if not (root/'variant-studies'/identifier).exists():
            return identifier
    raise InputError('Identifiant de lot indisponible')


def _check_id(identifier):
    if not isinstance(identifier, str) or not ID_RE.fullmatch(identifier):
        raise InputError('Identifiant de lot invalide')
    return identifier


def _study_dir(root, identifier):
    from .review_journal import _safe
    directory = _safe(Path(root).resolve(),'variant-studies/'+_check_id(identifier))
    if not directory.is_relative_to(Path(root).resolve()):
        raise InputError('Chemin de lot hors du projet')
    return directory


def _relative(path, root):
    path = Path(path).resolve()
    root = Path(root).resolve()
    if not path.is_relative_to(root):
        raise InputError('Chemin hors du projet')
    return str(path.relative_to(root))


def _load_stored(directory):
    path = directory/'study.json'
    if not path.is_file():
        raise InputError('Lot introuvable')
    data = read_json(path)
    return validate_stored(data,directory.name)


def validate_stored(data,identifier):
    if not isinstance(data, dict) or set(data) != STORED_KEYS:
        raise InputError('Schéma de lot refusé')
    if data['schema_version'] != SCHEMA or data['kind'] != KIND or data['id'] != identifier:
        raise InputError('Version ou identité de lot refusée')
    for key in ('inputs', 'context', 'variants', 'estimate'):
        if not isinstance(data[key], dict if key != 'variants' else list):
            raise InputError('Lot incomplet')
    return data


def _write_stored(directory, study):
    if set(study) != STORED_KEYS:
        raise InputError('Schéma de lot refusé à l’écriture')
    study['updated_utc'] = now()
    from .review_auxiliary import write
    root = directory.parent.parent
    write(root, {str((directory/'study.json').relative_to(root)):study})


def _sync_evidence(directory, root):
    from .review_journal import _safe, _sync
    directory = Path(directory)
    _safe(root,str(directory.relative_to(root)))
    folders = {directory, Path(root)}
    parent = directory.parent
    while parent != Path(root):
        folders.add(parent)
        parent = parent.parent
    for item in directory.rglob('*'):
        _safe(directory,str(item.relative_to(directory)))
        if item.is_dir():
            folders.add(item)
        elif item.is_file():
            with item.open('rb') as stream:
                os.fsync(stream.fileno())
        else:
            raise InputError('Preuve du lot incompatible')
    for folder in sorted(folders,key=lambda folder:len(folder.parts),reverse=True):
        _sync(folder)


def validate_evidence(directory, study):
    """A metadata publication can only point to the frozen, verified inputs."""
    try:
        _validate_evidence(directory,study)
    except (KeyError,TypeError,ValueError,AttributeError,IndexError,OSError) as exc:
        raise InputError('Preuves du lot incompatibles ou absentes ; fichiers conservés') from exc


def _validate_evidence(directory, study):
    from .review_journal import _safe, _read
    from .review_package import verified_files
    validate_request(study['solver'], study['mode'], study['thicknesses_mm'])
    variants = study['variants']
    if ([v['thickness_mm'] for v in variants] != study['thicknesses_mm']
            or [v['index'] for v in variants] != list(range(1,len(variants)+1))):
        raise InputError('Liste de variantes incohérente')
    inputs = _safe(directory,'inputs')
    inventory = _read(_safe(inputs,'manifest.json'))
    if (set(inventory) != {'schema_version','files'} or type(inventory.get('schema_version')) is not int
            or inventory['schema_version'] != 1):
        raise InputError('Inventaire des entrées incompatible')
    for name in inventory.get('files',{}):
        _safe(inputs,name)
    files = dict(verified_files(inputs, inventory))
    required = {'geometry.wkt':study['inputs']['geometry_sha256'],
                'base-case.json':study['inputs']['base_case_sha256']}
    if (study['inputs'].get('geometry') != 'inputs/geometry.wkt'
            or study['inputs'].get('base_case') != 'inputs/base-case.json'):
        raise InputError('Chemin des entrées figées incompatible')
    required.update({v['case']:v['case_sha256'] for v in variants})
    for name, expected in required.items():
        if name not in files or file_digest(_safe(inputs,name)) != expected:
            raise InputError('Entrée figée modifiée ou absente : '+name)
    base, source = MechanicalCase.load(files['base-case.json'])
    if source.resolve() != (inputs/'geometry.wkt').resolve():
        raise InputError('Source du cas hors des entrées figées')
    context, sha = _context(base, file_digest(source), study['solver'], study['mode'])
    if context != study['context'] or sha != study['context_sha256']:
        raise InputError('Contexte figé incohérent')
    for variant in variants:
        case, geometry = MechanicalCase.load(files[variant['case']])
        if (geometry.resolve() != (inputs/'geometry.wkt').resolve()
                or case.thickness_mm != variant['thickness_mm']
                or _context(case, required['geometry.wkt'], study['solver'], study['mode'])[0] != context):
            raise InputError('Cas de variante incohérent')
        for number_, attempt in enumerate(variant['attempts'],1):
            if (attempt.get('number') != number_
                    or attempt.get('directory') != f'variants/{variant["index"]:02d}/attempt-{number_}'):
                raise InputError('Identité de tentative incompatible')
            if attempt.get('result_sha256') is None:
                continue
            result_dir = _safe(directory,attempt['directory']+'/result')
            filename = 'study.json' if study['mode']=='study' else 'run.json'
            if file_digest(_safe(result_dir,filename)) != attempt['result_sha256']:
                raise InputError('Résultat de tentative modifié')
            inventory = _read(_safe(result_dir,'manifest.json'))
            if (set(inventory) != {'schema_version','files'} or type(inventory.get('schema_version')) is not int
                    or inventory['schema_version'] != 1):
                raise InputError('Inventaire des résultats incompatible')
            for name in inventory.get('files',{}):
                _safe(result_dir,name)
            verified_json(result_dir,filename)


@contextmanager
def _running(directory):
    handle = open(directory/'.running.lock', 'a+')
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise InputError('Ce lot est déjà en cours d’exécution') from None
    try:
        yield
    finally:
        fcntl.flock(handle, fcntl.LOCK_UN)
        handle.close()


def _running_held(directory):
    path = directory/'.running.lock'
    if not path.exists():
        return False
    handle = open(path, 'a+')
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        return True
    fcntl.flock(handle, fcntl.LOCK_UN)
    handle.close()
    return False


def _jsonable(value):
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    return value


def _context(case, geometry_sha, solver, mode):
    from dataclasses import asdict
    payload = _jsonable({
        'geometry_sha256': geometry_sha,
        'width_mm': case.width_mm, 'height_mm': case.height_mm, 'support': case.support,
        'loads': asdict(case.loads), 'material': asdict(case.material), 'mesh': case.mesh.to_dict(),
        'resources': asdict(case.resources), 'units': case.units,
        'source_coordinates': case.source_coordinates, 'solver': solver, 'mode': mode,
    })
    if case.aster_postprocessing != 'auto':
        payload['aster_postprocessing'] = case.aster_postprocessing
    return payload, digest(payload)


def _finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def _blank():
    return {
        'mass_kg': None, 'reference_weight_N': None, 'max_displacement_mm': None,
        'min_uz_mm': None, 'max_uz_mm': None, 'max_von_mises_MPa': None, 'stress_method': None,
        'yield_status': None, 'yield_ratio': None, 'yield_reason': None,
        'numerical_status': None, 'balance_force_relative': None, 'balance_moment_relative': None,
        'balance_passed': None, 'solver_seconds': None, 'convergence': None,
        'applied_force_N': None, 'self_weight_note': 'Le poids de référence affiché n’est pas une charge ajoutée au calcul.',
    }


def _from_results(case, results, solver_seconds, convergence, numerical_status):
    row = _blank()
    row['numerical_status'] = numerical_status
    row['solver_seconds'] = _finite(solver_seconds)
    row['convergence'] = convergence
    if not isinstance(results, dict):
        row['missing_reason'] = 'Résultats absents'
        return row
    row['mass_kg'] = _finite(results.get('mass_kg'))
    if row['mass_kg'] is not None:
        row['reference_weight_N'] = row['mass_kg'] * STANDARD_GRAVITY
    row['max_displacement_mm'] = _finite(results.get('max_displacement_mm'))
    row['min_uz_mm'] = _finite(results.get('min_uz_mm'))
    row['max_uz_mm'] = _finite(results.get('max_uz_mm'))
    row['max_von_mises_MPa'] = _finite(results.get('max_von_mises_MPa'))
    method = results.get('stress_method')
    row['stress_method'] = method if isinstance(method, str) and method else None
    force = results.get('applied_force_N')
    row['applied_force_N'] = force if isinstance(force, list) and len(force) == 3 and all(_finite(x) is not None for x in force) else None
    balance = results.get('balance') if isinstance(results.get('balance'), dict) else {}
    row['balance_force_relative'] = _finite(balance.get('relative_force_error'))
    row['balance_moment_relative'] = _finite(balance.get('relative_moment_error'))
    row['balance_passed'] = balance.get('passed') if isinstance(balance.get('passed'), bool) else None
    assessment = results.get('model_assessment')
    if not isinstance(assessment, dict) and row['max_von_mises_MPa'] is not None and row['min_uz_mm'] is not None and row['max_uz_mm'] is not None:
        material = case.get('material', {}) if isinstance(case, dict) else case.material
        loads = case['loads'] if isinstance(case, dict) else case.loads
        thickness = case['thickness_mm'] if isinstance(case, dict) else case.thickness_mm
        assessment = assess_limits(material, loads, thickness, row['max_von_mises_MPa'], max(abs(row['min_uz_mm']), abs(row['max_uz_mm'])))
    if isinstance(assessment, dict):
        yield_data = assessment.get('yield') if isinstance(assessment.get('yield'), dict) else {}
        row['yield_status'] = yield_data.get('status')
        row['yield_ratio'] = _finite(yield_data.get('ratio')) if yield_data.get('ratio') is not None else None
        if row['yield_status'] == 'thickness_outside_source':
            row['yield_reason'] = 'Épaisseur hors de la plage de la donnée matière : σ/fy non appliqué. La contrainte calculée est conservée.'
        elif row['yield_status'] == 'missing_data':
            row['yield_reason'] = 'Limite élastique absente : σ/fy non calculé.'
        elif row['yield_ratio'] is None:
            row['yield_reason'] = 'Rapport σ/fy indisponible.'
    else:
        row['yield_reason'] = 'Indicateur élastique indisponible.'
    missing = [name for name in ('mass_kg', 'max_displacement_mm', 'max_von_mises_MPa') if row[name] is None]
    row['missing_reason'] = ('Valeur absente : ' + ', '.join(missing)) if missing else None
    return row


def _solver_seconds(result_dir, mode):
    if mode == 'run':
        run = verified_json(result_dir, 'run.json')
        return _finite(run.get('timings', {}).get('solver_seconds')), None, run
    study = verified_json(result_dir, 'study.json')
    total, found = 0.0, False
    for entry in study.get('runs', []):
        folder = entry.get('directory')
        if not isinstance(folder, str):
            continue
        path = result_dir/folder/'run.json'
        if not path.is_file():
            continue
        timing = read_json(path).get('timings', {}).get('solver_seconds')
        if _finite(timing) is not None:
            total += timing
            found = True
    convergence = study.get('convergence')
    last = convergence[-1] if isinstance(convergence, list) and convergence else None
    return (total if found else None), last, study


def _verified_attempt(directory, study, variant):
    """Bind a complete result to this frozen case and recorded attempt, not just its own manifest."""
    attempt = variant['attempts'][-1]
    case_path = _case_for_attempt(directory, variant)
    if file_digest(case_path) != attempt['input_sha256']:
        raise InputError('Entrée différente de la tentative enregistrée')
    result_dir = (directory/attempt['directory']/'result').resolve()
    if not result_dir.is_relative_to(directory.resolve()):
        raise InputError('Tentative hors du lot')
    filename = 'run.json' if study['mode'] == 'run' else 'study.json'
    if file_digest(result_dir/filename) != attempt['result_sha256']:
        raise InputError('Résultat différent de la tentative enregistrée')
    payload = verified_json(result_dir, filename)
    case, _source = MechanicalCase.load(case_path)
    if payload.get('case') != _jsonable(case.to_dict()) or payload.get('solver') != study['solver'] or case.thickness_mm != variant['thickness_mm']:
        raise InputError('Résultat incompatible avec le cas figé ou le solveur')
    return result_dir, payload


def _summarize_attempt(directory, variant, study):
    mode = study['mode']
    attempt = variant['attempts'][-1] if variant.get('attempts') else None
    if not attempt:
        return _blank() | {'missing_reason': variant.get('reason') or 'Aucun calcul'}
    result_dir = directory/attempt['directory']/'result'
    if variant['status'] != 'completed':
        row = _blank()
        row['missing_reason'] = variant.get('reason') or 'Calcul non terminé : aucune valeur présentée comme un résultat de lot'
        row['numerical_status'] = attempt.get('numerical_status')
        return row
    try:
        result_dir, _payload = _verified_attempt(directory, study, variant)
        seconds, convergence, payload = _solver_seconds(result_dir, mode)
    except (InputError, OSError, ValueError, KeyError) as exc:
        row = _blank()
        row['missing_reason'] = f'Preuve refusée : {exc}'
        return row
    if mode == 'run':
        results = payload.get('results') if payload.get('execution_status') == 'completed' else None
        numerical = payload.get('numerical_status')
        case = payload.get('case')
    else:
        finished = [item for item in payload.get('runs', []) if item.get('execution_status') == 'completed' and 'results' in item]
        results = finished[-1]['results'] if finished and payload.get('execution_status') == 'completed' else None
        numerical = payload.get('numerical_status')
        case = payload.get('case')
        if payload.get('execution_status') != 'completed':
            results = None
    if not isinstance(case, dict):
        row = _blank()
        row['missing_reason'] = 'Cas absent de la preuve'
        return row
    return _from_results(case, results, seconds, convergence, numerical)


def _public_variant(directory, study, variant):
    row = _summarize_attempt(directory, variant, study)
    return {
        'index': variant['index'], 'thickness_mm': variant['thickness_mm'], 'status': variant['status'],
        'reason': variant.get('reason'), 'attempts': len(variant.get('attempts', [])),
        'active_attempt': variant.get('active_attempt'),
        'result_sha256': variant['attempts'][-1].get('result_sha256') if variant.get('attempts') else None, **row,
    }


def _refresh_interrupted(directory, study, already_held=False):
    # already_held means this process owns the lock, so a stored "running" state belongs to a dead writer.
    if study['execution_status'] != 'running' or (not already_held and _running_held(directory)):
        return study, False
    study['execution_status'] = 'interrupted'
    study['batch_complete'] = False
    study['reason'] = 'Processus absent à la réouverture. Les preuves déjà écrites sont conservées ; aucune reprise automatique.'
    study['pid'] = None
    for variant in study['variants']:
        if variant['status'] == 'running':
            variant['status'] = 'interrupted'
            variant['reason'] = 'Calcul interrompu. La tentative conservée n’est pas un lot terminé.'
        elif variant['status'] == 'pending':
            variant['status'] = 'not_started'
            variant['reason'] = 'Non démarrée'
    return study, True


def public_summary(root, study, directory):
    from . import projects
    from .variant_identity import summary as identity_summary, defaults as identity_defaults
    root, project = projects.load(root)
    rows = [_public_variant(directory, study, variant) for variant in study['variants']]
    verified = sum(1 for row in rows if row['status'] == 'completed' and row.get('missing_reason') is None)
    complete = bool(study['batch_complete']) and verified == len(rows) and len(rows) > 0
    signature = digest({'context_sha256':study['context_sha256'], 'revision_id':study['revision_id'],
                        'geometry_sha256':study['inputs']['geometry_sha256'], 'solver':study['solver'],
                        'mode':study['mode'], 'execution_status':study['execution_status'], 'variants':rows})
    revision_current = study['revision_id'] == project.get('active_revision') and not project.get('dirty')
    active_mechanical = {**project['mechanical'],
                         'mesh': MeshSettings(**project['mechanical']['mesh']).to_dict()}
    configuration_current = revision_current and all(
        study['context'].get(key) == _jsonable(active_mechanical.get(key))
        for key in ('support', 'loads', 'material', 'mesh', 'resources'))
    configuration_current = configuration_current and (
        study['context'].get('aster_postprocessing', 'auto') ==
        project['mechanical'].get('aster_postprocessing', 'auto'))
    try:
        identity = identity_summary(directory, study)
    except (InputError, OSError, ValueError, KeyError, TypeError) as exc:
        # Display metadata must never invalidate otherwise readable mechanical evidence.
        identity = {**identity_defaults(study), 'version': None, 'can_undo': False, 'can_redo': False,
                    'origin': {}, 'read_error': str(exc)}
    return {
        'schema_version': SCHEMA, 'kind': KIND, 'id': study['id'], 'panel': study['panel'],
        'revision_id': study['revision_id'], 'geometry_sha256': study['inputs']['geometry_sha256'],
        'solver': study['solver'], 'mode': study['mode'], 'thicknesses_mm': study['thicknesses_mm'],
        'estimate': study['estimate'], 'execution_status': study['execution_status'],
        'batch_complete': complete, 'qualification_status': 'not_evaluated',
        'numerical_status': 'per_variant', 'reason': study.get('reason'),
        'context': study['context'], 'context_sha256': study['context_sha256'],
        'revision_matches_active': revision_current,
        'configuration_matches_active': configuration_current,
        'active_thickness_mm': project['settings']['thickness_mm'],
        'result_signature_sha256':signature, 'variants_verified': verified, 'variant_count': len(rows),
        'identity': identity, 'name': identity['name'],
        'variants': [{**row, 'name': identity['variants'][str(row['index'])]} for row in rows],
        'limitations': [
            'Exécution, vérification numérique et qualification physique sont des états distincts.',
            'Une alerte élastique ne prédit ni un pli permanent ni une durée de vie en fatigue.',
            'Les maxima Aster (faces) et CalculiX (enveloppe de Gauss) ne sont pas déclarés égaux.',
            'Le poids de référence n’est pas ajouté aux charges du calcul.',
        ],
    }


def list_summaries(root):
    folder = Path(root)/'variant-studies'
    if not folder.is_dir():
        return []
    found = []
    for child in sorted(path for path in folder.iterdir() if path.is_dir()):
        if not (child/'study.json').is_file():
            continue
        try:
            study = _load_stored(child)
            # Opening a project diagnoses the dead writer in memory. Only an
            # explicit execution/recovery action may persist a new study state.
            study, _ = _refresh_interrupted(child, study)
            found.append(public_summary(root, study, child))
        except (InputError, OSError, ValueError, KeyError) as exc:
            found.append({'schema_version': SCHEMA, 'kind': KIND, 'id': child.name,
                          'execution_status': 'unreadable', 'batch_complete': False,
                          'qualification_status': 'not_evaluated', 'reason': str(exc), 'variants': []})
    return found


def create_from_project(root, panel, solver, mode, thicknesses):
    from . import projects
    thicknesses = validate_request(solver, mode, thicknesses if thicknesses is not None else list(DEFAULT_THICKNESSES_MM))
    with projects.project_writer(root) as root:
        built = projects.build_case(root, panel)
        case, source = built['case'], built['source']
        geometry_sha = file_digest(source)
        identifier = _identifier(root)
        directory = _study_dir(root,identifier)
        (directory/'inputs'/'cases').mkdir(parents=True)
        geometry = directory/'inputs'/'geometry.wkt'
        shutil.copyfile(source, geometry)
        if file_digest(geometry) != geometry_sha:
            raise InputError('Copie de géométrie non conforme')
        stored_base = replace(case, source='geometry.wkt', source_sha256=geometry_sha)
        write_json(directory/'inputs'/'base-case.json', stored_base.to_dict())
        context, context_sha = _context(stored_base, geometry_sha, solver, mode)
        variants = []
        for index, thickness in enumerate(thicknesses, 1):
            variant_case = replace(stored_base, thickness_mm=thickness, name=f'{case.name} — {fr(thickness)} mm',
                                    source='../geometry.wkt', source_sha256=geometry_sha)
            relative = f'cases/{index:02d}.json'
            write_json(directory/'inputs'/relative, variant_case.to_dict())
            # Same frozen inputs except thickness. Gravity vector is identical; the weight force is recomputed at solve time.
            if variant_case.loads != stored_base.loads or variant_case.material != stored_base.material or variant_case.support != stored_base.support:
                raise InputError('Une variante a modifié autre chose que l’épaisseur')
            variants.append({
                'index': index, 'thickness_mm': thickness, 'status': 'pending', 'reason': None,
                'case': relative, 'case_sha256': file_digest(directory/'inputs'/relative),
                'attempts': [], 'active_attempt': None,
            })
        study = {
            'schema_version': SCHEMA, 'kind': KIND, 'id': identifier, 'created_utc': now(), 'updated_utc': now(),
            'panel': panel, 'revision_id': built['revision']['id'], 'solver': solver, 'mode': mode,
            'thicknesses_mm': thicknesses, 'estimate': estimate(thicknesses, mode, stored_base.mesh, stored_base.resources),
            'execution_status': 'created', 'batch_complete': False, 'qualification_status': 'not_evaluated',
            'numerical_status': 'per_variant', 'reason': None,
            'inputs': {
                'geometry': 'inputs/geometry.wkt', 'geometry_sha256': geometry_sha,
                'base_case': 'inputs/base-case.json', 'base_case_sha256': file_digest(directory/'inputs'/'base-case.json'),
                'origin_geometry': _relative(source, root),
            },
            'context': context, 'context_sha256': context_sha, 'variants': variants, 'pid': None,
        }
        manifest(directory/'inputs')
        _sync_evidence(directory/'inputs',root)
        from .variant_identity import initial_data
        _root, project = projects.load(root)
        metadata = initial_data(directory, study, {'project_name': project['name'], 'source': project['source']})
        from .review_auxiliary import write
        write(root, {str((directory/'study.json').relative_to(root)):study,
                     str((directory/'identity.json').relative_to(root)):metadata})
        snapshot = projects.snapshot(root)
        snapshot['variant_study_id'] = identifier
        return snapshot


def _case_for_attempt(directory, variant):
    path = directory/'inputs'/variant['case']
    if file_digest(path) != variant['case_sha256']:
        raise InputError(f'Cas figé modifié pour l’épaisseur {fr(variant["thickness_mm"])} mm')
    geometry = directory/'inputs'/'geometry.wkt'
    study = _load_stored(directory)
    if file_digest(geometry) != study['inputs']['geometry_sha256']:
        raise InputError('Géométrie figée modifiée')
    if file_digest(directory/'inputs'/'base-case.json') != study['inputs']['base_case_sha256']:
        raise InputError('Cas de base modifié')
    return path


def _mark_remaining(variants, start, status, reason):
    for variant in variants[start:]:
        if variant['status'] in ('pending', 'running'):
            variant['status'] = status
            variant['reason'] = reason


def _finish_batch(study):
    statuses = [variant['status'] for variant in study['variants']]
    study['batch_complete'] = bool(statuses) and all(status == 'completed' for status in statuses)
    if study['execution_status'] == 'running':
        if study['batch_complete']:
            study['execution_status'] = 'completed'
            study['reason'] = None
        elif any(status == 'completed' for status in statuses):
            study['execution_status'] = 'partial'
            study['reason'] = 'Lot incomplet : des variantes n’ont pas de calcul terminé. Le lot n’est pas présenté comme réussi.'
        elif all(status == 'failed' for status in statuses):
            study['execution_status'] = 'failed'
        else:
            study['execution_status'] = 'failed'
            study['reason'] = study.get('reason') or 'Lot non terminé'
    study['pid'] = None


def _usable(payload, mode):
    if payload.get('execution_status') != 'completed':
        return False
    if mode == 'run':
        return isinstance(payload.get('results'), dict)
    return any(item.get('execution_status') == 'completed' and isinstance(item.get('results'), dict) for item in payload.get('runs', []))


def _record_attempt(directory, study, variant, mode, runner, emit, index, count):
    number_ = len(variant['attempts']) + 1
    attempt_dir = directory/'variants'/f'{variant["index"]:02d}'/f'attempt-{number_}'
    if attempt_dir.exists():
        raise InputError('Tentative déjà présente')
    attempt_dir.mkdir(parents=True)
    case_path = _case_for_attempt(directory, variant)
    attempt = {
        'number': number_, 'directory': _relative(attempt_dir, directory), 'status': 'running', 'reason': None,
        'started_utc': now(), 'finished_utc': None, 'input_sha256': file_digest(case_path),
        'result_sha256': None, 'numerical_status': 'not_evaluated',
    }
    variant['attempts'].append(attempt)
    variant['active_attempt'] = number_
    variant['status'] = 'running'
    variant['reason'] = None
    _write_stored(directory, study)

    def level_emit(data):
        level = data.get('level')
        emit({'stage': 'variant', 'variant_index': index, 'variant_count': count, 'level': level,
              'message': f'variante {index}/{count}, niveau {level}'})

    if mode == 'run':
        emit({'stage': 'variant', 'variant_index': index, 'variant_count': count, 'level': 1,
              'message': f'variante {index}/{count}, niveau 1'})
    try:
        runner(case_path, study['solver'], attempt_dir/'result', mode, level_emit)
    except KeyboardInterrupt:
        attempt.update(status='cancelled', reason='Annulation utilisateur', finished_utc=now())
        variant.update(status='cancelled', reason='Annulation utilisateur')
        raise
    except (InputError, OSError, ValueError, KeyError) as exc:
        attempt.update(status='failed', reason=str(exc), finished_utc=now())
        variant.update(status='failed', reason=str(exc))
        return
    result_dir = attempt_dir/'result'
    filename = 'study.json' if mode == 'study' else 'run.json'
    if not (result_dir/filename).is_file():
        attempt.update(status='failed', reason='Aucune preuve écrite', finished_utc=now())
        variant.update(status='failed', reason='Aucune preuve écrite')
        return
    try:
        payload = verified_json(result_dir, filename)
        _sync_evidence(result_dir,directory.parent.parent)
    except (InputError, OSError, ValueError, KeyError) as exc:
        attempt.update(status='failed', reason=str(exc), finished_utc=now())
        variant.update(status='failed', reason=str(exc))
        return
    execution = payload.get('execution_status')
    attempt.update(status=execution, numerical_status=payload.get('numerical_status'),
                   result_sha256=file_digest(result_dir/filename), finished_utc=now(), reason=payload.get('reason'))
    if execution == 'completed' and _usable(payload, mode):
        variant.update(status='completed', reason=None)
    elif execution == 'completed':
        variant.update(status='failed', reason='Exécution terminée sans résultats exploitables')
        attempt.update(status='failed', reason=variant['reason'])
    elif execution == 'cancelled':
        variant.update(status='cancelled', reason=payload.get('reason') or 'Annulation utilisateur')
    else:
        variant.update(status=execution if execution in ('failed', 'timed_out', 'cancelled') else 'failed',
                       reason=payload.get('reason') or 'Calcul non terminé')


def _execute(root, identifier, resume, emit, runner):
    from . import projects
    emit = emit or (lambda data: None)
    runner = runner or _default_runner
    with projects.project_writer(root) as root:
        directory = _study_dir(root, identifier)
        with _running(directory):
            study = _load_stored(directory)
            study, interrupted = _refresh_interrupted(directory, study, already_held=True)
            if interrupted:
                _write_stored(directory, study)
                if not resume:
                    raise InputError('Ce lot était interrompu. La reprise doit être demandée explicitement.')
            allowed = ('created',) if not resume else ('partial', 'failed', 'cancelled', 'interrupted')
            if study['execution_status'] not in allowed:
                raise InputError('Lancement ou reprise incompatible avec l’état du lot')
            if (directory/'cancel.requested').is_file():
                (directory/'cancel.requested').unlink()
            study['execution_status'] = 'running'
            study['batch_complete'] = False
            study['pid'] = os.getpid()
            study['reason'] = None
            _write_stored(directory, study)
            try:
                pending = [variant for variant in study['variants'] if variant['status'] != 'completed']
                if resume:
                    for variant in pending:
                        if variant['status'] in ('failed', 'cancelled', 'interrupted', 'not_started', 'timed_out'):
                            variant['status'] = 'pending'
                            variant['reason'] = 'Reprise explicite : nouvelle tentative'
                for position, variant in enumerate(study['variants'], 1):
                    if variant['status'] == 'completed':
                        continue
                    if (directory/'cancel.requested').is_file():
                        _mark_remaining(study['variants'], position-1, 'not_started', 'Annulée avant démarrage')
                        study['execution_status'] = 'cancelled'
                        study['reason'] = 'Annulation utilisateur avant les variantes restantes'
                        break
                    _write_stored(directory, study)
                    _record_attempt(directory, study, variant, study['mode'], runner, emit, position, len(study['variants']))
                    _write_stored(directory, study)
                    if variant['status'] == 'cancelled':
                        _mark_remaining(study['variants'], position, 'not_started', 'Non démarrée après annulation')
                        study['execution_status'] = 'cancelled'
                        study['reason'] = 'Annulation utilisateur. Les variantes déjà terminées sont conservées.'
                        break
                else:
                    _finish_batch(study)
                if study['execution_status'] == 'running':
                    _finish_batch(study)
            except KeyboardInterrupt:
                _mark_remaining(study['variants'], 0, 'not_started', 'Non démarrée après annulation')
                for variant in study['variants']:
                    if variant['status'] == 'running':
                        variant['status'] = 'cancelled'
                        variant['reason'] = 'Annulation utilisateur'
                study['execution_status'] = 'cancelled'
                study['reason'] = 'Annulation utilisateur. Les variantes déjà terminées sont conservées.'
                study['batch_complete'] = False
            finally:
                if study['execution_status'] == 'running':
                    study['execution_status'] = 'failed'
                    study['batch_complete'] = False
                    study['reason'] = study.get('reason') or 'Exécution interrompue sans état final'
                study['pid'] = None
                from .review_journal import inspect
                if inspect(root)['state'] != 'pending':
                    _write_stored(directory, study)
        snapshot = projects.snapshot(root)
        snapshot['variant_study_id'] = identifier
        return snapshot


def _default_runner(case_path, solver, out, mode, emit):
    if mode == 'run':
        return run_case(case_path, solver, out)
    if mode == 'study':
        return run_study(case_path, solver, out, emit=emit)
    raise InputError('Mode de lot inconnu')


def launch_from_project(root, identifier, emit=None, runner=None):
    return _execute(root, identifier, False, emit, runner)


def resume_from_project(root, identifier, emit=None, runner=None):
    return _execute(root, identifier, True, emit, runner)


def request_cancel(root, identifier):
    directory = _study_dir(root, identifier)
    if not (directory/'study.json').is_file():
        raise InputError('Lot introuvable')
    (directory/'cancel.requested').write_text('annulation\n')
    return {'id': identifier, 'cancel_requested': True}


def _row_pair(summary, index_a, index_b):
    if type(index_a) is not int or type(index_b) is not int or index_a == index_b:
        raise InputError('Deux variantes distinctes sont requises')
    rows = {row['index']: row for row in summary['variants']}
    if index_a not in rows or index_b not in rows:
        raise InputError('Variante absente de ce lot')
    return rows[index_a], rows[index_b]


def compare_summary(summary, index_a, index_b):
    """Thickness may differ. Any other context difference blocks a shared scale and a shared camera."""
    left, right = _row_pair(summary, index_a, index_b)
    differences = []
    if summary.get('execution_status') == 'unreadable':
        differences.append(summary.get('reason') or 'Lot illisible')
    for row in (left, right):
        if row['status'] != 'completed' or row.get('missing_reason'):
            differences.append(f'Variante {row["index"]} ({fr(row["thickness_mm"])} mm) : {row.get("reason") or row.get("missing_reason") or row["status"]}')
    if left.get('stress_method') and right.get('stress_method') and left['stress_method'] != right['stress_method']:
        differences.append('Méthodes d’extraction des contraintes différentes : pas de superposition d’échelles.')
    if summary.get('mode') == 'run':
        policy = 'Calcul isolé exploratoire : la convergence de maillage n’est pas établie par ce lot.'
    else:
        policy = 'Étude de convergence : lire l’état numérique de chaque variante, distinct de l’exécution.'
    yield_allowed = left.get('yield_ratio') is not None and right.get('yield_ratio') is not None
    yield_reason = None if yield_allowed else 'σ/fy n’est comparé que lorsque les deux variantes ont une limite applicable. L’absence de fy n’est pas affichée comme un rapport favorable.'
    shared = None
    if not differences:
        stresses = [left.get('max_von_mises_MPa'), right.get('max_von_mises_MPa')]
        if any(value is None for value in stresses):
            differences.append('Maximum de contrainte absent : échelle commune refusée.')
        else:
            shared = max(stresses)
    return {
        'schema_version': SCHEMA, 'kind': 'VariantComparison', 'study_id': summary['id'],
        'index_a': index_a, 'index_b': index_b, 'result_signature_sha256':summary.get('result_signature_sha256'),
        'superposition_allowed': not differences,
        'differences': differences, 'shared_stress_max_MPa': shared,
        'shared_scale_note': 'Échelle de contraintes commune aux deux vues.' if shared is not None else 'Échelle commune non disponible.',
        'local_scale_note': 'Une échelle locale est un choix d’affichage explicite ; elle ne modifie aucune contrainte calculée.',
        'yield_comparison_allowed': yield_allowed and not differences, 'yield_comparison_reason': yield_reason,
        'calculation_policy': policy, 'qualification_status': 'not_evaluated',
        'camera': 'cadrage commun seulement si la superposition est autorisée',
        'variants': [left, right],
    }


def comparison_from_project(root, identifier, index_a, index_b, with_views=True):
    from . import projects
    root, _project = projects.load(root)
    directory = _study_dir(root, identifier)
    study = _load_stored(directory)
    study, _ = _refresh_interrupted(directory, study)
    summary = public_summary(root, study, directory)
    compared = compare_summary(summary, index_a, index_b)
    compared['views'] = None
    if with_views and compared['superposition_allowed']:
        compared['views'] = [variant_view(root, identifier, index_a), variant_view(root, identifier, index_b)]
    return compared


def _result_folder(directory, study, variant):
    if variant['status'] != 'completed' or not variant.get('attempts'):
        raise InputError('Variante sans calcul terminé')
    result_dir, payload = _verified_attempt(directory, study, variant)
    if study['mode'] == 'run':
        return result_dir
    if payload.get('execution_status') != 'completed' or not payload.get('runs'):
        raise InputError('Étude inachevée')
    last = payload['runs'][-1]
    if last.get('execution_status') != 'completed':
        raise InputError('Dernier niveau incomplet')
    return result_dir/last['directory']


def variant_view(root, identifier, index):
    directory = _study_dir(root, identifier)
    study = _load_stored(directory)
    variant = next((item for item in study['variants'] if item['index'] == index), None)
    if variant is None:
        raise InputError('Variante absente')
    payload = result_payload(_result_folder(directory, study, variant))
    return {**payload, 'variant_index': index, 'thickness_mm': variant['thickness_mm'],
            'study_id': study['id'], 'study_mode': study['mode'], 'revision_id':study['revision_id'],
            'run_id':f"{study['id']}/variante-{index}/tentative-{len(variant['attempts'])}",
            'qualification_status': 'not_evaluated'}


def _csv_value(value):
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, float):
        return format(value, '.12g')
    return value


def _inside(path, root):
    resolved = Path(path).resolve()
    if not resolved.is_relative_to(Path(root).resolve()):
        raise InputError('Chemin hors du dossier')
    return resolved


def _package_capture(capture, study_id):
    if capture is None:
        return None
    if not isinstance(capture, dict):
        raise InputError('Capture illisible')
    field = capture.get('field')
    if field not in ('stress', 'yield', 'metal'):
        raise InputError('Champ de capture inconnu')
    amplification = capture.get('amplification')
    if isinstance(amplification, bool) or not isinstance(amplification, (int, float)) or not math.isfinite(amplification) or amplification < 0:
        raise InputError('Amplification de capture invalide')
    variants = capture.get('variants')
    if not isinstance(variants, list) or not variants:
        raise InputError('Capture sans variantes')
    rows = []
    for item in variants:
        if not isinstance(item, dict) or not isinstance(item.get('index'), int):
            raise InputError('Variante de capture illisible')
        rows.append({
            'index': item['index'],
            'thickness_mm': item.get('thickness_mm'),
            'max_displacement_mm': item.get('max_displacement_mm'),
            'min_uz_mm': item.get('min_uz_mm'),
            'max_uz_mm': item.get('max_uz_mm'),
            'max_von_mises_MPa': item.get('max_von_mises_MPa'),
        })
    return {
        'schema_version': 1, 'kind': 'VariantCapture', 'study_id': study_id,
        'camera': capture.get('camera'), 'field': field, 'range': capture.get('range'),
        'amplification': float(amplification), 'local_scale': bool(capture.get('local_scale')),
        'variants': rows,
        'note': 'Cette capture décrit un affichage. Elle ne prouve ni la convergence ni la qualification physique.',
    }


def _copy_tree(source, dest, root):
    source, dest = _inside(source, root), Path(dest)
    if source.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        return
    for path in sorted(item for item in source.rglob('*') if item.is_file()):
        _inside(path, root)
        target = dest / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)


def _convergence_text(value):
    if not isinstance(value, dict):
        return None
    passed = value.get('passed')
    change = value.get('characteristic_relative_change')
    field = value.get('field_relative_change')
    parts = ['atteinte' if passed is True else 'non atteinte' if passed is False else 'non renseignée']
    if isinstance(change, (int, float)) and math.isfinite(change):
        parts.append(f'déplacement {change:.6g}')
    if isinstance(field, (int, float)) and math.isfinite(field):
        parts.append(f'champ {field:.6g}')
    return ' · '.join(parts)


def _report_rows(summary):
    columns = [
        ('index', '#'), ('thickness_mm', 't (mm)'), ('status', 'Exécution'), ('reason', 'Raison'),
        ('missing_reason', 'Absence'), ('mass_kg', 'Masse (kg)'), ('reference_weight_N', 'Poids de référence (N)'),
        ('max_displacement_mm', 'U max (mm)'), ('min_uz_mm', 'uz min (mm, signé)'), ('max_uz_mm', 'uz max (mm, signé)'),
        ('max_von_mises_MPa', 'σVM max (MPa)'), ('stress_method', 'Méthode de contrainte'),
        ('yield_status', 'Limite matière'), ('yield_ratio', 'σ/fy'), ('yield_reason', 'Lecture de fy'),
        ('numerical_status', 'État numérique'), ('convergence_text', 'Convergence'),
        ('balance_passed', 'Équilibre'), ('balance_force_relative', 'Résidu forces'),
        ('balance_moment_relative', 'Résidu moments'), ('solver_seconds', 'Temps solveur (s)'), ('attempts', 'Tentatives'), ('name', 'Nom'),
    ]
    rows = []
    for row in summary['variants']:
        copied = dict(row)
        copied['convergence_text'] = _convergence_text(row.get('convergence'))
        rows.append(copied)
    return columns, rows


def export_from_project(root, identifier, destination, contents='light', capture=None):
    from . import projects
    if contents not in ('light', 'complete'):
        raise InputError('Contenu d’export : light ou complete')
    root, _project = projects.load(root)
    directory = _study_dir(root, identifier)
    study = _load_stored(directory)
    summary = public_summary(root, study, directory)
    dest = Path(destination).resolve()
    if dest.exists():
        raise InputError('Le dossier d’export existe déjà')
    if dest.is_relative_to(Path(root).resolve()):
        raise InputError('Exporter hors du dossier de projet')
    picture = _package_capture(capture, summary['id'])
    geometry_before = file_digest(directory/'inputs'/'geometry.wkt')
    dest.mkdir(parents=True)
    shutil.copyfile(directory/'inputs'/'geometry.wkt', dest/'geometry.wkt')
    shutil.copyfile(directory/'inputs'/'base-case.json', dest/'base-case.json')
    (dest/'cases').mkdir()
    for variant in study['variants']:
        source = directory/'inputs'/variant['case']
        shutil.copyfile(source, dest/'cases'/Path(variant['case']).name)
    if contents == 'complete':
        for variant in study['variants']:
            for attempt in variant.get('attempts') or []:
                origin = directory/attempt['directory']/'result'
                if origin.is_dir():
                    _copy_tree(origin, dest/'results'/f'{variant["index"]:02d}'/'attempt'/str(attempt['number']), directory)
    stored = json_copy(study)
    stored['inputs'] = {**study['inputs'], 'geometry': 'geometry.wkt', 'base_case': 'base-case.json'}
    for variant, copied in zip(study['variants'], stored['variants']):
        copied['case'] = f'cases/{Path(variant["case"]).name}'
    write_json(dest/'study.json', stored)
    write_json(dest/'variant-study.json', summary)
    columns, rows = _report_rows(summary)
    with (dest/'variants.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=[key for key, _title in columns], extrasaction='ignore', quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _csv_value(row.get(key)) for key, _title in columns})
    def cell(value):
        if value is None or value == '':
            return 'absent'
        return html.escape(str(value))
    header = ''.join(f'<th>{html.escape(title)}</th>' for _key, title in columns)
    body = ''.join(
        '<tr>' + ''.join(f'<td>{cell(row.get(key))}</td>' for key, _title in columns) + '</tr>' for row in rows)
    notes = ''.join(f'<li>{html.escape(text)}</li>' for text in summary['limitations'])
    if picture is not None:
        write_json(dest/'capture.json', picture)
    capture_html = ''
    if picture is not None:
        capture_html = (
            '<h2>Affichage enregistré</h2><p class="note">' + html.escape(picture['note']) + '</p><pre>'
            + html.escape(json_text(picture)) + '</pre>')
    (dest/'report.html').write_text(f'''<!doctype html><html lang="fr"><meta charset="utf-8"><title>Comparaison d’épaisseurs</title>
<style>body{{font:16px system-ui;max-width:1100px;margin:32px auto;padding:0 20px;color:#243044}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #d5d8df;padding:8px;text-align:left;vertical-align:top}} .note{{background:#f7f4ee;padding:12px}}</style>
<h1>Lot d’épaisseurs {html.escape(summary["id"])}</h1>
<p>{html.escape(summary['name'])} · révision {html.escape(summary['revision_id'])}</p>
<p class="note">Calculs élastiques linéaires expérimentaux. Exécution : {html.escape(str(summary["execution_status"]))} · lot complet : {html.escape(str(summary["batch_complete"]))} · contenu : {html.escape(contents)} · qualification physique : non évaluée. « absent » n’est pas un zéro. uz est signé.</p>
<p>Solveur {html.escape(summary["solver"])} · mode {html.escape(summary["mode"])} · géométrie {html.escape(summary["geometry_sha256"])}</p>
<p>Coût maximal annoncé : {html.escape(str(summary["estimate"]))}</p>
<table><tr>{header}</tr>{body}</table>
<ul>{notes}</ul>{capture_html}<h2>Contexte figé</h2><pre>{html.escape(json_text(summary["context"]))}</pre></html>''', encoding='utf-8')
    write_json(dest/'package.json', {
        'schema_version': 1, 'kind': 'VariantStudyPackage', 'contents': contents, 'study_id': summary['id'],
        'qualification_status': 'not_evaluated',
        'note': 'Dossier autonome. Les empreintes du manifeste priment sur le projet d’origine.',
    })
    if file_digest(dest/'geometry.wkt') != geometry_before:
        raise InputError('La géométrie exportée a changé')
    manifest(dest)
    return {'directory': str(dest), 'files': sorted(path.name for path in dest.iterdir() if path.is_file()),
            'contents': contents, 'batch_complete': summary['batch_complete'], 'qualification_status': 'not_evaluated'}


def json_copy(value):
    return json.loads(json.dumps(value))


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


def read_package(folder):
    """Open an exported copy. The source project is not consulted."""
    folder = Path(folder).resolve()
    manifest_path = folder/'manifest.json'
    if not manifest_path.is_file():
        raise InputError('Manifeste absent')
    listed = read_json(manifest_path)
    files = listed.get('files') if isinstance(listed, dict) else None
    if not isinstance(files, dict) or not files:
        raise InputError('Manifeste illisible')
    seen = set()
    for relative, expected in files.items():
        if not isinstance(relative, str) or not isinstance(expected, str) or relative.startswith(('/', '\\')) or '..' in Path(relative).parts:
            raise InputError('Chemin de manifeste refusé')
        path = (folder/relative).resolve()
        if not path.is_relative_to(folder) or not path.is_file():
            raise InputError(f'Fichier absent ou hors dossier : {relative}')
        if file_digest(path) != expected:
            raise InputError(f'Empreinte incohérente : {relative}')
        seen.add(path)
    for path in folder.rglob('*'):
        if path.is_file() and path.resolve() != manifest_path.resolve() and path.resolve() not in seen:
            raise InputError('Fichier non annoncé par le manifeste')
    package = read_json(folder/'package.json')
    if package.get('schema_version') != 1 or package.get('kind') != 'VariantStudyPackage' or package.get('contents') not in ('light', 'complete'):
        raise InputError('Paquet d’étude non reconnu')
    study = read_json(folder/'study.json')
    if study.get('kind') != KIND or study.get('id') != package.get('study_id'):
        raise InputError('Étude du paquet incohérente')
    geometry = _inside(folder/'geometry.wkt', folder)
    if file_digest(geometry) != study['inputs']['geometry_sha256']:
        raise InputError('Géométrie du paquet modifiée')
    for variant in study['variants']:
        relative = variant.get('case')
        if not isinstance(relative, str) or '..' in Path(relative).parts:
            raise InputError('Cas hors du paquet')
        case_path = _inside(folder/relative, folder)
        if file_digest(case_path) != variant['case_sha256']:
            raise InputError('Cas substitué ou modifié')
        case, source = MechanicalCase.load(case_path)
        if not source.resolve().is_relative_to(folder):
            raise InputError('Source du cas hors du paquet')
        if case.thickness_mm != variant['thickness_mm'] or file_digest(source) != study['inputs']['geometry_sha256']:
            raise InputError('Cas d’une autre épaisseur ou d’une autre géométrie')
        if package['contents'] == 'complete':
            for attempt in variant.get('attempts') or []:
                if not attempt.get('result_sha256'):
                    continue
                result = folder/'results'/f'{variant["index"]:02d}'/'attempt'/str(attempt['number'])
                filename = 'run.json' if study['mode'] == 'run' else 'study.json'
                proof = result/filename
                if not proof.is_file() or file_digest(proof) != attempt['result_sha256']:
                    raise InputError('Résultat tronqué ou substitué')
                payload = read_json(proof)
                payload_case = payload.get('case') if isinstance(payload.get('case'), dict) else {}
                if payload_case.get('thickness_mm') != variant['thickness_mm']:
                    raise InputError('Résultat d’une autre épaisseur')
    summary = read_json(folder/'variant-study.json')
    return {'package': package, 'study_id': study['id'], 'contents': package['contents'],
            'name': summary.get('name'), 'identity': summary.get('identity'),
            'batch_complete': summary.get('batch_complete'), 'qualification_status': 'not_evaluated',
            'variants': summary.get('variants', [])}


def thickness_cases(root, identifier):
    """Return the frozen cases. Used by tests to prove that only thickness changes."""
    directory = _study_dir(root, identifier)
    study = _load_stored(directory)
    cases = []
    for variant in study['variants']:
        path = directory/'inputs'/variant['case']
        if file_digest(path) != variant['case_sha256']:
            raise InputError('Cas figé modifié')
        case, source = MechanicalCase.load(path)
        cases.append(case)
        if file_digest(source) != study['inputs']['geometry_sha256']:
            raise InputError('Géométrie figée modifiée')
    return cases


def assert_mass_scales(summary):
    """Geometric mass check for completed rows. Not a plate-deflection law."""
    rows = [row for row in summary['variants'] if row['status'] == 'completed' and row.get('mass_kg') and row.get('thickness_mm')]
    if len(rows) < 2:
        raise InputError('Deux masses calculées sont requises')
    reference = rows[0]
    for row in rows[1:]:
        expected = reference['mass_kg'] * row['thickness_mm'] / reference['thickness_mm']
        if not math.isclose(row['mass_kg'], expected, rel_tol=1e-9, abs_tol=1e-12):
            raise InputError('La masse n’est pas proportionnelle à l’épaisseur')
    return True
