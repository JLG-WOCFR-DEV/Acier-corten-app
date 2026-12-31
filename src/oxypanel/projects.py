"""Local versioned projects. Revisions and calculations are immutable directories."""
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
import base64
import fcntl
import io
import re
import shutil
import threading
import uuid
from .cli import process
from .mechanical_case import (MechanicalCase, Material, Loads, MeshSettings, Resources, perforated_mesh, PERFORATED_MEMORY_MB,
                              read_json, write_json, file_digest, digest, strict, number,
                              copy_atomic as copy_atomic, schema_of, require_keys, case_identity, validate_aster_postprocessing, grade_yield)
from .mechanical import run_case, run_study, manifest
from .model import IMAGE_SUFFIXES, Settings, InputError, FutureSchema

_writers = threading.local()
MAX_SVG_PREVIEW_BYTES = 2 * 1024 * 1024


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
        raise InputError('Une écriture est déjà en cours sur ce projet', code='project_busy') from None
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
    from .workshop_delivery import validate as validate_transmissions
    validate_transmissions(project)
    from .workshop_exports import validate_records
    validate_records(project)
    from .frozen_pieces import validate_refs
    validate_refs(project)
    if 'dossier' in project:
        from .dossier_inputs import validate as validate_dossier
        validate_dossier(project['dossier'])
    from .cutting_review import validate_history
    validate_history(project)
    from .dossier_review import validate_history as validate_dossier_history
    validate_dossier_history(project)
    from .review_actions import validate as validate_review_actions
    validate_review_actions(project)
    if 'review_people' in project:
        from .review_people import validate as validate_review_people
        validate_review_people(project['review_people'])
    if 'supplier_responses' in project:
        from .supplier_response import validate as validate_responses
        validate_responses(project)
    if 'privacy' in project:
        from .privacy_record import validate as validate_privacy
        validate_privacy(project['privacy'])
    if 'coupons' in project:
        from .coupon_record import validate as validate_coupons
        validate_coupons(project)
    if 'coupon_photos' in project:
        from .coupon_photos import validate as validate_photos
        validate_photos(project)
    if 'supplier_quotes' in project:
        from .supplier_quotes import validate as validate_quotes
        validate_quotes(project)
    if 'site' in project:
        from .site_conditions import validate as validate_site
        validate_site(project['site'])
    if 'dossier_review_choices' in project:
        from .dossier_choices import validate as validate_choices
        validate_choices(project['dossier_review_choices'])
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
    from .raster_cleanup import validate as validate_raster
    validate_raster(raster)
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
    if 'import_origin' in project:
        from .source_import import validate_origin
        validate_origin(root, project['import_origin'])
    if 'import_framing' in project:
        from .import_framing import validate
        validate(project['import_framing'])
        bound = [item for item in project.get('source_versions',[source]) if item.get('sha256') == project['import_framing']['source_sha256']]
        if not bound or any(Path(item['path']).suffix.lower() not in (*IMAGE_SUFFIXES,'.svg') for item in bound):
            raise InputError('Le cadrage doit rester lié à une image ou un SVG conservé.', code='schema')
    versions = project.get('source_versions')
    last_candidate = project.get('last_import_candidate')
    if last_candidate is not None:
        from .import_candidates import _id
        if not isinstance(last_candidate, dict):
            raise InputError('Historique d’import illisible.', code='schema')
        _id(last_candidate.get('id'))
        if not isinstance(last_candidate.get('sha256'), str) or not re.fullmatch(r'[a-f0-9]{64}', last_candidate['sha256']):
            raise InputError('Empreinte d’import illisible.', code='schema')
    if versions is not None:
        cursor = project.get('source_cursor', len(versions)-1) if isinstance(versions, list) else None
        if (not isinstance(versions, list) or not versions or type(cursor) is not int or
                not 0 <= cursor < len(versions) or versions[cursor] != source):
            raise InputError('Historique de sources incohérent', code='schema')
        original = versions[0]
        from .straighten import validate as validate_straightening
        validate_straightening(versions)
        if 'import_origin' in project and any(original[key] != project['import_origin']['original'][key] for key in ('path','sha256')):
            raise InputError('Historique incompatible avec la source originale', code='schema')
        original_file = local_file(root, original['path'])
        if not original_file.is_file() or file_digest(original_file) != original['sha256']:
            raise InputError('Source originale modifiée : réimporter dans un nouveau projet')
    if 'review_journal' in project:
        from .review_journal import validate_marker
        validate_marker(project['review_journal'])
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


