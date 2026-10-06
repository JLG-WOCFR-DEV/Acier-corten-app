"""Local versioned projects. Revisions and calculations are immutable directories."""
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
import base64
import fcntl
import io
import shutil
import threading
import uuid
from .cli import process
from .mechanical_case import (MechanicalCase, Material, Loads, MeshSettings, Resources,
                              read_json, write_json, file_digest, digest, strict, number,
                              copy_atomic, schema_of, require_keys, case_identity, validate_aster_postprocessing)
from .mechanical import run_case, run_study, manifest
from .model import Settings, InputError, FutureSchema

_writers = threading.local()


@contextmanager
def project_writer(root):
    """One writer per project. A lock already held by this thread on the same root is reused."""
    root = Path(root).resolve()
    held = getattr(_writers, 'held', None)
    if held is None:
        held = set()
        _writers.held = held
    if root in held:
        yield root
        return
    if not root.is_dir():
        raise InputError('Dossier de projet introuvable')
    handle = open(root/'.writer.lock', 'a+')
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise InputError('Une écriture est déjà en cours sur ce projet') from None
    held.add(root)
    try:
        yield root
    finally:
        held.discard(root)
        fcntl.flock(handle, fcntl.LOCK_UN)
        handle.close()


def stamp():
    return datetime.now(timezone.utc).isoformat()


def _validate_project(root, project):
    schema_of(project, kind='AcierCortenProject', version=1)
    require_keys(project, ('name', 'source', 'settings', 'raster', 'mechanical', 'revisions', 'history', 'active_revision', 'dirty'))
    if not isinstance(project['name'], str) or not project['name'].strip():
        raise InputError('Nom de projet requis', code='schema')
    if type(project['dirty']) is not bool:
        raise InputError('dirty : booléen requis', code='schema')
    if project['active_revision'] is not None and not isinstance(project['active_revision'], str):
        raise InputError('Révision active illisible', code='schema')
    source = project['source']
    if not isinstance(source, dict):
        raise InputError('Source illisible', code='schema')
    require_keys(source, ('path', 'sha256', 'original_name'))
    if not isinstance(source['path'], str) or not source['path'] or Path(source['path']).is_absolute() or '..' in Path(source['path']).parts:
        raise InputError('Chemin de source refusé', code='schema')
    if not isinstance(source['sha256'], str) or len(source['sha256']) != 64 or any(character not in '0123456789abcdef' for character in source['sha256']):
        raise InputError('Empreinte de source requise', code='schema')
    if not isinstance(source['original_name'], str) or not source['original_name'] or '/' in source['original_name'] or '\\' in source['original_name']:
        raise InputError('Nom de source requis', code='schema')
    origin = source.get('catalog')
    if origin is not None:
        if (not isinstance(origin, dict) or not isinstance(origin.get('id'), str) or not origin['id']
                or type(origin.get('version')) is not int or origin['version'] < 1
                or origin.get('sourceSha256') != source['sha256']
                or origin.get('polarity') != 'filled_is_metal'
                or not isinstance(origin.get('provenance'), dict)
                or any(not isinstance(origin['provenance'].get(k), str) or not origin['provenance'][k].strip()
                       for k in ('kind', 'reference'))):
            raise InputError('Provenance du catalogue incohérente avec la source', code='schema')
    strict(Settings, project['settings'])
    raster = project['raster']
    if not isinstance(raster, dict) or type(raster.get('threshold')) is not int or not 1 <= raster['threshold'] <= 254 or type(raster.get('invert')) is not bool:
        raise InputError('Réglages image invalides', code='schema')
    mechanical = project['mechanical']
    if not isinstance(mechanical, dict) or mechanical.get('support') not in ('clamped_bottom', 'clamped_perimeter', 'simply_supported_perimeter'):
        raise InputError('Appui non pris en charge', code='schema')
    validate_aster_postprocessing(mechanical.get('aster_postprocessing', 'auto'))
    for key, kind in (('loads', Loads), ('material', Material), ('mesh', MeshSettings), ('resources', Resources)):
        if key not in mechanical:
            raise InputError(f'Paramètre mécanique absent : {key}', code='schema')
        strict(kind, mechanical[key])
    if not isinstance(project['revisions'], list) or any(not isinstance(item, dict) or not isinstance(item.get('id'), str) for item in project['revisions']):
        raise InputError('Révisions illisibles', code='schema')
    if not isinstance(project['history'], list) or any(not isinstance(item, dict) for item in project['history']):
        raise InputError('Historique illisible', code='schema')
    file = local_file(root, source['path'])
    if not file.is_file() or file_digest(file) != source['sha256']:
        raise InputError('Source du projet modifiée : réimporter comme nouvelle variante')
    return project


