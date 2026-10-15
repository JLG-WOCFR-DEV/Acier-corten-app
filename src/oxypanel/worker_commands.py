"""Durable native command boundaries. Never rerun an interrupted domain action."""
from copy import deepcopy
from pathlib import Path
import os
import re

from . import review_journal as journal
from .mechanical_case import digest
from .model import InputError

MAX_RESULT_BYTES = 32 * 1024 * 1024
SNAPSHOT_KEYS = frozenset(('path', 'project', 'panels', 'runs', 'variant_studies', 'recipe', 'pending_save',
                         'settings_base_sha256', 'settings_drafts', 'input_metadata', 'import_history_state',
                         'source_import', 'original_image', 'pending_command', 'cutting_review', 'dossier_inputs', 'dossier_choices', 'dossier_review', 'review_people', 'review_projection_version', 'workshop_exports', 'workshop_delivery'))


def _folder(root, identifier):
    from .worker_execution import request_id
    request_id(identifier)
    return journal._safe(root, journal.FOLDER + '/commands/' + digest(identifier))


def _read_intent(root, event):
    data = event['data']
    if set(data) != {'request_id', 'intent_sha256'}:
        journal._error('Intention de commande incompatible')
    path = _folder(root, data['request_id'])/'intent.json'
    value = journal._read(path)
    journal._schema(value, 'NativeCommandIntent')
    if (set(value) != {'schema_version', 'kind', 'request_id', 'request_sha256', 'payload', 'expected_context', 'before_witness'}
            or journal._file_hash(path) != data['intent_sha256'] or value['request_id'] != data['request_id']
            or not isinstance(value['payload'], dict) or not isinstance(value['payload'].get('operation'), str)
            or not isinstance(value['expected_context'], str) or not re.fullmatch('[a-f0-9]{64}', value['expected_context'])
            or not isinstance(value['before_witness'], str) or not re.fullmatch('[a-f0-9]{64}', value['before_witness'])
            or value['request_sha256'] != digest({**value['payload'], 'expected_context': value['expected_context']})):
        journal._error('Intention de commande modifiée')
    return value


def _result(root, identifier):
    path = _folder(root, identifier)/'result.json'
    value = journal._read(path, MAX_RESULT_BYTES)
    journal._schema(value, 'NativeCommandResult')
    if (set(value) != {'schema_version', 'kind', 'request_id', 'request_sha256', 'witness', 'response'}
            or value['request_id'] != identifier or not isinstance(value['response'], dict)
            or not isinstance(value['request_sha256'], str) or not re.fullmatch('[a-f0-9]{64}', value['request_sha256'])
            or not isinstance(value['witness'], str) or not re.fullmatch('[a-f0-9]{64}', value['witness'])):
        journal._error('Résultat de commande incompatible')
    return value, path


def history_event(root, event, pending, commands, publication_pending):
    """Called by the journal's single chain reader; terminal records stay immutable."""
    data = event['data']
    if event['action'] == 'command_begin':
        intent = _read_intent(root, event)
        identifier = intent['request_id']
        if pending is not None or publication_pending is not None or identifier in commands:
            journal._error('Commandes du journal incohérentes')
        commands[identifier] = {'begin': event, 'intent': intent, 'terminal': None}
        return event
    if (pending is None or publication_pending is not None or data.get('request_id') != pending['data']['request_id']
            or data.get('begin_sha256') != pending['sha256']):
        journal._error('Fin de commande sans intention correspondante')
    identifier = data['request_id']
    expected_keys = {'request_id', 'begin_sha256'}
    if event['action'] == 'command_finish':
        expected_keys.add('result_sha256')
        result, path = _result(root, identifier)
        if (journal._file_hash(path, MAX_RESULT_BYTES) != data.get('result_sha256')
                or result['request_sha256'] != commands[identifier]['intent']['request_sha256']):
            journal._error('Résultat terminal de commande modifié')
    elif event['action'] == 'command_failed':
        expected_keys.add('code')
        if not isinstance(data.get('code'), str) or not re.fullmatch('[a-z_]{1,80}', data['code']):
            journal._error('Échec de commande incompatible')
    elif event['action'] != 'command_abandon':
        journal._error('État de commande inconnu')
    if set(data) != expected_keys:
        journal._error('Fin de commande incompatible')
    commands[identifier]['terminal'] = event
    return None