def save(root, project, *, request_id=None, expected_context=None, force_revoke=False, recovery=False, sidecars=None):
    with project_writer(root) as root:
        from .review_journal import write_project
        from .worker_execution import publication
        request_id, origin = publication(root, request_id)
        saved = write_project(root, project, request_id=request_id, expected_context=expected_context,
                              force_revoke=force_revoke, recovery=recovery, sidecars=sidecars, origin=origin)
        # Callers can retain references to history entries across successive
        # saves (notably cancellation). Preserve those nested objects.
        project['updated_utc'] = saved['updated_utc']
        project['review_journal'] = saved['review_journal']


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


def project_material(root):
    """Matière déclarée du projet pour l'analyse ; None hors d'un dossier de projet (défauts provisoires)."""
    if not (Path(root) / 'project.json').exists():
        return None
    return strict(Material, load(root)[1]['mechanical']['material'])


def project_site(root):
    """Bloc « Site et pose » du projet ; None sans projet ou sans saisie (défauts provisoires)."""
    if not (Path(root) / 'project.json').exists():
        return None
    return load(root)[1].get('site')


def _install_copy(root, source_path, reason):
    state, payload = _read_state(root, source_path)
    if state == 'future':
        raise FutureSchema('La copie proposée est une version future. Le projet ouvert n’est pas remplacé.')
    if state != 'ok':
        raise InputError(f'Copie refusée ({payload}). Le projet ouvert est conservé.')
    current, _current_payload = _read_state(root, root/'project.json')
    if current == 'future':
        raise FutureSchema('Version de projet future conservée. Elle n’est pas remplacée par une copie plus ancienne.')
    # Restoring content creates a new journal binding and revokes both reviews.
    # Historical journal metadata from the copy is never installed as authority.
    save(root, payload, force_revoke=True, recovery=True)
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
        from .journal_recovery import guard as guard_repair
        guard_repair(root)
        from .review_journal import inspect as inspect_journal, resume as resume_journal
        if inspect_journal(root)['state'] == 'pending':
            resume_journal(root)
            return snapshot(root)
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
    from .journal_recovery import PENDING as repair_pending
    if (Path(root)/repair_pending).exists():
        return 'Récupération interrompue. Reprenez-la avant de modifier le projet.'
    from .review_journal import inspect as inspect_journal
    try:
        state = inspect_journal(root)['state']
    except (InputError, OSError, ValueError, KeyError, TypeError):
        return 'Enregistrement à vérifier. Les copies sont conservées.'
    if state == 'command_pending':
        from .worker_execution import owned_request_id
        if inspect_journal(root)['pending_command']['request_id'] != owned_request_id():
            return 'Action interrompue. Résolvez la demande avant une nouvelle modification.'
    if state == 'pending':
        return 'Enregistrement en attente. Reprenez-le avant de modifier le projet.'
    if state == 'inconsistent':
        return 'Enregistrement à vérifier. Examinez les copies avant une nouvelle modification.'
    path = Path(root)/'project.pending.json'
    if not path.is_file():
        return None
    state, _payload = _read_state(root, path)
    if state == 'ok':
        return 'Une écriture complète est en attente et n’a pas remplacé le projet. Reprise explicite : resume_pending_project.'
    if state == 'future':
        return 'Une écriture en attente est une version future. Elle n’a pas remplacé le projet.'
    return 'Une écriture en attente est illisible. Le projet ouvert est conservé.'


DEFAULT_GRADE = 'S355J2W'
DEFAULT_GRADE_NOTE = 'Nuance proposée par défaut, à confirmer avec Oxymax'


