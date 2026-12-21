"""Ordered construction recipe. Computed geometry is an artifact; the recipe says how to rebuild it.

An old project stays readable without a recipe. Adopting one does not rewrite existing revisions.
"""
from pathlib import Path
import copy
import re
import shutil
import tempfile
import uuid
from shapely.errors import ShapelyError
from shapely import wkt
from shapely.ops import unary_union
from shapely import affinity
from . import projects
from .corrections import transform_panel
from .patterns import cut_pattern
from .geometry import split_panels
from .mechanical_case import digest, file_digest, read_json, require_keys, schema_of, write_json, strict
from .model import FutureSchema, InputError, Settings
from .svg import read_svg, write_svg

SCHEMA = 1
KIND = 'PanelRecipe'
MAX_STEPS = 32
OPERATIONS = ('import', 'bridge', 'thicken', 'remove_hole', 'pattern', 'composition')


def _now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def _directory(root, identifier):
    if not isinstance(identifier, str) or not identifier.startswith('recipe-') or not re.fullmatch(r'[A-Za-z0-9]+', identifier[7:]):
        raise InputError('Identifiant de recette invalide')
    base = Path(root).resolve()
    directory = base/'recipes'/identifier
    if any(part.is_symlink() for part in (base/'recipes', directory)):
        raise InputError('Lien symbolique de recette refusé')
    directory = directory.resolve()
    if not directory.is_relative_to(Path(root).resolve()):
        raise InputError('Recette hors du projet')
    return directory


def _edges(steps):
    if not isinstance(steps, list) or not steps or len(steps) > MAX_STEPS:
        raise InputError('Une recette contient de 1 à 32 étapes')
    seen = set()
    for step in steps:
        if not isinstance(step, dict) or step.get('type') not in OPERATIONS or step.get('version') != 1:
            raise InputError('Étape de recette inconnue')
        if not isinstance(step.get('id'), str) or not re.fullmatch(r'[A-Za-z0-9_-]+', step['id']) or step['id'] in seen:
            raise InputError('Identité d’étape invalide ou dupliquée')
        dependencies = step.get('depends_on')
        if not isinstance(dependencies, list) or any(not isinstance(item, str) for item in dependencies):
            raise InputError('Dépendances illisibles')
        if step['id'] in dependencies or any(item not in seen for item in dependencies):
            raise InputError('Dépendance future, inconnue ou cyclique')
        if step['type'] == 'import' and dependencies:
            raise InputError('L’import n’a pas de dépendance')
        if step['type'] != 'import' and not dependencies:
            raise InputError('Une correction doit nommer son étape d’entrée')
        seen.add(step['id'])
    if steps[0]['type'] != 'import':
        raise InputError('La première étape est l’import de la source')


def _blank(step):
    step['status'] = 'pending'
    step['reason'] = None
    step['input_sha256'] = None
    step['output_sha256'] = None
    step['report'] = None


def _ancestor(steps, outputs, step):
    if not step['depends_on']:
        return None
    parent_id = step['depends_on'][-1]
    parent = next(item for item in steps if item['id'] == parent_id)
    if parent['status'] == 'failed' or parent['status'] == 'blocked':
        raise InputError(f'Étape précédente impossible : {parent.get("reason") or parent["status"]}')
    if parent['status'] == 'disabled':
        return _ancestor(steps, outputs, parent) if parent['depends_on'] else None
    return outputs[parent_id]


def _panels_from_source(source, settings):
    if source.suffix == '.json':
        data = read_json(source)
        if data.get('kind') != 'AnalyzedPanels' or data.get('schema_version') != 1 or len(data.get('panels_wkt', [])) != settings.panels:
            raise InputError('Source de panneaux analysés invalide')
        return [wkt.loads(item) for item in data['panels_wkt']]
    # Legacy recipes stored an SVG rather than the already analysed panels.
    geometry = read_svg(source, settings.width_mm, settings.panel_height_mm, settings.tolerance_mm)
    return split_panels(geometry, settings)


def _hash_panels(panels):
    return digest([panel.wkt for panel in panels])


