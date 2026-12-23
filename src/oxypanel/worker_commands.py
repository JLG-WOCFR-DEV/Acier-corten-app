"""Durable native command boundaries. Never rerun an interrupted domain action."""
from copy import deepcopy
from pathlib import Path
import os
import re

from . import review_journal as journal
from .mechanical_case import digest, file_digest
from .model import InputError

MAX_RESULT_BYTES = 32 * 1024 * 1024
SNAPSHOT_KEYS = frozenset(('path', 'project', 'panels', 'runs', 'variant_studies', 'recipe', 'pending_save',
                         'settings_base_sha256', 'settings_drafts', 'input_metadata', 'import_history_state',
                         'source_import', 'original_image', 'source_image', 'pending_command', 'cutting_review', 'dossier_inputs', 'dossier_choices', 'dossier_review', 'review_people', 'review_projection_version', 'workshop_exports', 'workshop_delivery'))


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
            if relative.parts[0] == "calculations" and safe.is_file():
                files[str(relative)] = file_digest(safe)
            else:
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


def run(payload, identifier, expected, dispatch, *, progress=None):
    if payload.get("operation") == "calculate" and payload.get("interactive") is True and identifier is not None:
        return _interactive_calculation(payload, identifier, expected, dispatch, progress)
    return _run(payload, identifier, expected, dispatch)


def _interactive_calculation(payload, identifier, expected, dispatch, progress):
    """Freeze under the journal lock, solve independently, publish through its normal receipt."""
    from dataclasses import replace
    from . import calculation_workspace, mechanical, projects
    from .mechanical_case import file_digest, write_json
    from .worker_execution import execution

    root = Path(payload["path"]).resolve()
    solver, study = payload["solver"], payload.get("study", True)
    if solver not in ("aster", "calculix") or type(study) is not bool:
        raise InputError("Paramètres de calcul invalides.")
    with calculation_workspace.workspace(root) as job:
        with projects.project_writer(root):
            if identifier in journal._history(root)["commands"]:
                return _run(payload, identifier, expected, dispatch)
            with execution(identifier, payload, expected):
                from .journal_recovery import guard as guard_repair
                guard_repair(root)
                built = projects.build_case(root, payload["panel"])
                frozen = replace(built["case"], source="source.wkt")
                source = job / frozen.source
                source.write_bytes(built["source"].read_bytes())
                if file_digest(source) != frozen.source_sha256:
                    raise InputError("La géométrie a changé.")
                write_json(job / "input-case.json", frozen.to_dict())
                identity = journal._identity(root, True)["journal_id"]
                binding = digest([identity, built["revision"]["id"], payload["panel"], solver, study,
                                  frozen.to_dict(), mechanical._ENGINE_AT_IMPORT])
                from .mechanical_reuse import resumable_image
                retained = calculation_workspace.resume(root, job, binding, payload.get("reuse", True),
                                                        lambda f: resumable_image(f, solver, study))
        from .mechanical_reuse import previous_result
        candidates = [r for r in reversed(built["project"]["history"]) if r.get("study") == study
                      and r.get("panel") == payload["panel"] and r.get("revision") == built["revision"]["id"]
                      and r.get("execution_status") == "completed" and r.get("result_manifest_sha256")]
        config_hash = digest({"settings":built["settings"], "mechanical":built["mechanical"]})
        prior = next((r for r in candidates if r["solver"] == solver and r["configuration_sha256"] == config_hash),
                     candidates[0] if candidates else None)
        reuse = None
        if prior and payload.get("reuse", True):
            try:
                reuse = (journal._safe(root, prior["directory"]) / "result", prior["result_manifest_sha256"])
            except (ValueError, OSError):
                pass
        token = previous_result.set(reuse)
        try:
            if retained:
                if progress:
                    progress({'stage':'reuse', 'message':'Reprise du résultat vérifié'})
                status = retained
            else:
                runner = projects.run_study if study else projects.run_case
                result = runner(job / "input-case.json", solver, job / "result", **({"progress": progress} if progress else {}))
                status = dict(execution_status=result["execution_status"], numerical_status=result["numerical_status"])
            calculation_workspace.mark_ready(job, binding, status)
        except KeyboardInterrupt:
            status = dict(execution_status="cancelled", numerical_status="not_evaluated", reason="Annulation utilisateur")
        except (ValueError, OSError) as exc:
            status = dict(execution_status="failed", numerical_status="not_evaluated", reason=str(exc))
        finally:
            previous_result.reset(token)

        if progress:
            progress({'stage':'publication', 'message':'Enregistrement du résultat'})

        def publish(_):
            # _run rechecks the original context and owns the writer lock at this point.
            import uuid
            _, project = projects.load(root)
            run_id = "calculation-" + uuid.uuid4().hex
            dest = journal._safe(root, "calculations/" + run_id)
            dest.parent.mkdir(exist_ok=True)
            before = file_digest(root / "project.json")
            try:
                job.rename(dest)
                record = dict(id=run_id, directory=str(dest.relative_to(root)), revision=built["revision"]["id"],
                              panel=payload["panel"], solver=solver, study=study, created_utc=projects.stamp(),
                              configuration_sha256=digest({"settings": built["settings"], "mechanical": built["mechanical"]}),
                              input_sha256=file_digest(dest / "input-case.json"), qualification_status="not_evaluated", **status)
                manifest = dest / "result/manifest.json"
                if record["execution_status"] == "completed" or manifest.is_file():
                    try:
                        projects.bound_result(root, project, record)
                        record["result_manifest_sha256"] = file_digest(manifest)
                    except KeyboardInterrupt:
                        record.update(execution_status="cancelled", numerical_status="not_evaluated", reason="Annulation utilisateur")
                    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError) as exc:
                        record.update(execution_status="failed", numerical_status="not_evaluated", reason=str(exc))
                project["history"].append(record)
                projects.save(root, project)
            except BaseException:
                # An interrupted durable publication owns its artifacts for recovery.
                if (dest.is_dir() and not job.exists() and file_digest(root / "project.json") == before
                        and journal._history(root)["pending"] is None):
                    dest.rename(job)
                raise
            return projects.snapshot(root)
        # Only retry acquisition. Never repeat a publication that has begun.
        from contextlib import ExitStack
        from time import monotonic, sleep
        deadline = monotonic() + 5
        with ExitStack() as stack:
            while True:
                try:
                    stack.enter_context(projects.project_writer(root))
                    break
                except InputError as exc:
                    if exc.code != "project_busy" or monotonic() >= deadline:
                        raise
                    sleep(0.05)
            state = journal.inspect(root)
            checked = state["state_sha256"]
            if checked != expected:
                _, current = projects.load(root)
                if (current["dirty"] or current["active_revision"] != built["revision"]["id"]
                        or current["mechanical"] != built["mechanical"] or current["settings"] != built["settings"]):
                    raise InputError("Le dessin ou les paramètres ont changé. Relancez le calcul.", code="calculation_obsolete")
            return _run(payload, identifier, expected, publish, checked_context=checked)


def _run(payload, identifier, expected, dispatch, *, checked_context=None):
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
        with execution(identifier, payload, expected, checked_context=checked_context):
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
            before = _witness(root)
            folder.mkdir()
            intent = {'schema_version': 1, 'kind': 'NativeCommandIntent', 'request_id': identifier,
                      'request_sha256': requested_sha, 'payload': deepcopy(payload), 'expected_context': expected,
                      'before_witness': before}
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
