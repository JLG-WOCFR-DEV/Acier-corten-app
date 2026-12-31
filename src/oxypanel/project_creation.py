"""Durable native creation receipts; prepare once, publish without replacement."""
from copy import deepcopy
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from pathlib import Path
import ctypes
import errno
import json
import os
import re
import sys

from . import projects, review_journal as journal
from .mechanical_case import digest, file_digest
from .model import InputError
from .operation_registry import creating_operations
from .worker_commands import MAX_RESULT_BYTES

MANAGED = frozenset(('create_motif_draft', 'create_generated_svg_draft', 'duplicate_project'))
OPERATIONS = creating_operations()
FOLDER = '.project-creations'
MAX_RECORDS = 10000
MAX_FILES = 20000
MAX_BYTES = 4 * 1024**3
MAX_FILE_BYTES = 1024**3
_target = ContextVar('prepared_project_creation_target', default=None)


def prepared_target(operation):
    value = _target.get()
    return value['path'] if value and value['operation'] == operation else None


@contextmanager
def _preparing(operation, path):
    token = _target.set({'operation': operation, 'path': path})
    try:
        yield
    finally:
        _target.reset(token)


def _request_sha(payload, expected=None):
    return digest({**payload, **({'expected_context': expected} if expected is not None else {})})


def _place(operation):
    return 'destination' if operation in ('restore_project', 'create_project_from_composition') else 'path'


def _destination(payload, identifier=None, directory=None):
    if payload['operation'] in MANAGED:
        from .drafts import library_root
        from .worker_execution import request_id
        request_id(identifier)
        prefix = {'create_motif_draft': 'motif', 'create_generated_svg_draft': 'dessin', 'duplicate_project': 'variante'}[payload['operation']]
        value = (Path(directory) if directory is not None else library_root())/(prefix+'-'+digest(identifier)[:32])
        value = str(value)
    else:
        value = payload.get(_place(payload['operation']))
    if not isinstance(value, str) or not value.strip():
        raise InputError('Nouveau dossier de projet requis', code='schema')
    absolute = Path(value).absolute()
    for path in (absolute, *absolute.parents):
        if journal.untrusted_link(path):
            journal._error('Lien de destination refusé')
    return absolute.resolve()


def _folder(destination):
    return journal._safe(destination.parent, FOLDER+'/'+digest(str(destination)))


def _inventory(root, sync=False):
    if not root.is_dir() or root.is_symlink():
        journal._error('Copie de création absente ou liée')
    result, total = {}, 0
    for directory, folders, names in os.walk(root, followlinks=False):
        for name in sorted(folders):
            journal._safe(root, str((Path(directory)/name).relative_to(root)))
        for name in sorted(names):
            if name in ('.writer.lock', '.running.lock'):
                continue
            relative = str((Path(directory)/name).relative_to(root))
            path = journal._safe(root, relative)
            if not path.is_file():
                journal._error('Fichier spécial de création refusé')
            size = path.stat().st_size
            total += size
            if size > MAX_FILE_BYTES or total > MAX_BYTES or len(result) >= MAX_FILES:
                journal._error('Copie de création trop volumineuse')
            result[relative] = {'bytes': size, 'sha256': file_digest(path)}
            if sync:
                with path.open('rb') as stream:
                    os.fsync(stream.fileno())
        if sync:
            journal._sync(Path(directory))
    return result