def _evaluate(root, identifier):
    root = Path(root).resolve()
    directory = _directory(root, identifier)
    recipe = _definition(_load(directory, evaluated=False))
    definition_sha = digest(recipe)
    evaluations = directory/'evaluations'
    if evaluations.is_symlink():
        raise InputError('Lien symbolique d’aperçu refusé')
    evaluations.mkdir(exist_ok=True)
    # An interrupted computation only leaves a derived staging directory.
    staging = Path(tempfile.mkdtemp(prefix='.evaluating-', dir=evaluations))
    _edges(recipe['steps'])
    settings = strict(Settings, recipe['settings'])
    source = projects.local_file(directory, recipe['source']['path'])
    if file_digest(source) != recipe['source']['sha256']:
        raise InputError('Source immuable de la recette modifiée')
    outputs = {}
    imported = None
    for step in recipe['steps']:
        _blank(step)
        if not step['enabled']:
            step['status'] = 'disabled'
            step['reason'] = 'Étape désactivée : elle reste dans la liste et n’alimente pas ses dépendants'
            continue
        try:
            if step['type'] == 'import':
                panels = _panels_from_source(source, settings)
                imported = panels
            else:
                parent = _ancestor(recipe['steps'], outputs, step)
                panels = [wkt.loads(item) for item in (parent if parent is not None else [panel.wkt for panel in imported])]
                panel_index = step.get('panel')
                if type(panel_index) is not int or not 1 <= panel_index <= len(panels):
                    raise InputError('Panneau ciblé hors de la composition')
                if step['type'] == 'pattern':
                    panels[panel_index-1], step['report'] = cut_pattern(panels[panel_index-1], settings, step['parameters'])
                elif step['type'] == 'composition':
                    from .composition_recipe import generate_bamboo_composition
                    panels[panel_index-1], step['report'] = generate_bamboo_composition(settings, step['parameters'])
                else:
                    panels[panel_index-1] = transform_panel(panels[panel_index-1], settings, step['type'], step['parameters'])
            text = [panel.wkt for panel in panels]
            step['input_sha256'] = recipe['source']['sha256'] if step['type'] == 'import' else digest(parent if parent is not None else [panel.wkt for panel in imported])
            step['output_sha256'] = digest(text)
            step['status'] = 'ok'
            step['reason'] = None
            outputs[step['id']] = text
            folder = staging/'steps'/step['id']
            if folder.exists():
                shutil.rmtree(folder)
            folder.mkdir(parents=True)
            for index, item in enumerate(text, 1):
                (folder/f'panel-{index:02d}.wkt').write_text(item)
        except (InputError, OSError, ValueError, KeyError) as exc:
            step['status'] = 'blocked' if str(exc).startswith('Étape précédente') else 'failed'
            step['reason'] = str(exc)
    output = next((step for step in recipe['steps'] if step['id'] == recipe['output_step_id']), None)
    recipe['output_ready'] = bool(output and output['status'] == 'ok')
    if not recipe['output_ready']:
        recipe['output_sha256'] = None
        recipe['output_reason'] = 'La sortie désignée n’a pas de géométrie utilisable'
    else:
        recipe['output_reason'] = None
        recipe['output_sha256'] = output['output_sha256']
    write_json(staging/'evaluation.json', {'schema_version': 1, 'kind': 'RecipeEvaluation',
               'definition_sha256': definition_sha, 'recipe': recipe})
    target = evaluations/definition_sha
    if target.is_symlink():
        raise InputError('Lien symbolique d’aperçu refusé')
    if target.exists():
        previous = evaluations/('.replaced-'+uuid.uuid4().hex)
        target.rename(previous)
        staging.rename(target)
        shutil.rmtree(previous)
    else:
        staging.rename(target)
    return recipe


def _public(recipe, directory=None):
    public = {'schema_version': SCHEMA, 'kind': KIND, 'id': recipe['id'], 'output_step_id': recipe['output_step_id'],
            'output_ready': recipe.get('output_ready'), 'output_sha256': recipe.get('output_sha256'),
            'output_reason': recipe.get('output_reason'), 'source_sha256': recipe['source']['sha256'],
            'history_cursor': recipe['history_cursor'], 'history_length': len(recipe['history']),
            'steps': [{key: step.get(key) for key in ('id','type','version','parameters','units','panel','enabled','depends_on','status','reason','input_sha256','output_sha256','report')} for step in recipe['steps']],
            'limit': 'Une ancienne source importée sans paramètres ne reconstitue pas un historique qui n’a pas été enregistré.'}
    if directory is not None:
        note_path = Path(directory)/'recovery.json'
        if note_path.is_file():
            try:
                note = read_json(note_path)
                if isinstance(note, dict) and note.get('kind') == 'RecoveryNote' and isinstance(note.get('note'), str):
                    public['recovery'] = note['note']
            except (InputError, OSError, ValueError):
                pass
    return public