def default_material(thickness_mm, density_kg_m3):
    """Matière d'un nouveau projet : S355J2W et sa limite normative à cette épaisseur, citée et
    provisoire. Hors des plages de la norme, l'acier générique sans limite élastique."""
    strength = grade_yield(DEFAULT_GRADE, thickness_mm)
    if strength is None:
        return asdict(Material(density_kg_m3=density_kg_m3))
    strength.pop('grade')
    strength['yield_strength_source'] = f"{DEFAULT_GRADE_NOTE}. {strength['yield_strength_source']}"
    return asdict(Material(name=f'{DEFAULT_GRADE} ({DEFAULT_GRADE_NOTE[0].lower()}{DEFAULT_GRADE_NOTE[1:]})', density_kg_m3=density_kg_m3,
                           **strength))


def new_project(folder, source, settings=None, *, catalog_origin=None, source_provenance=None, site=None):
    root=Path(folder).resolve()
    source=Path(source).resolve()
    if not source.is_file() or source.suffix.lower() not in ('.svg','.dxf',*IMAGE_SUFFIXES):
        raise InputError('Source SVG, DXF, PNG, JPEG ou WebP requise')
    config=strict(Settings,settings or {})
    if site is not None:
        from .site_conditions import check_embedment, validate as validate_site
        site=validate_site(site)  # before anything is written
        check_embedment(site,config.panel_height_mm)
    if root.exists() and any(root.iterdir()):
        raise InputError('Choisir un nouveau dossier de projet vide')
    root.mkdir(parents=True,exist_ok=True)
    (root/'sources').mkdir()
    target=root/'sources'/('original'+source.suffix.lower())
    shutil.copyfile(source,target)
    project={'schema_version':1,'kind':'AcierCortenProject','name':source.stem,'created_utc':stamp(),
             'source':{'path':str(target.relative_to(root)),'original_name':source.name,'sha256':file_digest(target)},
             'settings':asdict(config),'raster':{'threshold':128,'invert':False},
             'mechanical':{'support':'clamped_perimeter','loads':asdict(Loads(1e-5)),
                           'material':default_material(config.thickness_mm,config.density_kg_m3),'mesh':perforated_mesh().to_dict(),'resources':asdict(Resources(memory_mb=PERFORATED_MEMORY_MB))},
             'revisions':[],'history':[],'active_revision':None,'dirty':True}
    if catalog_origin is not None:
        project['source']['catalog'] = catalog_origin
    if site is not None:
        project['site'] = site
    from .source_import import import_origin
    provenance = source_provenance or ({'kind':'catalog','reference':catalog_origin['id']} if catalog_origin
                                      else {'kind':'imported','reference':source.name})
    project['import_origin'] = import_origin(root, target, provenance)
    save(root,project)
    return snapshot(root)


def configure(root, settings, mechanical, raster, site=None, draft=None):
    """`draft` : la copie de saisie de la session qui enregistre."""
    from .settings_drafts import _identifier
    draft = draft if draft is None else _identifier(draft)
    with project_writer(root) as root:
        return _configure(root, settings, mechanical, raster, site, draft)


def _configure(root, settings, mechanical, raster, site=None, draft=None):
    """Sans `site`, le bloc « Site et pose » enregistré est conservé ; le changer rend l'analyse à refaire,
    comme changer ce que l'analyse lit de la matière."""
    root,project=load(root)
    settings=validated_configuration(settings,mechanical,raster)
    from .site_conditions import check_embedment, validate as validate_site
    if site is not None:
        site=validate_site(site)
    # A smaller height must still leave the saved planted panel above ground.
    check_embedment(site if site is not None else project.get('site'),settings['panel_height_mm'])
    changed_site=site is not None and project.get('site')!=site
    changed_material=(_analysed_material(project['mechanical']['material'])
                      !=_analysed_material(mechanical['material']))
    before=dict(project)
    project['dirty']=(project['dirty'] or project['settings']!=settings or project['raster']!=raster
                      or changed_site or changed_material)
    project.update(settings=settings,mechanical=mechanical,raster=raster)
    if site is not None:
        project['site']=site
    save(root,project)
    from .settings_drafts import close_applied
    close_applied(root,before,project,draft)
    return snapshot(root)


