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
import zipfile
from .cli import process
from .mechanical_case import (MechanicalCase, Material, Loads, MeshSettings, Resources,
                              read_json, write_json, file_digest, digest, strict, number)
from .mechanical import run_case, run_study, manifest
from .model import Settings, InputError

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


def save(root, project):
    with project_writer(root) as root:
        project['updated_utc']=stamp()
        temporary=root/'project.pending.json'
        write_json(temporary,project);temporary.replace(root/'project.json')


def local_file(root, relative):
    path=(root/relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise InputError('Fichier hors du projet')
    return path


def load(root):
    root=Path(root).resolve();project=read_json(root/'project.json')
    if project.get('schema_version')!=1 or project.get('kind')!='AcierCortenProject':
        raise InputError('Version de projet non prise en charge')
    source=local_file(root,project['source']['path'])
    if file_digest(source)!=project['source']['sha256']:
        raise InputError('Source du projet modifiée : réimporter comme nouvelle variante')
    return root,project


def new_project(folder, source, settings=None):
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
                           'material':asdict(Material(density_kg_m3=config.density_kg_m3)),'mesh':asdict(MeshSettings(size_mm=50)),'resources':asdict(Resources())},
             'revisions':[],'history':[],'active_revision':None,'dirty':True}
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
                   settings['thickness_mm'],mechanical['support'],strict(Loads,mechanical['loads']))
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
    result=process(local_file(root,project['source']['path']),target,strict(Settings,project['settings']),
                   threshold=project['raster']['threshold'],invert=project['raster']['invert'])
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
                          provenance='Projet local ; charges expérimentales saisies explicitement')
    return {'root':root, 'project':project, 'revision':revision, 'folder':folder, 'report':report,
            'case':case, 'source':source, 'settings':settings, 'mechanical':mechanical}


def calculate_project(root, panel, solver, study=True, emit=lambda data:None):
    with project_writer(root) as root:
        return _calculate_project(root, panel, solver, study, emit)


def _calculate_project(root, panel, solver, study, emit):
    built=build_case(root, panel)
    root, project, revision = built['root'], built['project'], built['revision']
    case, source = built['case'], built['source']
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


def snapshot(root):
    root,project=load(root)
    from .variant_study import list_summaries
    from .recipe import public_summary
    result={'path':str(root),'project':project,'panels':[],'runs':[],'variant_studies':list_summaries(root),'recipe':public_summary(root)}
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
        folder=local_file(root,run['directory'])/'result'
        filename='study.json' if run['study'] else 'run.json'
        data=read_json(folder/filename) if (folder/filename).exists() else None
        results=data['runs'][-1].get('results') if data and run['study'] and data['runs'] else data.get('results') if data else None
        if results and 'min_uz_mm' in results and 'max_uz_mm' in results:
            from .mechanical_limits import limits_from_result
            results={**results,'model_assessment':limits_from_result(data['case'],results)}
        result['runs'].append({**run,'current':not project['dirty'] and run['revision']==project['active_revision'] and run['configuration_sha256']==configuration,
            'results':results,'report_path':str(folder/'report.html'),'data':data})
    return result


def export_review(root,destination):
    with project_writer(root) as root:
        return _export_review(root, destination)


def _export_review(root,destination):
    root,project=load(root);revision,folder,report=active(root,project)
    dest=Path(destination).resolve()
    if dest.exists():raise InputError('Le dossier exporté existe déjà')
    if dest.is_relative_to(root):raise InputError('Exporter dans un dossier distinct du projet')
    dest.mkdir(parents=True)
    for panel in report['panels']:
        if panel.get('dxf_file'):shutil.copyfile(folder/panel['dxf_file'],dest/panel['dxf_file'])
        preview=f'panel-{panel["index"]:02d}.svg';shutil.copyfile(folder/preview,dest/preview)
    from shapely import wkt,affinity
    from shapely.ops import unary_union
    from .svg import write_svg
    settings=strict(Settings,project['settings'])
    pieces=[affinity.translate(wkt.loads((folder/f'panel-{p["index"]:02d}.wkt').read_text()),
                xoff=(p['index']-1)*(settings.panel_width_mm+settings.gap_mm)) for p in report['panels']]
    write_svg(dest/'overview.svg',unary_union(pieces),settings.width_mm,settings.panel_height_mm)
    shutil.copyfile(folder/'report.html',dest/'geometry-report.html')
    shutil.copyfile(folder/'report.json',dest/'geometry-report.json')
    current=snapshot(root)
    for run in current['runs']:
        if run['current'] and Path(run['report_path']).exists():
            shutil.copytree(Path(run['report_path']).parent,dest/run['id'])
    write_json(dest/'review.json',{'schema_version':1,'purpose':'review_only_not_approved_for_manufacturing',
        'project':project['name'],'revision':revision['id'],'settings':project['settings'],'material':project['mechanical']['material'],
        'quantity':len(report['panels']),'pieces':[{'panel':p['index'],'quantity':1,'thickness_mm':settings.thickness_mm,
            'mass_kg':p['metrics']['mass_kg'],'dxf':p.get('dxf_file'),'geometry_status':p['geometry_status']} for p in report['panels']],
        'source_sha256':project['source']['sha256'],'supplier_profile_confirmed':False,
        'qualification_status':'not_evaluated'})
    write_json(dest/'workshop-profile.json',{'schema_version':1,'name':'Atelier non renseigné','status':'provisional',
        'rules':[],'missing':['nuance matière','épaisseurs disponibles','convention DXF','règles de découpe','quantités finales']})
    (dest/'README.txt').write_text('DOSSIER DE REVUE — aucun accord de fabrication.\n'
        'overview.svg : composition ; panel-XX.dxf : pièces séparées ; review.json : matière expérimentale, épaisseur, quantité et masse.\n'
        'Les rapports mécaniques présents concernent uniquement la configuration enregistrée. Les appuis communs ne sont pas vérifiés.\n'
        'Le profil atelier est provisoire et vide ; les règles réelles doivent être obtenues auprès de l’atelier.\n')
    manifest(dest);return {'directory':str(dest),'files':len(list(dest.rglob('*'))),'purpose':'dossier de revue'}