def public_summary(root):
    root, project = projects.load(root)
    identifier = project.get('recipe_id')
    if not identifier:
        return None
    directory = _directory(root, identifier)
    if not (directory/'recipe.json').is_file() and not (directory/'recipe.previous.json').is_file():
        return {'id': identifier, 'status': 'missing', 'reason': 'Fichier de recette absent'}
    try:
        loaded = _load(directory)
    except FutureSchema as exc:
        return {'id': identifier, 'status': 'future', 'reason': str(exc)}
    except (InputError, OSError, ValueError) as exc:
        return {'id': identifier, 'status': 'unreadable', 'reason': str(exc)}
    return _public(loaded, directory)


def _validate_recipe(recipe):
    if isinstance(recipe, dict) and type(recipe.get('schema_version')) is int and recipe['schema_version'] > SCHEMA:
        raise FutureSchema('Version de recette future conservée. Le fichier n’est pas remplacé par une copie plus ancienne.')
    schema_of(recipe, kind=KIND, version=SCHEMA)
    require_keys(recipe, ('id', 'source', 'settings', 'steps', 'output_step_id', 'history', 'history_cursor'))
    if not isinstance(recipe['id'], str) or not recipe['id'].startswith('recipe-'):
        raise InputError('Identifiant de recette invalide', code='schema')
    if (type(recipe['history_cursor']) is not int or not isinstance(recipe['history'], list)
            or not 0 <= recipe['history_cursor'] < len(recipe['history'])):
        raise InputError('Historique de recette illisible', code='schema')
    source = recipe['source']
    if not isinstance(source, dict) or not isinstance(source.get('path'), str) or not isinstance(source.get('sha256'), str):
        raise InputError('Source de recette illisible', code='schema')
    if not source['path'] or Path(source['path']).is_absolute() or '..' in Path(source['path']).parts:
        raise InputError('Chemin de recette refusé', code='schema')
    if not re.fullmatch(r'[a-f0-9]{64}', source['sha256']):
        raise InputError('Empreinte de recette illisible', code='schema')
    strict(Settings, recipe['settings'])
    _edges(recipe['steps'])
    for entry in recipe['history']:
        if not isinstance(entry, dict) or set(entry) != {'steps', 'output_step_id'}:
            raise InputError('Version d’historique de recette illisible', code='schema')
        _edges(entry['steps'])
        if entry['output_step_id'] not in {step['id'] for step in entry['steps']}:
            raise InputError('Sortie d’historique de recette absente', code='schema')
    if not isinstance(recipe['output_step_id'], str) or not recipe['output_step_id']:
        raise InputError('Sortie de recette illisible', code='schema')
    if recipe['output_step_id'] not in {step['id'] for step in recipe['steps']}:
        raise InputError('Sortie de recette absente', code='schema')
    for step in recipe['steps'] + [step for entry in recipe['history'] for step in entry['steps']]:
        if type(step.get('version')) is not int or type(step.get('enabled')) is not bool:
            raise InputError('Version ou activation d’étape illisible', code='schema')
        if not isinstance(step.get('parameters'), dict) or not isinstance(step.get('units'), str) or not step['units']:
            raise InputError('Paramètres ou unités d’étape illisibles', code='schema')
        if step.get('panel') is not None and type(step.get('panel')) is not int:
            raise InputError('Panneau d’étape illisible', code='schema')
    return recipe


def _definition(recipe):
    value = copy.deepcopy(recipe)
    value.pop('_recovery', None)
    for step in value['steps']:
        _blank(step)
    for entry in value['history']:
        for step in entry['steps']:
            _blank(step)
    value.update(output_ready=False, output_sha256=None, output_reason=None)
    return value


def _evaluation_directory(directory, recipe):
    folder = directory/'evaluations'/digest(_definition(recipe))
    if any(part.is_symlink() for part in (directory/'evaluations', folder)):
        raise InputError('Lien symbolique d’aperçu refusé')
    return folder