def _analysed_material(material):
    """Ce que le rapport d'analyse reprend de la matière : flèches, ratios de résistance, masse, constats, verdict,
    et le nom cité. Poisson n'y entre pas : seuls les calculs par éléments finis le lisent."""
    material=strict(Material,material)
    return {key:getattr(material,key) for key in ('name','E_MPa','density_kg_m3','yield_strength_MPa',
                                                  'yield_strength_source','yield_thickness_min_mm',
                                                  'yield_thickness_max_mm')}


def validated_configuration(settings, mechanical, raster):
    settings=asdict(strict(Settings,settings))
    for key,kind in [('loads',Loads),('material',Material),('mesh',MeshSettings),('resources',Resources)]:
        if key not in mechanical:
            raise InputError(f'Paramètre mécanique absent : {key}')
        strict(kind,mechanical[key])
    settings['density_kg_m3']=mechanical['material']['density_kg_m3']
    # Validates support and conventions with the same contract as the CLI.
    MechanicalCase('configuration','pending.svg',settings['panel_width_mm'],settings['panel_height_mm'],
                   settings['thickness_mm'],mechanical['support'],strict(Loads,mechanical['loads']),
                   aster_postprocessing=mechanical.get('aster_postprocessing','auto'))
    from .raster_cleanup import validate as validate_raster
    validate_raster(raster)
    return settings


def analyze_project(root):
    with project_writer(root) as root:
        return _analyze_project(root)


def _process_revision(root, project, target):
    """Analyse the source of the project as it stands in memory into `target`."""
    from .source_import import import_origin
    from .import_framing import active as active_framing
    origin = project.get('import_origin')
    if origin is None:
        original = project.get('source_versions', [project['source']])[0]
        origin = import_origin(root, local_file(root, original['path']),
                               {'kind':'unknown','reference':'Ancien projet sans provenance déclarée'})
    process(local_file(root,project['source']['path']),target,strict(Settings,project['settings']),
            threshold=project['raster']['threshold'],invert=project['raster']['invert'],
            import_origin=origin, source_root=root,
            input_version=project['source'], import_framing=active_framing(project), raster_options=project['raster'])


def analysed_panel(root, project, panel):
    """The panel this project in memory shows once analysed. Nothing is written to the project."""
    from shapely import wkt
    if not project['dirty'] and project['active_revision']:
        _, folder, _ = active(root, project)
        return wkt.loads((folder/f'panel-{panel:02d}.wkt').read_text())
    import tempfile
    with tempfile.TemporaryDirectory() as temporary:
        target = Path(temporary)/'revision'
        _process_revision(root, project, target)
        return wkt.loads((target/f'panel-{panel:02d}.wkt').read_text())


def _analyze_project(root):
    root,project=load(root)
    identifier='revision-'+uuid.uuid4().hex[:12]
    from .review_journal import _safe
    target=_safe(root,'revisions/'+identifier)
    try:
        _process_revision(root, project, target)
        from .cutting_workflow import apply_project_brief
        apply_project_brief(root, target, project)
    except BaseException:
        # Nothing refers to this revision yet: an analysis stopped here, cancelled included, leaves the project
        # as it found it, so its native command ends as failed instead of waiting for a manual resolution.
        shutil.rmtree(target, ignore_errors=True)
        raise
    revision={'id':identifier,'directory':str(target.relative_to(root)),'created_utc':stamp(),
              'settings':project['settings'],'raster':project['raster'],'source_sha256':project['source']['sha256'],
              'report_sha256':file_digest(target/'report.json')}
    project['revisions'].append(revision)
    project['active_revision']=identifier
    project['dirty']=False
    save(root,project)
    return snapshot(root)