def _read(destination):
    folder = _folder(destination)
    from .creation_receipt_recovery import quarantine_record
    if quarantine_record(folder) is not None:
        journal._error('Cette préparation a été écartée ; fichiers conservés','review_request_conflict')
    intent_path = journal._safe(folder, 'intent.json')
    intent = journal._read(intent_path)
    journal._schema(intent, 'ProjectCreationIntent')
    expected = intent.get('expected_context')
    if ((set(intent)-{'expected_context'}) != {'schema_version', 'kind', 'request_id', 'request_sha256', 'payload', 'destination', 'inputs'}
            or not isinstance(intent['payload'], dict) or intent['payload'].get('operation') not in OPERATIONS
            or intent['destination'] != str(destination) or _destination(intent['payload'], intent['request_id'], destination.parent) != destination
            or intent['request_sha256'] != _request_sha(intent['payload'], expected) or not isinstance(intent['inputs'], dict)
            or (intent['payload']['operation'] == 'duplicate_project') != (expected is not None)
            or expected is not None and (not isinstance(expected, str) or not re.fullmatch('[a-f0-9]{64}', expected))):
        journal._error('Intention de création modifiée')
    from .worker_execution import request_id
    request_id(intent['request_id'])
    for key, value in intent['inputs'].items():
        if key not in ('source', 'archive', 'project') or not isinstance(value, str) or not re.fullmatch('[a-f0-9]{64}', value):
            journal._error('Source de création incompatible')
    expected_input = 'archive' if intent['payload']['operation'] == 'restore_project' else 'source' if intent['payload']['operation'] == 'new_project' else 'project' if intent['payload']['operation'] == 'duplicate_project' else None
    if set(intent['inputs']) != ({expected_input} if expected_input else set()):
        journal._error('Source de création absente')
    events, previous = [], journal.ZERO
    event_folder = journal._safe(folder, 'events')
    for path in sorted(event_folder.iterdir()) if event_folder.exists() else []:
        if path.name.startswith('.staging-'):
            continue
        match = re.fullmatch(r'(\d{12})-([a-f0-9]{64})\.json', path.name)
        if not match:
            journal._error('Événement de création inconnu')
        event = journal._read(journal._safe(folder, 'events/'+path.name), journal.MAX_EVENT_BYTES)
        journal._schema(event, 'ProjectCreationEvent')
        if (set(event) != {'schema_version', 'kind', 'sequence', 'previous_sha256', 'utc', 'action', 'data', 'sha256'}
                or type(event['sequence']) is not int or event['sequence'] != len(events)+1
                or int(match[1]) != event['sequence'] or event['previous_sha256'] != previous
                or match[2] != event['sha256'] or event['sha256'] != digest({k:v for k,v in event.items() if k!='sha256'})
                or not isinstance(event['utc'], str) or not isinstance(event['data'], dict)):
            journal._error('Chaîne de création modifiée')
        action = event['action']
        if not events:
            expected = {'intent_sha256': journal._file_hash(intent_path)}
            valid = action == 'begin'
        elif events[-1]['action'] == 'begin':
            valid = action in ('prepared', 'abandon')
            expected = _prepared_hashes(folder) if action == 'prepared' else {'begin_sha256': events[0]['sha256']}
        elif events[-1]['action'] == 'prepared':
            valid = action in ('published', 'abandon')
            expected = {'prepared_sha256': events[-1]['sha256']}
        else:
            journal._error('Événement après la fin de création')
        if not valid or event['data'] != expected:
            journal._error('État de création incohérent')
        events.append(event)
        previous = event['sha256']
        if len(events) > 3:
            journal._error('Journal de création trop volumineux')
    return {'folder': folder, 'intent': intent, 'events': events, 'head': previous}


def _append(history, action, data):
    folder = history['folder']
    events = journal._safe(folder, 'events')
    if not events.exists():
        events.mkdir()
        journal._sync(folder)
    event = {'schema_version':1, 'kind':'ProjectCreationEvent', 'sequence':len(history['events'])+1,
             'previous_sha256':history['head'], 'utc':projects.stamp(), 'action':action, 'data':data}
    event['sha256'] = digest(event)
    journal._exclusive(events/(f"{event['sequence']:012d}-"+event['sha256']+'.json'), journal._json(event))


def _prepared_hashes(folder):
    return {'manifest_sha256': journal._file_hash(journal._safe(folder, 'prepared.json')),
            'result_sha256': journal._file_hash(journal._safe(folder, 'result.json'), MAX_RESULT_BYTES)}