def _evaluation_panels(directory, recipe, step):
    folder = _evaluation_directory(directory, recipe)/'steps'/step['id']
    if folder.parent.is_symlink() or folder.is_symlink():
        raise InputError('Lien symbolique d’aperçu refusé')
    settings = strict(Settings, recipe['settings'])
    paths = [folder/f'panel-{index:02d}.wkt' for index in range(1, settings.panels+1)]
    if any(path.is_symlink() for path in paths):
        raise InputError('Lien symbolique de géométrie refusé')
    panels = [wkt.loads(path.read_text()) for path in paths]
    if _hash_panels(panels) != step['output_sha256']:
        raise InputError('Géométrie d’aperçu modifiée')
    return panels


def _with_evaluation(directory, definition):
    blank = _definition(definition)
    path = _evaluation_directory(directory, blank)/'evaluation.json'
    if not path.exists():
        # Legacy evaluated fields alone are not evidence of a current preview.
        return blank
    try:
        if path.is_symlink():
            raise InputError('Lien symbolique d’aperçu refusé')
        cache = read_json(path)
        schema_of(cache, kind='RecipeEvaluation', version=1)
        evaluated = _validate_recipe(cache['recipe'])
        if cache.get('definition_sha256') != digest(blank) or _definition(evaluated) != blank:
            raise InputError('Aperçu d’une autre recette')
        source = projects.local_file(directory, evaluated['source']['path'])
        if file_digest(source) != evaluated['source']['sha256']:
            raise InputError('Source de recette modifiée')
        for step in evaluated['steps']:
            if step.get('status') not in ('pending', 'ok', 'failed', 'blocked', 'disabled'):
                raise InputError('État d’aperçu illisible')
            if step.get('status') == 'ok':
                _evaluation_panels(directory, evaluated, step)
        output = next((step for step in evaluated['steps'] if step['id'] == evaluated['output_step_id']), None)
        ready = bool(output and output.get('status') == 'ok')
        if evaluated.get('output_ready') is not ready or evaluated.get('output_sha256') != (output['output_sha256'] if ready else None):
            raise InputError('Sortie d’aperçu incohérente')
        return evaluated
    except (InputError, OSError, ValueError, KeyError, TypeError, ShapelyError):
        blank['output_reason'] = 'Aperçu indisponible. Réévaluer la recette.'
        return blank


def _load(directory, *, evaluated=True):
    path = directory/'recipe.json'
    if path.is_symlink():
        raise InputError('Lien symbolique de recette refusé')
    if not path.is_file():
        raise InputError('Fichier de recette absent. La copie précédente reste conservée.')
    value = _validate_recipe(read_json(path))
    if value['id'] != directory.name:
        raise InputError('Identité de recette différente du dossier')
    return _with_evaluation(directory, value) if evaluated else value


def _save(directory, recipe, project=None, *, recovery=False):
    root = directory.parent.parent
    if project is None:
        root, project = projects.load(root)
    value = _definition(recipe)
    value['updated_utc'] = _now()
    _validate_recipe(value)
    source = projects.local_file(directory, value['source']['path'])
    if file_digest(source) != value['source']['sha256']:
        raise InputError('Source immuable de la recette modifiée')
    current = directory/'recipe.json'
    relative = str(current.relative_to(root))
    sidecars = {relative: value}
    if not recovery:
        previous = _load(directory, evaluated=False) if current.exists() else value
        sidecars[str((directory/'recipe.previous.json').relative_to(root))] = previous
    projects.save(root, project, sidecars=sidecars, recovery=recovery, force_revoke=recovery)


def recover(root):
    """Explicit, journalled restoration; opening a recipe never restores it."""
    from . import review_journal
    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        directory = _directory(root, project.get('recipe_id'))
        current = directory/'recipe.json'
        if current.is_symlink():
            raise InputError('Lien symbolique de recette refusé')
        if current.is_file():
            try:
                value = read_json(current)
            except (InputError, OSError, ValueError):
                value = None
            if isinstance(value, dict) and type(value.get('schema_version')) is int and value['schema_version'] > SCHEMA:
                raise FutureSchema('Version de recette future conservée. Aucun fichier remplacé.')
        previous = directory/'recipe.previous.json'
        if previous.is_symlink():
            raise InputError('Copie précédente liée refusée')
        value = _validate_recipe(read_json(previous))
        if value['id'] != directory.name:
            raise InputError('Copie précédente d’une autre recette')
        review_journal.validate_recovery_targets(root, {str(current.relative_to(root))})
        _save(directory, value, project, recovery=True)
        evaluate(root, value['id'])
        return projects.snapshot(root)