def active(root,project):
    if project['dirty'] or not project['active_revision']:
        raise InputError('Analyser la version actuelle avant le calcul')
    revisions=[r for r in project['revisions'] if r['id']==project['active_revision']]
    if len(revisions)!=1:
        raise InputError('Révision active introuvable')
    revision=revisions[0]
    folder=local_file(root,revision['directory'])
    if file_digest(folder/'report.json')!=revision['report_sha256']:
        raise InputError('Rapport géométrique modifié')
    report=read_json(folder/'report.json')
    for relative,expected in report['artifacts'].items():
        if file_digest(local_file(folder,relative))!=expected:
            raise InputError('Artefact géométrique modifié')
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
    from .review_journal import _safe
    identifier='calculation-'+uuid.uuid4().hex[:12]
    job=_safe(root,'calculations/'+identifier)
    job.mkdir(parents=True)
    write_json(job/'input-case.json',case.to_dict())
    record={'id':identifier,'directory':str(job.relative_to(root)),'revision':revision['id'],'panel':panel,
            'solver':solver,'study':bool(study),'created_utc':stamp(),'configuration_sha256':digest({'settings':settings,'mechanical':m}),
            'execution_status':'running','input_sha256':file_digest(job/'input-case.json')}
    project['history'].append(record)
    save(root,project)
    emit({'stage':'calculation','message':f'Calcul {solver}, panneau {panel} ; journaux dans {job}'})
    try:
        result=(run_study if study else run_case)(job/'input-case.json',solver,job/'result')
        record.update(execution_status=result['execution_status'],numerical_status=result['numerical_status'],qualification_status='not_evaluated')
        manifest=_safe(root,str((job/'result/manifest.json').relative_to(root)))
        if manifest.is_file():
            bound_result(root,project,record)
            record['result_manifest_sha256']=file_digest(manifest)
        elif record['execution_status']=='completed':
            raise InputError('Calcul terminé sans inventaire de résultats')
    except KeyboardInterrupt:
        record.update(execution_status='cancelled',numerical_status='not_evaluated',reason='Annulation utilisateur')
    except (ValueError,OSError) as exc:
        record.update(execution_status='failed',numerical_status='not_evaluated',reason=str(exc))
    save(root,project)
    return snapshot(root)


def assert_result_binding(root, project, record, data, level=None):
    """A displayed result must be the recorded solver, case and panel geometry."""
    if record.get('solver') not in ('aster', 'calculix') or data.get('solver') != record.get('solver'):
        raise InputError('Résultat d’un autre solveur')
    if type(record.get('panel')) is not int or type(record.get('study')) is not bool:
        raise InputError('Identité de calcul illisible', code='schema')
    input_file = local_file(root, record['directory'])/'input-case.json'
    if record.get('input_sha256') is not None and file_digest(input_file)!=record['input_sha256']:
        raise InputError('Entrée de calcul modifiée')
    if record.get('result_manifest_sha256') is not None and file_digest(local_file(root,record['directory'])/'result/manifest.json')!=record['result_manifest_sha256']:
        raise InputError('Inventaire de calcul modifié')
    stored = read_json(input_file)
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


def _thumbnail(path):
    from .raster import normalized_image
    with normalized_image(path) as picture:
        picture.thumbnail((800,800))
        buffer=io.BytesIO()
        # Chaque réponse porte cet aperçu : le niveau 3 l'encode deux fois plus vite pour 7 % d'octets en plus.
        picture.save(buffer,format='PNG',compress_level=3)
    return 'data:image/png;base64,'+base64.b64encode(buffer.getvalue()).decode()


def snapshot(root):
    lease = project_writer(root)
    try:
        locked_root = lease.__enter__()
    except InputError as error:
        if error.code != 'project_busy':
            raise
        # Preserve read-only access while another process writes. Such a read
        # cannot establish current review authority, even if the writer exits
        # between the two projections.
        return _snapshot(root, review_unavailable=True)
    try:
        return _snapshot(locked_root)
    finally:
        lease.__exit__(None, None, None)