def _prepared(history):
    folder, intent = history['folder'], history['intent']
    manifest = journal._read(journal._safe(folder, 'prepared.json'))
    journal._schema(manifest, 'ProjectCreationPrepared')
    result = journal._read(journal._safe(folder, 'result.json'), MAX_RESULT_BYTES)
    journal._schema(result, 'ProjectCreationResult')
    if (set(manifest) != {'schema_version', 'kind', 'files', 'result_sha256'}
            or not isinstance(manifest['files'], dict) or not manifest['files']
            or manifest['result_sha256'] != _prepared_hashes(folder)['result_sha256']
            or set(result) != {'schema_version', 'kind', 'request_id', 'request_sha256', 'response'}
            or result['request_id'] != intent['request_id'] or result['request_sha256'] != intent['request_sha256']
            or not isinstance(result['response'], dict)):
        journal._error('Préparation de création modifiée')
    for name, row in manifest['files'].items():
        journal._safe(folder, 'project/'+name)
        if (not isinstance(row, dict) or set(row) != {'bytes', 'sha256'} or type(row['bytes']) is not int
                or not 0 <= row['bytes'] <= MAX_FILE_BYTES or not isinstance(row['sha256'], str)
                or not re.fullmatch('[a-f0-9]{64}', row['sha256'])):
            journal._error('Inventaire de création incompatible')
    if len(manifest['files']) > MAX_FILES or sum(row['bytes'] for row in manifest['files'].values()) > MAX_BYTES:
        journal._error('Inventaire de création trop volumineux')
    return manifest, result['response']


def _validate_project(root, manifest):
    if _inventory(root) != manifest['files']:
        journal._error('La copie du projet a changé', 'review_request_conflict')
    _, project = projects.load(root)
    journal._validate_project(root, project)
    if journal.inspect(root)['state'] != 'current':
        journal._error('La copie du projet attend une récupération', 'review_journal_pending')


def _context(history, destination):
    stage = journal._safe(history['folder'], 'project')
    return digest({'head':history['head'], 'intent':journal._file_hash(history['folder']/'intent.json'),
                   'prepared':_prepared_hashes(history['folder']),
                   'project':journal._file_hash(journal._safe(stage, 'project.json')),
                   'destination':journal._file_hash(journal._safe(destination, 'project.json'))})


def inspect(destination):
    destination = _destination({'operation':'new_project', 'path':str(destination)})
    folder = _folder(destination)
    if not folder.exists():
        return {'path':str(destination), 'creation':None}
    history = _read(destination)
    last = history['events'][-1]['action'] if history['events'] else 'pending'
    stage = journal._safe(folder, 'project')
    can_finish = False
    if last not in ('published', 'abandon') and (folder/'prepared.json').exists() and (folder/'result.json').exists():
        manifest, _ = _prepared(history)
        root = stage if stage.exists() else destination
        _validate_project(root, manifest)
        if root == stage and destination.exists():
            journal._error('Le dossier de destination existe déjà', 'review_request_conflict')
        can_finish = True
    return {'path':str(destination), 'creation':{'request_id':history['intent']['request_id'],
            'operation':history['intent']['payload']['operation'], 'state': 'abandoned' if last=='abandon' else 'published' if last=='published' else 'prepared' if can_finish else 'pending',
            'context_sha256':_context(history, destination), 'can_finish':can_finish,
            'can_abandon':last not in ('published', 'abandon') and not destination.exists()}}


def library_preparations(directory):
    """Discover receipts without mutating, guessing an identity or following links."""
    directory = Path(directory).resolve()
    base = journal._safe(directory, FOLDER)
    if not base.exists():
        return None
    rows = sorted(base.iterdir())
    if len(rows) > MAX_RECORDS:
        journal._error('Trop de reçus de création dans la bibliothèque')
    pending, unreadable = [], []
    for row in rows:
        try:
            folder = journal._safe(base, row.name)
            from .creation_receipt_recovery import quarantine_record
            if quarantine_record(folder) is not None:
                from .creation_receipt_recovery import describe
                repair = describe(folder)
                if repair is not None:
                    unreadable.append({'path':str(folder),'reason':'Récupération interrompue','repair':repair})
                continue
            intent = journal._read(journal._safe(folder, 'intent.json'))
            if not isinstance(intent, dict) or not isinstance(intent.get('destination'), str):
                journal._error('Préparation de bibliothèque illisible')
            destination = _destination({'operation':'new_project','path':intent['destination']})
            if destination.parent != directory or row.name != digest(str(destination)):
                journal._error('Préparation hors de cette bibliothèque')
            history = _read(destination)
            if history['events'] and history['events'][-1]['action'] in ('published','abandon'):
                continue
            offer = inspect(destination)
            payload = history['intent']['payload']
            label = payload.get('name') if payload['operation']=='duplicate_project' else None
            if payload['operation']=='create_motif_draft':
                from .motif_catalog import find_entry
                try:
                    label = find_entry(payload.get('motif'))['title']
                except InputError:
                    label = 'Motif'
            if payload['operation']=='create_project_from_composition':
                label = payload.get('title')
            label = label if isinstance(label,str) and label.strip() else 'Variante' if payload['operation']=='duplicate_project' else 'Dessin' if payload['operation']=='create_generated_svg_draft' else 'Projet'
            pending.append({**offer, 'name':label[:120]})
        except (InputError, OSError, ValueError, KeyError, TypeError) as exc:
            item = {'path':str(row), 'reason':str(exc)}
            from .creation_receipt_recovery import describe
            try:
                repair = describe(row)
                if repair is not None:
                    item['repair'] = repair
            except (InputError,OSError,ValueError,KeyError,TypeError):
                pass
            unreadable.append(item)
    from .creation_receipt_recovery import active_receipt,describe
    active = active_receipt(directory)
    if active is not None and not any(item['path']==str(active) for item in unreadable):
        repair = describe(active)
        if repair is not None:
            unreadable.append({'path':str(active),'reason':'Récupération interrompue','repair':repair})
    return {'pending_creations':pending, 'unreadable_creations':unreadable}