def _read_state(root, path):
    path = Path(path)
    if not path.is_file():
        return 'missing', 'fichier absent'
    try:
        data = read_json(path)
    except InputError as exc:
        return 'invalid', str(exc)
    except (OSError, ValueError) as exc:
        return 'unreadable', str(exc)
    if isinstance(data, dict) and type(data.get('schema_version')) is int and data['schema_version'] > 1:
        return 'future', data
    try:
        _validate_project(root, data)
    except FutureSchema:
        return 'future', data
    except (InputError, OSError, ValueError, KeyError, TypeError) as exc:
        return 'invalid', str(exc)
    return 'ok', data


def save(root, project):
    with project_writer(root) as root:
        project['updated_utc']=stamp()
        state, _payload = _read_state(root, root/'project.json')
        if state == 'future':
            raise FutureSchema('Version de projet future conservée. Elle n’est pas remplacée.')
        if state == 'ok':
            copy_atomic(root/'project.json', root/'project.previous.json')
        temporary=root/'project.pending.json'
        write_json(temporary, project)
        pending_state, pending = _read_state(root, temporary)
        if pending_state != 'ok':
            temporary.unlink(missing_ok=True)
            raise InputError(f'Écriture refusée : {pending}', code='schema')
        temporary.replace(root/'project.json')