def _snapshot(root, review_unavailable=False):
    root,project=load(root)
    from .settings_drafts import base_key, list_drafts as editing_drafts
    from .variant_study import list_summaries
    from .recipe import public_summary
    result={'path':str(root),'project':project,'panels':[],'runs':[],'variant_studies':list_summaries(root),'recipe':public_summary(root),
            'pending_save':pending_notice(root), 'settings_base_sha256':base_key(project),
            'settings_drafts':editing_drafts(root,project)}
    from .review_journal import inspect as inspect_journal
    try:
        journal_state = inspect_journal(root)
        result['journal_context_sha256'] = journal_state['state_sha256']
        from .worker_execution import owned_request_id
        command = journal_state['pending_command']
        result['pending_command'] = command if command and command['request_id'] != owned_request_id() else None
    except (InputError, OSError, ValueError, KeyError, TypeError):
        pass
    from .journal_recovery import describe as describe_recovery
    try:
        result['journal_recovery'] = describe_recovery(root)
    except (InputError, OSError, ValueError, KeyError, TypeError):
        result['journal_recovery'] = None
    from .cutting_review import describe as describe_cutting_review
    result['cutting_review'] = describe_cutting_review(root, project)
    from .dossier_inputs import describe as describe_dossier
    result['dossier_inputs'] = describe_dossier(root, project)
    from .dossier_choices import describe as describe_choices
    result['dossier_choices'] = describe_choices(project)
    from .dossier_review import describe as describe_dossier_review
    result['dossier_review'] = describe_dossier_review(root, project)
    if review_unavailable:
        from .review_diagnostics import unavailable
        for scope in ('cutting', 'dossier'):
            result[scope + '_review'] = unavailable(scope, 'Une écriture est en cours. Actualisez le projet après sa fin.', 'busy')
    result['review_projection_version'] = 1
    from .review_people import describe as describe_review_people
    result['review_people'] = describe_review_people(project)
    from .workshop_exports import describe as describe_workshop_exports
    if project.get('workshop_exports'):
        result['workshop_exports'] = describe_workshop_exports(root, project)
        from .workshop_delivery import describe as describe_delivery
        result['workshop_delivery'] = describe_delivery(project, result['workshop_exports'])
        if project.get('supplier_responses'):
            from .supplier_response import describe as describe_responses
            from . import workshop_profile
            try:
                profile = workshop_profile.load(root)['profile']
            except InputError:
                profile = None  # an unreadable profile holds no copied rule
            result['supplier_responses'] = describe_responses(project, result['workshop_delivery'], profile)
    from .cutting_workflow import solid_reserves
    reserves = solid_reserves(root)
    if reserves:
        result['solid_reserves'] = reserves
    from .mask_trace import offer
    retrace = offer(root, project)
    if retrace is not None:
        result['image_retrace'] = retrace
    from .source_import import metadata
    result['input_metadata'] = metadata(local_file(root, project['source']['path']))
    from .import_candidates import history_state
    result['import_history_state'] = history_state(root, project)
    from .ai_retouch import verify_archives as verify_ai_retouch_archives
    ai_archives = verify_ai_retouch_archives(root, project)
    if ai_archives:
        result['ai_retouch_archives'] = ai_archives
    versions=project.get('source_versions',[project['source']])
    original=versions[0]
    original_path=local_file(root,original['path'])
    # The picture the drawing is read from, when a straightening has replaced the imported photograph.
    drawn=[item for item in versions[:project.get('source_cursor',len(versions)-1)+1] if item.get('straightening')]
    if drawn and local_file(root,drawn[-1]['path']).is_file():
        result['source_image']=_thumbnail(local_file(root,drawn[-1]['path']))
    origin_metadata=project.get('import_origin',{}).get('metadata',{})
    if original_path.suffix.lower() in IMAGE_SUFFIXES and origin_metadata.get('status','known')=='known':
        result['original_image']=_thumbnail(original_path)
    elif original_path.suffix.lower()=='.svg' and result['input_metadata'].get('status')=='known' and original_path.stat().st_size<=MAX_SVG_PREVIEW_BYTES:
        result['original_image']='data:image/svg+xml;base64,'+base64.b64encode(original_path.read_bytes()).decode()
    if project['active_revision']:
        revision=next(r for r in project['revisions'] if r['id']==project['active_revision'])
        folder=local_file(root,revision['directory'])
        report=read_json(folder/'report.json')
        if 'source_import' in report:
            from .source_import import validate_contract
            contract = report['source_import']
            if file_digest(folder/'report.json') != revision['report_sha256']:
                raise InputError('Rapport géométrique modifié')
            validate_contract(root, folder, contract)
            from .import_framing import active as active_framing, context as import_context
            current = (contract['input']['sha256'] == project['source']['sha256'] and
                       contract['context_sha256'] == digest(import_context(project['settings'],project['raster'],active_framing(project))))
            result['source_import'] = {'state':'current' if current and not project['dirty'] else 'stale',
                                       'revision_id':revision['id'], 'contract':contract}
        for panel in report['panels']:
            index=panel['index']
            preview=folder/f'panel-{index:02d}.svg'
            panel_report = {**panel, 'preview_svg': preview.read_text(), 'report_path': str(folder/'report.html')}
            geometry_hash = report.get('artifacts', {}).get(f'panel-{index:02d}.wkt')
            if geometry_hash:
                panel_report['geometry_sha256'] = geometry_hash
            result['panels'].append(panel_report)
    configuration=digest({'settings':project['settings'],'mechanical':project['mechanical']})
    for run in reversed(project['history']):
        result['runs'].append(_present_run(root, project, run, configuration))
    from .privacy_record import status as privacy_status
    privacy = privacy_status(root, project, *((folder, report) if project['active_revision'] else ()))
    if privacy is not None:
        result['privacy_measurement'] = privacy
    from .decision_sheet import build_decision_sheet
    result['decision_sheet'] = build_decision_sheet(result, root=root, privacy_measurement=privacy)
    return result