def _rename_noreplace(source, target):
    # Linux RENAME_NOREPLACE is atomic even against an external empty-directory race.
    # https://www.man7.org/linux/man-pages/man2/renameat2.2.html
    if sys.platform == 'win32':
        os.rename(source, target)  # Windows rename refuses an existing target.
        return
    if sys.platform == 'darwin':
        _renamex_excl(source, target)
        return
    if not sys.platform.startswith('linux'):
        raise InputError('Publication exclusive indisponible sur cette plateforme ; préparation conservée', code='project_creation_pending')
    library = ctypes.CDLL(None, use_errno=True)
    function = getattr(library, 'renameat2', None)
    if function is None:
        raise InputError('Publication exclusive indisponible ; préparation conservée', code='project_creation_pending')
    function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    function.restype = ctypes.c_int
    if function(-100, os.fsencode(source), -100, os.fsencode(target), 1):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(target))


# <stdio.h> (sys/stdio.h in the macOS SDK): #define RENAME_EXCL 0x00000004
_DARWIN_RENAME_EXCL = 0x00000004


def _renamex_excl(source, target):
    # macOS renamex_np(RENAME_EXCL) fails with EEXIST when the target exists, empty directories
    # included, and the check is atomic with the rename, like Linux RENAME_NOREPLACE.
    # man 2 renamex_np: "[EEXIST] flags has RENAME_EXCL set but new already exists";
    # "[ENOTSUP] flags has a value that is not supported by the file system".
    # A volume without support reports ENOTSUP (or EINVAL for an unknown flag): keep the
    # preparation rather than fall back to a rename that could replace an empty directory.
    function = getattr(ctypes.CDLL(None, use_errno=True), 'renamex_np', None)
    if function is None:
        raise InputError('Publication exclusive indisponible ; préparation conservée', code='project_creation_pending')
    function.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    function.restype = ctypes.c_int
    if function(os.fsencode(source), os.fsencode(target), _DARWIN_RENAME_EXCL):
        error = ctypes.get_errno()
        if error in (errno.ENOTSUP, errno.EINVAL):
            raise InputError('Publication exclusive indisponible sur ce volume ; préparation conservée', code='project_creation_pending')
        raise OSError(error, os.strerror(error), str(target))


def _publish(destination, history):
    manifest, response = _prepared(history)
    stage = journal._safe(history['folder'], 'project')
    # The stage's lock moves with the project and excludes ordinary project
    # writers until the terminal creation event is durable.
    with projects.project_writer(stage if stage.exists() else destination):
        if stage.exists():
            _validate_project(stage, manifest)
            if destination.exists() or destination.is_symlink():
                journal._error('Le dossier de destination existe déjà ; préparation conservée', 'review_request_conflict')
            journal._checkpoint('creation_before_publication')
            _rename_noreplace(stage, destination)
            from .worker_execution import moved_root
            moved_root(stage, destination)
            journal._sync(destination.parent)
            journal._sync(history['folder'])
        journal._checkpoint('creation_published')
        _validate_project(destination, manifest)
        current = _read(destination)
        _append(current, 'published', {'prepared_sha256':current['events'][-1]['sha256']})
        journal._checkpoint('creation_finished')
    return deepcopy(response)