def _witness(root):
    """JSON state, including existing producers outside the publication registry.

    Large binary geometry/solver files are read by their domain validators, not
    rehashed for every command. Derived recipe evaluations are deliberately excluded.
    """
    root = Path(root).resolve()
    files = {}
    for directory, folders, names in os.walk(root, followlinks=False):
        folders[:] = sorted(name for name in folders if name not in (journal.FOLDER, 'evaluations', '.journal-repairs', '.project-creations'))
        for name in folders:
            journal._safe(root, str((Path(directory)/name).relative_to(root)))
        for name in sorted(names):
            if not name.endswith('.json'):
                continue
            relative = (Path(directory)/name).relative_to(root)
            if len(files) >= 10000:
                journal._error('État de commande trop volumineux')
            safe = journal._safe(root, str(relative))
            files[str(relative)] = journal._file_hash(safe)
    return digest(files)


def _snapshots(value):
    if isinstance(value, dict):
        if 'project' in value and isinstance(value.get('path'), str):
            yield value
        else:
            for item in value.values():
                yield from _snapshots(item)
    elif isinstance(value, list):
        for item in value:
            yield from _snapshots(item)


def _snapshot_content(value):
    return {key: value[key] for key in SNAPSHOT_KEYS if key in value
            and (key != 'workshop_delivery' or value.get('project', {}).get('workshop_transmissions'))}


def _validate_result_state(root, result):
    from . import projects
    if _witness(root) != result['witness']:
        journal._error('Le projet a changé depuis cette demande', 'review_request_conflict')
    for snapshot in _snapshots(result['response']):
        current = projects.snapshot(snapshot['path'])
        if _snapshot_content(current) != _snapshot_content(snapshot):
            journal._error('Le résultat de cette demande n’est plus courant', 'review_request_conflict')


def pending_summary(root, event, publication_pending=False):
    if event is None:
        return None
    intent = _read_intent(root, event)
    identifier = intent['request_id']
    path = _folder(root, identifier)/'result.json'
    can_finish = False
    if path.exists():
        result, _ = _result(root, identifier)
        can_finish = result['request_sha256'] == intent['request_sha256'] and _witness(root) == result['witness']
    elif not publication_pending and intent['payload']['operation'] in ('prepare_workshop_export', 'publish_workshop_export'):
        from .workshop_exports import pending_can_finish
        can_finish = pending_can_finish(root, intent)
    return {'request_id': identifier, 'operation': intent['payload']['operation'], 'can_finish': can_finish, 'publication_pending': publication_pending}


def guard(root):
    from .worker_execution import owned_request_id
    history = journal._history(root)
    if history['pending_command'] and history['pending_command']['data']['request_id'] != owned_request_id():
        journal._error('Une action interrompue attend une résolution explicite.', 'review_journal_pending')


def _finish(root, begin, result_path):
    history = journal._history(root)
    event = journal._append(root, history, 'command_finish', {
        'request_id': begin['data']['request_id'], 'begin_sha256': begin['sha256'],
        'result_sha256': journal._file_hash(result_path, MAX_RESULT_BYTES),
    })
    journal._checkpoint('command_finished')
    return event