def export_review(root,destination):
    with project_writer(root) as root:
        return _export_review(root, destination)


def _export_review(root,destination):
    import tempfile
    from .review_package import inside, verified_files, dimensioned_overview, write_index, inspect_review
    from .report import write_html
    root,project=load(root)
    revision,folder,report=active(root,project)
    destination=Path(destination).resolve()
    if destination.exists():
        raise InputError('Le dossier exporté existe déjà')
    if destination.is_relative_to(root):
        raise InputError('Exporter dans un dossier distinct du projet')
    destination.parent.mkdir(parents=True,exist_ok=True)
    dest=Path(tempfile.mkdtemp(prefix=f'.{destination.name}.preparing-',dir=destination.parent))
    try:
        # Copy exactly the geometry artifacts already verified by active().
        for name,source in verified_files(folder,{'files':report['artifacts']}):
            target=inside(dest,name)
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target)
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
        current=snapshot(root)
        refused=[]
        included=[]
        for run in current['runs']:
            if not run['current']:
                continue
            if run.get('read_error') or not run.get('data'):
                refused.append({'id':run['id'],'reason':run.get('read_error') or 'Aucun résultat enregistré lisible'})
                continue
            identifier=run['id']
            if not isinstance(identifier,str) or Path(identifier).name!=identifier or identifier in ('.','..'):
                raise InputError('Identifiant de calcul non exportable')
            result=local_file(root,run['directory'])/'result'
            tracked=verified_files(result,read_json(result/'manifest.json'))
            target=inside(dest,identifier)
            target.mkdir()
            for name,source in tracked:
                copy=inside(target,name)
                copy.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(source,copy)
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
                'wkt_sha256':file_digest(dest/f'panel-{p["index"]:02d}.wkt'),'geometry_status':p['geometry_status'],
                'verdict':(p.get('verdict') or {}).get('label')} for p in report['panels']],
            'verdict':report.get('verdict'),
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
        manifest(dest)
        inspect_review(dest)
        if destination.exists():
            raise InputError('Le dossier exporté existe déjà')
        dest.rename(destination)
        return {'directory':str(destination),'index':str(destination/'index.html'),
                'files':sum(p.is_file() for p in destination.rglob('*')),'purpose':'dossier de revue'}
    except (InputError,OSError,ValueError,KeyError,TypeError) as exc:
        raise InputError(f'Export interrompu : {exc}. Copie de préparation conservée : {dest}') from exc