def _rebase(value, before, after, field=None):
    if isinstance(value, str):
        return after+value[len(before):] if field in ('path', 'directory', 'preserved_directory', 'report_path') and (value == before or value.startswith(before+'/')) else value
    if isinstance(value, dict):
        return {key:deepcopy(item) if key in ('project', 'data') else _rebase(item,before,after,key) for key,item in value.items()}
    if isinstance(value, list):
        return [_rebase(item,before,after,field) for item in value]
    return value


def run(payload, identifier, expected, dispatch):
    from .worker_execution import execution, request_id
    duplicate = payload['operation'] == 'duplicate_project'
    if not duplicate and expected is not None:
        raise InputError('La création utilise ses propres préconditions', code='schema')
    if duplicate and expected is None:
        raise InputError('Rouvrez le projet avant de créer une variante', code='review_journal_conflict')
    request_id(identifier)
    destination = _destination(payload, identifier)
    # Check and lock the source before any library or receipt side effect.
    with execution(identifier, payload, expected) if duplicate else nullcontext():
        if duplicate:
            source = Path(payload['path']).resolve()
            if destination.parent.is_relative_to(source):
                raise InputError('La bibliothèque de variantes doit être hors du projet source')
            original = projects.load(source)[1]
            if original['updated_utc'] != payload.get('expected_updated_utc'):
                raise InputError('Le projet a changé. Rouvrez-le avant de créer une variante.', code='variant_conflict')
        return _run(payload, identifier, expected, dispatch, destination)