def evaluate(root, identifier):
    with projects.project_writer(root) as root:
        return _evaluate(root, identifier)


def _remember(recipe):
    snapshot = copy.deepcopy({'steps': recipe['steps'], 'output_step_id': recipe['output_step_id']})
    recipe['history'] = recipe['history'][:recipe['history_cursor']+1] + [snapshot]
    recipe['history_cursor'] = len(recipe['history'])-1


def adopt(root):
    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        revision, analyzed, _report = projects.active(root, project)
        identifier = 'recipe-'+uuid.uuid4().hex[:12]
        from .review_journal import _safe
        directory = _safe(root,'recipes/'+identifier)
        (directory/'source').mkdir(parents=True)
        settings = project['settings']
        # Preserve the actual analysed geometry, including DXF/raster conversion,
        # clipping, gaps and curve tolerance. Never reinterpret a PNG as SVG.
        target = directory/'source'/'panels.json'
        write_json(target, {'schema_version': 1, 'kind': 'AnalyzedPanels',
                           'panels_wkt': [(analyzed/f'panel-{index:02d}.wkt').read_text()
                                          for index in range(1, settings['panels']+1)]})
        step = {'id':'step-import','type':'import','version':1,'parameters':{},'units':'mm','panel':None,'enabled':True,
                'depends_on':[],'status':'pending','reason':None,'input_sha256':None,'output_sha256':None}
        recipe = {'schema_version':SCHEMA,'kind':KIND,'id':identifier,'created_utc':_now(),'updated_utc':_now(),
                  'source':{'path':str(target.relative_to(directory)),'suffix':'.json','sha256':file_digest(target),
                            'adopted_from':project['source']['sha256'], 'revision_id': revision['id']},
                  'settings':settings,'steps':[step],'output_step_id':step['id'],'output_ready':False,'output_sha256':None,
                  'output_reason':None,'history':[],'history_cursor':-1}
        _remember(recipe)
        project['recipe_id'] = identifier
        _save(directory, recipe, project)
        evaluate(root, identifier)
        return projects.snapshot(root)


def _recipe_for_update(root):
    root, project = projects.load(root)
    identifier = project.get('recipe_id')
    if not identifier:
        raise InputError('Aucune recette adoptée')
    directory = _directory(root, identifier)
    return root, project, directory, _load(directory)


def _check_parameters(step_type, parameters, settings):
    """Reject an ill-formed draft before the stored recipe changes."""
    if not isinstance(parameters, dict):
        raise InputError('Paramètres d’étape illisibles')
    if step_type == 'pattern':
        from .patterns import normalize
        normalize(parameters, settings)
        return
    if step_type == 'composition':
        from .composition_recipe import validate_composition
        validate_composition(parameters, settings)
        return
    from .corrections import position
    from .mechanical_case import number
    span = min(settings.panel_width_mm, settings.panel_height_mm)
    if step_type == 'bridge':
        start, end = position(parameters.get('start'), settings), position(parameters.get('end'), settings)
        if start == end:
            raise InputError('Deux points distincts sont nécessaires')
        number(parameters.get('width_mm'), 'largeur de pont', .01, span / 4)
    elif step_type == 'thicken':
        position(parameters.get('center'), settings)
        radius = number(parameters.get('radius_mm'), 'rayon', .01, span / 4)
        number(parameters.get('amount_mm'), 'épaississement dans le plan', .01, radius / 2)
    elif step_type == 'remove_hole':
        position(parameters.get('center'), settings)
    else:
        raise InputError('Opération de recette non prise en charge')


def _insert_after(recipe, parent, step):
    """Ordered list: the following step reads the inserted one, and the designated output stays put."""
    position = recipe['steps'].index(parent) + 1
    following = recipe['steps'][position] if position < len(recipe['steps']) else None
    recipe['steps'].insert(position, step)
    if following is not None:
        following['depends_on'] = [step['id'] if item == parent['id'] else item for item in following['depends_on']]
    else:
        recipe['output_step_id'] = step['id']
    _edges(recipe['steps'])