def run(payload, identifier, expected, dispatch):
    from . import projects
    from .worker_execution import MUTATIONS, execution
    from . import project_creation
    if identifier is not None and payload['operation'] in project_creation.OPERATIONS:
        return project_creation.run(payload, identifier, expected, dispatch)
    if identifier is None or payload['operation'] not in MUTATIONS:
        with execution(identifier, payload, expected):
            return dispatch(payload)
    root = Path(payload['path']).resolve()
    requested_sha = digest({**payload, 'expected_context': expected})
    with projects.project_writer(root):
        history = journal._history(root)
        old = history['commands'].get(identifier)
        if old is not None:
            if old['intent']['request_sha256'] != requested_sha:
                journal._error('Identifiant déjà utilisé pour une autre demande', 'review_request_conflict')
            if old['terminal'] is None:
                journal._error('Cette action est interrompue. Résolvez-la sans la relancer.', 'review_journal_pending')
            if old['terminal']['action'] != 'command_finish':
                journal._error('Cette demande a été arrêtée ; vérifiez le projet avant une nouvelle action.', 'review_request_conflict')
            result, _ = _result(root, identifier)
            if history['pending_command'] or history['pending']:
                journal._error('Une autre action attend une résolution explicite.', 'review_journal_pending')
            _validate_result_state(root, result)
            return deepcopy(result['response'])
        # The freshness check precedes the durable begin and all domain effects.
        with execution(identifier, payload, expected):
            journal._identity(root, True)
            history = journal._history(root)
            if len(history['events']) + 4 > journal.MAX_EVENTS:
                journal._error('Journal trop volumineux pour une nouvelle commande')
            folder = _folder(root, identifier)
            if not folder.parent.exists():
                folder.parent.mkdir()
                journal._sync(folder.parent.parent)
            if folder.exists():
                journal._error('Préparation de commande conservée sans événement ; réparation explicite requise')
            folder.mkdir()
            intent = {'schema_version': 1, 'kind': 'NativeCommandIntent', 'request_id': identifier,
                      'request_sha256': requested_sha, 'payload': deepcopy(payload), 'expected_context': expected,
                      'before_witness': _witness(root)}
            journal._exclusive(folder/'intent.json', journal._json(intent))
            journal._sync(folder.parent)
            journal._checkpoint('command_intent_staged')
            begin = journal._append(root, history, 'command_begin', {
                'request_id': identifier, 'intent_sha256': journal._file_hash(folder/'intent.json')})
            journal._checkpoint('command_started')
            try:
                response = dispatch(payload)
            except BaseException as exc:
                current = journal._history(root)
                if (current['pending'] is None and _witness(root) == intent['before_witness']
                        and payload['operation'] != 'duplicate_project'):
                    code = 'cancelled' if isinstance(exc, KeyboardInterrupt) else getattr(exc, 'code', None) or 'input'
                    if not isinstance(code, str) or not re.fullmatch('[a-z_]{1,80}', code):
                        code = 'internal'
                    journal._append(root, current, 'command_failed', {
                        'request_id': identifier, 'begin_sha256': begin['sha256'], 'code': code})
                raise
            result = {'schema_version': 1, 'kind': 'NativeCommandResult', 'request_id': identifier,
                      'request_sha256': requested_sha, 'witness': _witness(root), 'response': response}
            import json
            encoded = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
            if len(encoded) > MAX_RESULT_BYTES:
                journal._error('Résultat de commande trop volumineux ; état conservé')
            journal._exclusive(folder/'result.json', encoded)
            journal._checkpoint('command_result_staged')
            _finish(root, begin, folder/'result.json')
            return response


def resolve(root, identifier, mode):
    from . import projects
    from .worker_execution import resuming_execution
    if mode not in ('finish', 'abandon'):
        raise InputError('Choix de reprise incompatible', code='schema')
    with projects.project_writer(root) as root:
        history = journal._history(root)
        begin = history['pending_command']
        if begin is None or begin['data']['request_id'] != identifier:
            journal._error('La demande à résoudre a changé', 'review_request_conflict')
        if history['pending']:
            journal._error('Terminez d’abord l’écriture préparée.', 'review_journal_pending')
        command = history['commands'][identifier]
        if mode == 'finish':
            result_path = _folder(root, identifier)/'result.json'
            if not result_path.exists() and command['intent']['payload']['operation'] in ('prepare_workshop_export', 'publish_workshop_export'):
                from .workshop_exports import finish_pending
                with resuming_execution(command['intent'], root, history):
                    response = finish_pending(root, command['intent'])
                    result = {'schema_version': 1, 'kind': 'NativeCommandResult', 'request_id': identifier,
                              'request_sha256': command['intent']['request_sha256'], 'witness': _witness(root), 'response': response}
                    journal._exclusive(result_path, journal._json(result))
                    journal._checkpoint('workshop_recovery_result_staged')
            result, path = _result(root, identifier)
            if result['request_sha256'] != command['intent']['request_sha256']:
                journal._error('Résultat préparé d’une autre demande')
            with resuming_execution(command['intent'], root, history):
                _validate_result_state(root, result)
                _finish(root, begin, path)
        else:
            state = journal.inspect(root)
            if state['state'] == 'inconsistent':
                journal._error('Les fichiers diffèrent du journal ; état conservé.', 'review_journal_conflict')
            with resuming_execution(command['intent'], root, history):
                _, project = projects.load(root)
                projects.save(root, project, force_revoke=True)
            history = journal._history(root)
            journal._append(root, history, 'command_abandon', {
                'request_id': identifier, 'begin_sha256': begin['sha256']})
        return projects.snapshot(root)