def _run(payload, identifier, expected, dispatch, destination):
    from .worker_execution import execution
    duplicate = payload['operation'] == 'duplicate_project'
    requested_sha = _request_sha(payload, expected)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with projects.project_writer(destination.parent):
        from .creation_receipt_recovery import guard,quarantine_record
        guard(destination.parent,destination)
        folder = _folder(destination)
        if folder.exists():
            history = _read(destination)
            intent = history['intent']
            if intent['request_id'] != identifier or intent['request_sha256'] != requested_sha:
                journal._error('Cette destination est liée à une autre demande', 'review_request_conflict')
            if history['events'] and history['events'][-1]['action'] == 'published':
                manifest, response = _prepared(history)
                with projects.project_writer(destination):
                    if duplicate and digest(_inventory(Path(payload['path']).resolve())) != intent['inputs']['project']:
                        journal._error('Le projet source a changé depuis cette copie', 'review_request_conflict')
                    _validate_project(destination, manifest)
                    return deepcopy(response)
            if history['events'] and history['events'][-1]['action'] == 'abandon':
                journal._error('Cette création a été arrêtée ; préparation conservée', 'review_request_conflict')
            journal._error('Création interrompue. Terminez la préparation ou conservez-la sans relancer.', 'project_creation_pending')
        base = journal._safe(destination.parent, FOLDER)
        if base.exists():
            rows = sorted(base.iterdir())
            if len(rows) >= MAX_RECORDS:
                journal._error('Trop de reçus de création dans ce dossier')
            for row in rows:
                quarantined = quarantine_record(journal._safe(base,row.name))
                if quarantined is not None:
                    if quarantined['known_request_id'] == identifier:
                        journal._error('Identifiant d’une préparation écartée','review_request_conflict')
                    continue
                old = journal._read(journal._safe(base, row.name+'/intent.json'))
                if old.get('request_id') == identifier:
                    journal._error('Identifiant de création déjà utilisé', 'review_request_conflict')
                if payload['operation'] in MANAGED and old.get('request_sha256') == requested_sha:
                    old_destination = Path(old['destination'])
                    old_history = _read(old_destination)
                    if not old_history['events'] or old_history['events'][-1]['action'] not in ('published', 'abandon'):
                        journal._error('Une copie de cette demande est déjà en préparation. Consultez la bibliothèque.', 'project_creation_pending')
        if destination.exists() or destination.is_symlink():
            raise InputError('Choisir un nouveau dossier de projet absent ; destination déjà présente', code='review_request_conflict')
        inputs = {}
        key = 'archive' if payload['operation']=='restore_project' else 'source' if payload['operation']=='new_project' else None
        if key:
            value = payload.get(key)
            if not isinstance(value,str) or not Path(value).is_file():
                raise InputError('Source de création introuvable', code='schema')
            inputs[key] = file_digest(value)
        if duplicate:
            inputs['project'] = digest(_inventory(Path(payload['path']).resolve()))
        if not base.exists():
            base.mkdir()
            journal._sync(destination.parent)
        folder.mkdir()
        journal._sync(base)
        intent = {'schema_version':1, 'kind':'ProjectCreationIntent', 'request_id':identifier,
                  'request_sha256':requested_sha, 'payload':deepcopy(payload), 'destination':str(destination), 'inputs':inputs}
        if expected is not None:
            intent['expected_context'] = expected
        journal._exclusive(folder/'intent.json', journal._json(intent))
        journal._checkpoint('creation_intent_staged')
        history = _read(destination)
        _append(history,'begin',{'intent_sha256':journal._file_hash(folder/'intent.json')})
        journal._checkpoint('creation_started')
        stage = journal._safe(folder, 'project')
        redirected = deepcopy(payload)
        if payload['operation'] not in MANAGED:
            redirected[_place(payload['operation'])] = str(stage)
        with nullcontext() if duplicate else execution(identifier, payload):
            with _preparing(payload['operation'], stage):
                response = dispatch(redirected)
        if key and file_digest(payload[key]) != inputs[key]:
            journal._error('La source a changé pendant la création ; préparation conservée', 'review_request_conflict')
        if key == 'source':
            project = projects.load(stage)[1]
            copied = project['import_origin']['original'] if 'image_brief' in payload else project['source']
            if copied['sha256'] != inputs[key]:
                journal._error('La copie ne correspond pas à la source attendue', 'review_request_conflict')
        if key == 'archive' and response.get('sha256') != inputs[key]:
            journal._error('La copie ne correspond pas à l’archive attendue', 'review_request_conflict')
        if duplicate and digest(_inventory(Path(payload['path']).resolve())) != inputs['project']:
            journal._error('Le projet source a changé pendant sa copie', 'review_request_conflict')
        response = _rebase(response,str(stage),str(destination))
        files = _inventory(stage, sync=True)
        result = {'schema_version':1, 'kind':'ProjectCreationResult', 'request_id':identifier,
                  'request_sha256':requested_sha, 'response':response}
        encoded = (json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        if len(encoded) > MAX_RESULT_BYTES:
            journal._error('Résultat de création trop volumineux ; préparation conservée')
        journal._exclusive(folder/'result.json', encoded)
        manifest = {'schema_version':1, 'kind':'ProjectCreationPrepared', 'files':files,
                    'result_sha256':journal._file_hash(folder/'result.json',MAX_RESULT_BYTES)}
        journal._exclusive(folder/'prepared.json',journal._json(manifest))
        journal._checkpoint('creation_result_staged')
        history = _read(destination)
        _append(history,'prepared',_prepared_hashes(folder))
        journal._checkpoint('creation_prepared')
        return _publish(destination, _read(destination))


def resolve(destination, expected_context, mode):
    if mode not in ('finish','abandon'):
        raise InputError('Choix de récupération incompatible', code='schema')
    destination = _destination({'operation':'new_project','path':destination})
    with projects.project_writer(destination.parent):
        history = _read(destination)
        description = inspect(destination)['creation']
        if description['context_sha256'] != expected_context:
            journal._error('La création affichée a changé', 'review_request_conflict')
        if mode == 'finish':
            if not description['can_finish']:
                journal._error('La préparation ne permet pas de terminer cette création')
            if not history['events']:
                journal._error('La préparation n’a pas de début validé')
            if history['events'][-1]['action']=='begin':
                _append(history,'prepared',_prepared_hashes(history['folder']))
                history = _read(destination)
            _publish(destination, history)
            return projects.snapshot(destination)
        if description['state'] in ('published','abandoned') or destination.exists():
            journal._error('Création déjà publiée ou arrêtée', 'review_request_conflict')
        if not history['events']:
            _append(history,'begin',{'intent_sha256':journal._file_hash(history['folder']/'intent.json')})
            history = _read(destination)
        last = history['events'][-1]
        _append(history,'abandon',{'begin_sha256':last['sha256']} if last['action']=='begin' else {'prepared_sha256':last['sha256']})
        return {'path':str(destination),'state':'abandoned'}