def local_file(root, relative):
    path=(root/relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise InputError('Fichier hors du projet')
    return path


def load(root):
    root=Path(root).resolve()
    state, payload = _read_state(root, root/'project.json')
    if state == 'missing':
        raise InputError('Dossier de projet introuvable')
    if state == 'future':
        raise FutureSchema('Version de projet future conservée. Elle n’est pas remplacée par une copie plus ancienne.')
    if state == 'unreadable':
        raise InputError(f'project.json illisible ({payload}). Le dernier état cohérent n’est pas remplacé automatiquement. Reprise explicite : recover_project.', code='recovery')
    if state != 'ok':
        if isinstance(payload, str) and payload.startswith('Source du projet'):
            raise InputError(payload)
        raise InputError(f'Projet refusé : {payload}', code='schema')
    return root, payload


def _install_copy(root, source_path, reason):
    state, payload = _read_state(root, source_path)
    if state == 'future':
        raise FutureSchema('La copie proposée est une version future. Le projet ouvert n’est pas remplacé.')
    if state != 'ok':
        raise InputError(f'Copie refusée ({payload}). Le projet ouvert est conservé.')
    current, _current_payload = _read_state(root, root/'project.json')
    if current == 'future':
        raise FutureSchema('Version de projet future conservée. Elle n’est pas remplacée par une copie plus ancienne.')
    if current == 'ok':
        copy_atomic(root/'project.json', root/'project.previous.json')
    copy_atomic(source_path, root/'project.json')
    write_json(root/'recovery.json', {'schema_version': 1, 'kind': 'RecoveryNote', 'file': 'project.json', 'note': reason, 'utc': stamp()})
    if Path(source_path).name == 'project.pending.json':
        Path(source_path).unlink(missing_ok=True)


def recover_project(root):
    """Restore the last validated copy only when the live file cannot be read."""
    with project_writer(root) as root:
        state, payload = _read_state(root, root/'project.json')
        if state == 'future':
            raise FutureSchema('Version de projet future conservée. Elle n’est pas remplacée par une copie plus ancienne.')
        if state == 'ok':
            raise InputError('Le projet est lisible. Rien n’est restauré.')
        if state == 'invalid':
            raise InputError('Le fichier de projet est lisible mais refusé. Il n’est pas remplacé.')
        previous = root/'project.previous.json'
        if not previous.is_file():
            raise InputError(f'project.json illisible ({payload}). Aucune copie précédente.')
        _install_copy(root, previous, f'project.json illisible ({payload}). La copie précédente a été validée, puis restaurée.')
        return snapshot(root)


def resume_pending(root):
    """Install a complete pending write. A partial or future file stays aside."""
    with project_writer(root) as root:
        pending = root/'project.pending.json'
        if not pending.is_file():
            raise InputError('Aucune écriture en attente.')
        state, payload = _read_state(root, pending)
        if state == 'future':
            raise FutureSchema('L’écriture en attente est une version future. Le projet ouvert n’est pas remplacé.')
        if state != 'ok':
            raise InputError(f'Écriture en attente refusée ({payload}). Le projet ouvert est conservé.')
        _install_copy(root, pending, 'Écriture en attente validée, puis installée explicitement. L’état précédent reste dans project.previous.json.')
        return snapshot(root)


def pending_notice(root):
    path = Path(root)/'project.pending.json'
    if not path.is_file():
        return None
    state, _payload = _read_state(root, path)
    if state == 'ok':
        return 'Une écriture complète est en attente et n’a pas remplacé le projet. Reprise explicite : resume_pending_project.'
    if state == 'future':
        return 'Une écriture en attente est une version future. Elle n’a pas remplacé le projet.'
    return 'Une écriture en attente est illisible. Le projet ouvert est conservé.'


def new_project(folder, source, settings=None, *, catalog_origin=None):
    root=Path(folder).resolve();source=Path(source).resolve()
    if not source.is_file() or source.suffix.lower() not in ('.svg','.dxf','.png','.jpg','.jpeg'):
        raise InputError('Source SVG, DXF, PNG ou JPEG requise')
    config=strict(Settings,settings or {})
    if root.exists() and any(root.iterdir()):raise InputError('Choisir un nouveau dossier de projet vide')
    root.mkdir(parents=True,exist_ok=True);(root/'sources').mkdir()
    target=root/'sources'/('original'+source.suffix.lower());shutil.copyfile(source,target)
    project={'schema_version':1,'kind':'AcierCortenProject','name':source.stem,'created_utc':stamp(),
             'source':{'path':str(target.relative_to(root)),'original_name':source.name,'sha256':file_digest(target)},
             'settings':asdict(config),'raster':{'threshold':128,'invert':False},
             'mechanical':{'support':'clamped_perimeter','loads':asdict(Loads(1e-5)),
                           'material':asdict(Material(density_kg_m3=config.density_kg_m3)),'mesh':MeshSettings(size_mm=50).to_dict(),'resources':asdict(Resources())},
             'revisions':[],'history':[],'active_revision':None,'dirty':True}
    if catalog_origin is not None:
        project['source']['catalog'] = catalog_origin
    save(root,project);return snapshot(root)


def configure(root, settings, mechanical, raster):
    with project_writer(root) as root:
        return _configure(root, settings, mechanical, raster)


def _configure(root, settings, mechanical, raster):
    root,project=load(root);settings=asdict(strict(Settings,settings))
    for key,kind in [('loads',Loads),('material',Material),('mesh',MeshSettings),('resources',Resources)]:
        if key not in mechanical:raise InputError(f'Paramètre mécanique absent : {key}')
        strict(kind,mechanical[key])
    settings['density_kg_m3']=mechanical['material']['density_kg_m3']
    # Validates support and conventions with the same contract as the CLI.
    MechanicalCase('configuration','pending.svg',settings['panel_width_mm'],settings['panel_height_mm'],
                   settings['thickness_mm'],mechanical['support'],strict(Loads,mechanical['loads']),
                   aster_postprocessing=mechanical.get('aster_postprocessing','auto'))
    if type(raster.get('threshold')) is not int or not 1<=raster['threshold']<=254 or type(raster.get('invert')) is not bool:
        raise InputError('Réglages image invalides')
    project['dirty']=project['dirty'] or project['settings']!=settings or project['raster']!=raster
    project.update(settings=settings,mechanical=mechanical,raster=raster)
    save(root,project);return snapshot(root)


def analyze_project(root):
    with project_writer(root) as root:
        return _analyze_project(root)


def _analyze_project(root):
    root,project=load(root);identifier='revision-'+uuid.uuid4().hex[:12]
    target=root/'revisions'/identifier
    process(local_file(root,project['source']['path']),target,strict(Settings,project['settings']),
            threshold=project['raster']['threshold'],invert=project['raster']['invert'])
    from .cutting_workflow import apply_project_brief
    apply_project_brief(root, target, project)
    revision={'id':identifier,'directory':str(target.relative_to(root)),'created_utc':stamp(),
              'settings':project['settings'],'raster':project['raster'],'source_sha256':project['source']['sha256'],
              'report_sha256':file_digest(target/'report.json')}
    project['revisions'].append(revision);project['active_revision']=identifier;project['dirty']=False
    save(root,project);return snapshot(root)


def active(root,project):
    if project['dirty'] or not project['active_revision']:raise InputError('Analyser la version actuelle avant le calcul')
    revisions=[r for r in project['revisions'] if r['id']==project['active_revision']]
    if len(revisions)!=1:raise InputError('Révision active introuvable')
    revision=revisions[0];folder=local_file(root,revision['directory'])
    if file_digest(folder/'report.json')!=revision['report_sha256']:raise InputError('Rapport géométrique modifié')
    report=read_json(folder/'report.json')
    for relative,expected in report['artifacts'].items():
        if file_digest(local_file(folder,relative))!=expected:raise InputError('Artefact géométrique modifié')
    return revision,folder,report


def build_case(root, panel, thickness_mm=None):
    """Frozen case for one analyzed panel. An explicit thickness does not change the project."""
    root, project = load(root)
    revision, folder, report = active(root, project)
    if type(panel) is not int or not 1 <= panel <= len(report['panels']):
        raise InputError('Panneau invalide')
    if report['panels'][panel-1]['geometry_status'] == 'rejected':
        raise InputError('Géométrie rejetée, calcul impossible')
    source = folder/f'panel-{panel:02d}.wkt'
    settings = project['settings']
    mechanical = project['mechanical']
    thickness = settings['thickness_mm'] if thickness_mm is None else number(thickness_mm, 'thickness_mm', 1e-6)
    case = MechanicalCase(project['name']+f' — panneau {panel}', str(source), settings['panel_width_mm'], settings['panel_height_mm'],
                          thickness, mechanical['support'], strict(Loads, mechanical['loads']), strict(Material, mechanical['material']),
                          strict(MeshSettings, mechanical['mesh']), strict(Resources, mechanical['resources']), source_sha256=file_digest(source),
                          provenance='Projet local ; charges expérimentales saisies explicitement',
                          aster_postprocessing=mechanical.get('aster_postprocessing','auto'))
    return {'root':root, 'project':project, 'revision':revision, 'folder':folder, 'report':report,
            'case':case, 'source':source, 'settings':settings, 'mechanical':mechanical}


def calculate_project(root, panel, solver, study=True, emit=lambda data:None):
    with project_writer(root) as root:
        return _calculate_project(root, panel, solver, study, emit)


def _calculate_project(root, panel, solver, study, emit):
    built=build_case(root, panel)
    root, project, revision = built['root'], built['project'], built['revision']
    case = built['case']
    settings, m = built['settings'], built['mechanical']
    identifier='calculation-'+uuid.uuid4().hex[:12];job=root/'calculations'/identifier;job.mkdir(parents=True)
    write_json(job/'input-case.json',case.to_dict())
    record={'id':identifier,'directory':str(job.relative_to(root)),'revision':revision['id'],'panel':panel,
            'solver':solver,'study':bool(study),'created_utc':stamp(),'configuration_sha256':digest({'settings':settings,'mechanical':m}),
            'execution_status':'running'}
    project['history'].append(record);save(root,project)
    emit({'stage':'calculation','message':f'Calcul {solver}, panneau {panel} ; journaux dans {job}'})
    try:
        result=(run_study if study else run_case)(job/'input-case.json',solver,job/'result')
        record.update(execution_status=result['execution_status'],numerical_status=result['numerical_status'],qualification_status='not_evaluated')
    except KeyboardInterrupt:
        record.update(execution_status='cancelled',numerical_status='not_evaluated',reason='Annulation utilisateur')
    except (ValueError,OSError) as exc:
        record.update(execution_status='failed',numerical_status='not_evaluated',reason=str(exc))
    save(root,project);return snapshot(root)


def assert_result_binding(root, project, record, data, level=None):
    """A displayed result must be the recorded solver, case and panel geometry."""
    if record.get('solver') not in ('aster', 'calculix') or data.get('solver') != record.get('solver'):
        raise InputError('Résultat d’un autre solveur')
    if type(record.get('panel')) is not int or type(record.get('study')) is not bool:
        raise InputError('Identité de calcul illisible', code='schema')
    stored = read_json(local_file(root, record['directory'])/'input-case.json')
    if case_identity(stored) != case_identity(data.get('case')):
        raise InputError('Résultat d’un autre cas')
    expected = stored.get('source_sha256')
    if not isinstance(expected, str) or len(expected) != 64 or data.get('case', {}).get('source_sha256') != expected:
        raise InputError('Résultat d’une autre tentative')
    revision = next((item for item in project['revisions'] if item['id'] == record.get('revision')), None)
    if revision is None:
        raise InputError('Révision du calcul introuvable')
    panel = local_file(root, revision['directory'])/f'panel-{record["panel"]:02d}.wkt'
    if not panel.is_file() or file_digest(panel) != expected:
        raise InputError('Géométrie différente de la tentative')
    if level is not None:
        if level.get('solver') != record['solver'] or case_identity(level.get('case')) != case_identity(stored):
            raise InputError('Niveau d’un autre cas')
        if level.get('case', {}).get('source_sha256') != expected:
            raise InputError('Niveau d’une autre tentative')


def bound_result(root, project, run):
    from .mechanical_study import verified_json
    result = local_file(root, run['directory'])/'result'
    filename = 'study.json' if run['study'] else 'run.json'
    data = verified_json(result, filename)
    level = None
    if run['study'] and data.get('execution_status') == 'completed':
        attempts = data.get('runs')
        if not isinstance(attempts, list) or not attempts:
            raise InputError('Étude partielle : réussite sans tentative')
        last = attempts[-1]
        if last.get('execution_status') != 'completed' or not isinstance(last.get('results'), dict):
            raise InputError('Fichier partiel : réussite sans résultats')
        directory = last.get('directory')
        if not isinstance(directory, str) or directory.startswith(('/', '\\')) or '..' in Path(directory).parts:
            raise InputError('Tentative hors de l’étude')
        level = verified_json(local_file(result, directory), 'run.json')
    elif not run['study'] and data.get('execution_status') == 'completed' and not isinstance(data.get('results'), dict):
        raise InputError('Fichier partiel : réussite sans résultats')
    assert_result_binding(root, project, run, data, level)
    results = None
    if data.get('execution_status') == 'completed':
        results = data['runs'][-1]['results'] if run['study'] else data.get('results')
        if isinstance(results, dict) and 'min_uz_mm' in results and 'max_uz_mm' in results:
            from .mechanical_limits import limits_from_result
            results = {**results, 'model_assessment': limits_from_result(data['case'], results)}
    return data, results


def _present_run(root, project, run, configuration):
    shown = {**run, 'current': not project['dirty'] and run.get('revision') == project.get('active_revision') and run.get('configuration_sha256') == configuration,
             'results': None, 'report_path': '', 'data': None, 'read_error': None}
    try:
        if not isinstance(run, dict) or not isinstance(run.get('directory'), str):
            raise InputError('Calcul illisible', code='schema')
        folder = local_file(root, run['directory'])/'result'
        filename = 'study.json' if run.get('study') else 'run.json'
        shown['report_path'] = str(folder/'report.html')
        if not (folder/filename).is_file():
            return shown
        data, results = bound_result(root, project, run)
        shown['data'] = data
        shown['results'] = results
    except (InputError, OSError, ValueError, KeyError, TypeError) as exc:
        shown['results'] = None
        shown['data'] = None
        shown['read_error'] = str(exc)
        if run.get('execution_status') == 'completed':
            shown['execution_status'] = 'unreadable'
    return shown


def snapshot(root):
    root,project=load(root)
    from .settings_drafts import base_key, list_drafts as editing_drafts
    from .variant_study import list_summaries
    from .recipe import public_summary
    result={'path':str(root),'project':project,'panels':[],'runs':[],'variant_studies':list_summaries(root),'recipe':public_summary(root),
            'pending_save':pending_notice(root), 'settings_base_sha256':base_key(project),
            'settings_drafts':editing_drafts(root,project)}
    original=project.get('source_versions',[project['source']])[0]
    original_path=local_file(root,original['path'])
    if original_path.suffix.lower() in ('.png','.jpg','.jpeg'):
        from PIL import Image
        with Image.open(original_path) as picture:
            picture.thumbnail((800,800));buffer=io.BytesIO();picture.convert('RGB').save(buffer,format='PNG')
        result['original_image']='data:image/png;base64,'+base64.b64encode(buffer.getvalue()).decode()
    if project['active_revision']:
        revision=next(r for r in project['revisions'] if r['id']==project['active_revision'])
        folder=local_file(root,revision['directory']);report=read_json(folder/'report.json')
        for panel in report['panels']:
            index=panel['index'];preview=folder/f'panel-{index:02d}.svg'
            result['panels'].append({**panel,'preview_svg':preview.read_text(),'report_path':str(folder/'report.html')})
    configuration=digest({'settings':project['settings'],'mechanical':project['mechanical']})
    for run in reversed(project['history']):
        result['runs'].append(_present_run(root, project, run, configuration))
    return result


def export_review(root,destination):
    with project_writer(root) as root:
        return _export_review(root, destination)


def _export_review(root,destination):
    import tempfile
    from .review_package import inside, verified_files, dimensioned_overview, write_index, inspect_review
    from .report import write_html
    root,project=load(root);revision,folder,report=active(root,project)
    destination=Path(destination).resolve()
    if destination.exists():raise InputError('Le dossier exporté existe déjà')
    if destination.is_relative_to(root):raise InputError('Exporter dans un dossier distinct du projet')
    destination.parent.mkdir(parents=True,exist_ok=True)
    dest=Path(tempfile.mkdtemp(prefix=f'.{destination.name}.preparing-',dir=destination.parent))
    try:
        # Copy exactly the geometry artifacts already verified by active().
        for name,source in verified_files(folder,{'files':report['artifacts']}):
            target=inside(dest,name);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
        from shapely import wkt,affinity
        from shapely.ops import unary_union
        from .svg import write_svg
        settings=strict(Settings,project['settings'])
        pieces=[affinity.translate(wkt.loads((folder/f'panel-{p["index"]:02d}.wkt').read_text()),
                    xoff=(p['index']-1)*(settings.panel_width_mm+settings.gap_mm)) for p in report['panels']]
        write_svg(dest/'overview.svg',unary_union(pieces),settings.width_mm,settings.panel_height_mm)
        dimensioned_overview(dest,project['settings'])
        write_html(dest/'geometry-report.html',report,[(dest/f'panel-{p["index"]:02d}.svg').read_text() for p in report['panels']])
        shutil.copyfile(folder/'report.json',dest/'geometry-report.json')
        current=snapshot(root);refused=[];included=[]
        for run in current['runs']:
            if not run['current']:continue
            if run.get('read_error') or not run.get('data'):
                refused.append({'id':run['id'],'reason':run.get('read_error') or 'Aucun résultat enregistré lisible'})
                continue
            identifier=run['id']
            if not isinstance(identifier,str) or Path(identifier).name!=identifier or identifier in ('.','..'):
                raise InputError('Identifiant de calcul non exportable')
            result=local_file(root,run['directory'])/'result'
            tracked=verified_files(result,read_json(result/'manifest.json'))
            target=inside(dest,identifier);target.mkdir()
            for name,source in tracked:
                copy=inside(target,name);copy.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,copy)
            shutil.copyfile(result/'manifest.json',target/'manifest.json')
            included.append({'id':identifier,'panel':run['panel'],'solver':run['solver'],'study':run['study'],
                'execution_status':run['data']['execution_status'],'numerical_status':run['data'].get('numerical_status','not_evaluated'),
                'report':f'{identifier}/report.html' if (target/'report.html').is_file() else None})
        from .workshop_profile import load as load_workshop
        workshop=load_workshop(root)
        review={'schema_version':2,'kind':'AcierCortenReview','purpose':'review_only_not_approved_for_manufacturing',
            'refused_results':refused,'mechanical_runs':included,'mechanical':project['mechanical'],
            'project':project['name'],'revision':revision['id'],'settings':project['settings'],'material':project['mechanical']['material'],
            'quantity':len(report['panels']),'pieces':[{'panel':p['index'],'quantity':1,'thickness_mm':settings.thickness_mm,
                'width_mm':settings.panel_width_mm,'height_mm':settings.panel_height_mm,
                'mass_kg':p['metrics']['mass_kg'],'dxf':p.get('dxf_file'),'dxf_sha256':p.get('dxf_sha256'),
                'wkt_sha256':file_digest(dest/f'panel-{p["index"]:02d}.wkt'),'geometry_status':p['geometry_status']} for p in report['panels']],
            'source_sha256':project['source']['sha256'],'supplier_profile_confirmed':workshop['status']=='confirmed',
            'workshop_profile_sha256':workshop['etag'],'qualification_status':'not_evaluated'}
        write_json(dest/'review.json',review)
        write_json(dest/'workshop-profile.json',workshop['profile'])
        write_index(dest,review)
        (dest/'README.txt').write_text('DOSSIER DE REVUE — aucun accord de fabrication.\n'
            'Ouvrir index.html ; conserver tous les fichiers lors du déplacement.\n'
            'overview-dimensioned.svg : plan coté ; panel-XX.dxf : pièces séparées ; review.json : données et provenance.\n'
            'Seuls les résultats de la configuration enregistrée sont joints. Cadre et appuis communs non vérifiés.\n'
            'Le statut déclaré de chaque règle atelier figure dans index.html ; aucune qualification mécanique implicite.\n'
            'Vérifier : acier-corten review-inspect --package DOSSIER\n')
        manifest(dest);inspect_review(dest)
        if destination.exists():raise InputError('Le dossier exporté existe déjà')
        dest.rename(destination)
        return {'directory':str(destination),'index':str(destination/'index.html'),
                'files':sum(p.is_file() for p in destination.rglob('*')),'purpose':'dossier de revue'}
    except (InputError,OSError,ValueError,KeyError,TypeError) as exc:
        raise InputError(f'Export interrompu : {exc}. Copie de préparation conservée : {dest}') from exc