def add_step(root, operation, panel, parameters, after_id=None):
    with projects.project_writer(root) as root:
        root, project, directory, recipe = _recipe_for_update(root)
        if operation not in ('bridge','thicken','remove_hole','pattern','composition'):
            raise InputError('Opération de recette non prise en charge')
        if len(recipe['steps']) >= MAX_STEPS:
            raise InputError('Nombre maximum d’étapes atteint')
        settings = strict(Settings, recipe['settings'])
        _check_parameters(operation, parameters, settings)
        parent = recipe['steps'][-1] if after_id is None else next((step for step in recipe['steps'] if step['id']==after_id), None)
        if parent is None:
            raise InputError('Étape d’insertion introuvable')
        step = {'id':'step-'+uuid.uuid4().hex[:10],'type':operation,'version':1,'parameters':copy.deepcopy(parameters),'units':'mm',
                'panel':panel,'enabled':True,'depends_on':[parent['id']],'status':'pending','reason':None,
                'input_sha256':None,'output_sha256':None,'report':None}
        _insert_after(recipe, parent, step)
        _remember(recipe)
        _save(directory, recipe)
        evaluate(root, recipe['id'])
        return projects.snapshot(root)


def duplicate_step(root, step_id):
    """Copy one step after itself. The project geometry is not applied."""
    with projects.project_writer(root) as root:
        root, project, directory, recipe = _recipe_for_update(root)
        source = next((item for item in recipe['steps'] if item['id']==step_id), None)
        if source is None:
            raise InputError('Étape introuvable')
        if source['type'] == 'import':
            raise InputError('L’import de la source n’est pas dupliqué')
        if len(recipe['steps']) >= MAX_STEPS:
            raise InputError('Nombre maximum d’étapes atteint')
        step = {'id':'step-'+uuid.uuid4().hex[:10],'type':source['type'],'version':1,
                'parameters':copy.deepcopy(source['parameters']),'units':source.get('units','mm'),
                'panel':source['panel'],'enabled':True,'depends_on':[source['id']],'status':'pending','reason':None,
                'input_sha256':None,'output_sha256':None,'report':None}
        _insert_after(recipe, source, step)
        _remember(recipe)
        _save(directory, recipe)
        evaluate(root, recipe['id'])
        return projects.snapshot(root)


def update_step(root, step_id, parameters=None, enabled=None):
    with projects.project_writer(root) as root:
        root, project, directory, recipe = _recipe_for_update(root)
        step = next((item for item in recipe['steps'] if item['id']==step_id), None)
        if step is None:
            raise InputError('Étape introuvable')
        if parameters is not None:
            if step['type'] == 'import':
                raise InputError('L’import conserve la source adoptée ; ses paramètres d’origine ne sont pas reconstitués')
            before = copy.deepcopy(step['parameters'])
            _check_parameters(step['type'], parameters, strict(Settings, recipe['settings']))
            if before == parameters and enabled is None:
                return projects.snapshot(root)
            if before != parameters:
                step['parameters'] = copy.deepcopy(parameters)
        if enabled is not None:
            if type(enabled) is not bool:
                raise InputError('Activation booléenne requise')
            if step['type'] == 'import' and not enabled:
                raise InputError('L’import de la source reste actif')
            step['enabled'] = enabled
        _remember(recipe)
        _save(directory, recipe)
        evaluate(root, recipe['id'])
        return projects.snapshot(root)


def select_preview(root, step_id):
    """Read one step. This does not change the designated output."""
    root, project = projects.load(root)
    recipe = _load(_directory(root, project['recipe_id']))
    before = recipe['output_step_id']
    step = next((item for item in recipe['steps'] if item['id']==step_id), None)
    if step is None or step.get('status') != 'ok':
        raise InputError('Cette étape n’a pas de géométrie à prévisualiser')
    directory = _directory(root, recipe['id'])
    settings = strict(Settings, recipe['settings'])
    panels = _evaluation_panels(directory, recipe, step)
    pieces = [affinity.translate(panel, xoff=(index)*(settings.panel_width_mm+settings.gap_mm)) for index, panel in enumerate(panels)]
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        svg = write_svg(Path(tmp)/'preview.svg', unary_union(pieces), settings.width_mm, settings.panel_height_mm)
    if _load(directory)['output_step_id'] != before:
        raise InputError('La prévisualisation a modifié la sortie exportée')
    return {'purpose':'recipe_preview_not_exported','step_id':step_id,'output_step_id':before,'preview_svg':svg,'changed_output':False}


def designate_output(root, step_id):
    with projects.project_writer(root) as root:
        root, project, directory, recipe = _recipe_for_update(root)
        step = next((item for item in recipe['steps'] if item['id']==step_id), None)
        if step is None or step.get('status') != 'ok':
            raise InputError('Seule une étape évaluée peut devenir la sortie')
        recipe['output_step_id'] = step_id
        _remember(recipe)
        _save(directory, recipe)
        evaluate(root, recipe['id'])
        return projects.snapshot(root)


def undo(root, direction):
    with projects.project_writer(root) as root:
        root, project, directory, recipe = _recipe_for_update(root)
        if direction not in (-1, 1):
            raise InputError('Direction de recette invalide')
        target = recipe['history_cursor']+direction
        if not 0 <= target < len(recipe['history']):
            raise InputError('Aucune version de recette dans cette direction')
        chosen = recipe['history'][target]
        recipe['steps'] = copy.deepcopy(chosen['steps'])
        recipe['output_step_id'] = chosen['output_step_id']
        recipe['history_cursor'] = target
        _save(directory, recipe)
        evaluate(root, recipe['id'])
        return projects.snapshot(root)


def apply_output(root, *, panel=None, preserved_zones=None):
    """Only the designated, successfully evaluated output becomes the project geometry."""
    with projects.project_writer(root) as root:
        root, project, directory, recipe = _recipe_for_update(root)
        for key in ('panel_width_mm', 'panel_height_mm', 'panels', 'gap_mm', 'tolerance_mm'):
            if project['settings'][key] != recipe['settings'][key]:
                raise InputError('Dimensions ou discrétisation différentes de la recette : rétablir ses réglages ou adopter une nouvelle recette après analyse')
        from .corrections import drawing_guard
        guard = drawing_guard(root, project, panel, preserved_zones)
        recipe = evaluate(root, recipe['id'])
        if not recipe.get('output_ready'):
            raise InputError(recipe.get('output_reason') or 'Sortie de recette indisponible')
        step = next(item for item in recipe['steps'] if item['id']==recipe['output_step_id'])
        settings = strict(Settings, recipe['settings'])
        panels = _evaluation_panels(directory, recipe, step)
        if digest([item.wkt for item in panels]) != step['output_sha256']:
            raise InputError('Géométrie de sortie modifiée')
        if guard is not None:
            # Recipe steps know nothing of protected zones: its output is compared with the current drawing.
            guard(panels[panel-1], 'recipe')
        definition = {'schema_version':1,'kind':'RecipeDefinition','recipe_id':recipe['id'],
                      'output_step_id':step['id'],'geometry_sha256':step['output_sha256'],
                      'steps':copy.deepcopy(recipe['steps'])}
        from .review_journal import _safe
        definitions = _safe(root,str((directory/'definitions').relative_to(root)))
        definitions.mkdir(exist_ok=True)
        definition_path = _safe(root,str((definitions/f'{digest(definition)}.json').relative_to(root)))
        if definition_path.exists():
            if read_json(definition_path) != definition:
                raise InputError('Définition appliquée modifiée')
        else:
            write_json(definition_path, definition)
        pieces = [affinity.translate(panel, xoff=index*(settings.panel_width_mm+settings.gap_mm)) for index, panel in enumerate(panels)]
        identifier = 'recipe-output-'+uuid.uuid4().hex[:10]
        source = _safe(root,'sources/'+identifier+'.svg')
        write_svg(source, unary_union(pieces), settings.width_mm, settings.panel_height_mm)
        versions = project.setdefault('source_versions', [project['source']])
        cursor = project.get('source_cursor', len(versions)-1)
        version = {'path':str(source.relative_to(root)),'original_name':project['source']['original_name'],
                   'sha256':file_digest(source),'recipe_id':recipe['id'],'recipe_sha256':digest(definition['steps']),
                   'recipe_definition':str(definition_path.relative_to(root)),
                   'geometry_sha256':step['output_sha256']}
        project['source_versions'] = versions[:cursor+1]+[version]
        project['source_cursor'] = len(project['source_versions'])-1
        project['source'] = version
        project['dirty'] = True
        projects.save(root, project)
        snapshot = projects.analyze_project(root)
        revision = next(item for item in snapshot['project']['revisions'] if item['id']==snapshot['project']['active_revision'])
        revision['recipe_id'] = recipe['id']
        revision['recipe_sha256'] = version['recipe_sha256']
        revision['recipe_definition'] = version['recipe_definition']
        revision['geometry_sha256'] = step['output_sha256']
        projects.save(root, snapshot['project'])
        return projects.snapshot(root)
