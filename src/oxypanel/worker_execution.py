"""One native invocation's provenance, separate from domain parameters.

This binds individual publications to an invocation; it does not automatically
replay an interrupted command or claim whole-command idempotency.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re

from .mechanical_case import digest
from .model import InputError

# Existing-project commands that can change persistent state. Explicit recovery
# uses its own validated-copy/pending-manifest preconditions rather than old UI data.
MUTATIONS = frozenset((
    'configure', 'set_import_framing', 'straighten_photo', 'analyze', 'calculate', 'apply_import_candidate',
    'apply_correction', 'apply_privacy_variant', 'undo', 'redo', 'save_workshop_profile', 'save_settings_draft',
    'dismiss_settings_draft', 'rename_variant_study', 'variant_names_history',
    'duplicate_variant_study', 'create_variant_study', 'launch_variant_study',
    'resume_variant_study', 'adopt_recipe', 'add_recipe_step', 'update_recipe_step',
    'duplicate_recipe_step', 'designate_output', 'undo_recipe', 'apply_recipe',
    'recover_recipe', 'duplicate_project', 'examine_cutting_item', 'accept_cutting_review', 'save_dossier_inputs',
    'save_dossier_choices','examine_dossier_item','accept_dossier_review',
    'update_review_people', 'second_review', 'revoke_review', 'freeze_workshop_pieces',
    'prepare_workshop_export', 'publish_workshop_export', 'cancel_workshop_export',
    'resume_workshop_export',
    'declare_workshop_sent', 'measure_privacy', 'record_supplier_response', 'apply_supplier_rules',
    'export_trial_coupon', 'record_coupon_reading', 'record_supplier_quote',
    'add_coupon_photo', 'withdraw_coupon_photo', 'restore_workshop_rule',
))

_operation_name = re.compile(r'[a-z][a-z0-9_]*')
_current = ContextVar('native_worker_execution', default=None)


def request_id(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', value):
        raise InputError('Identifiant de demande incompatible', code='schema')
    return value


def publication_id(identifier, index):
    return identifier if index == 1 else 'publication-' + sha256(f'{identifier}:{index}'.encode()).hexdigest()


def validate_origin(value, identifier):
    if (not isinstance(value, dict) or (set(value) - {'expected_context'}) != {'schema_version', 'kind', 'request_id', 'request_sha256', 'operation', 'publication_index'}
            or type(value['schema_version']) is not int or value['schema_version'] != 1
            or value['kind'] != 'NativeRequestOrigin'
            or not isinstance(value['operation'], str) or not _operation_name.fullmatch(value['operation'])
            or not isinstance(value['request_sha256'], str) or not re.fullmatch(r'[a-f0-9]{64}', value['request_sha256'])
            or type(value['publication_index']) is not int or not 1 <= value['publication_index'] <= 100000):
        raise InputError('Origine de publication incompatible', code='review_journal')
    if 'expected_context' in value and (not isinstance(value['expected_context'], str) or not re.fullmatch(r'[a-f0-9]{64}', value['expected_context'])):
        raise InputError('Contexte d’origine incompatible', code='review_journal')
    try:
        request_id(value['request_id'])
    except InputError as exc:
        raise InputError('Origine de demande incompatible', code='review_journal') from exc
    if identifier != publication_id(value['request_id'], value['publication_index']):
        raise InputError('Identifiant de publication différent de sa demande', code='review_journal')
    return value


def unwrap(value):
    """Legacy CLI JSON stays readable; native frames have an exact boundary."""
    if not isinstance(value, dict):
        return value, None
    if 'protocol_version' not in value:
        if 'request_id' in value or 'payload' in value or 'expected_context' in value:
            raise InputError('Enveloppe native incomplète', code='schema')
        return value, None
    if ((set(value) - {'expected_context'}) != {'protocol_version', 'request_id', 'payload'} or type(value['protocol_version']) is not int
            or value['protocol_version'] != 1 or not isinstance(value['payload'], dict)):
        raise InputError('Enveloppe native incompatible', code='schema')
    identifier = request_id(value['request_id'])
    payload = value['payload']
    if not isinstance(payload.get('operation'), str) or not _operation_name.fullmatch(payload['operation']):
        raise InputError('Opération native incompatible', code='schema')
    expected = value.get('expected_context')
    if 'expected_context' in value and (not isinstance(expected, str) or not re.fullmatch(r'[a-f0-9]{64}', expected)):
        raise InputError('Contexte attendu incompatible', code='schema')
    if payload['operation'] in MUTATIONS and expected is None:
        raise InputError('Rouvrez le projet avant de le modifier.', code='review_journal_conflict')
    # Check the whole boundary before any domain code can write artifacts.
    json.dumps(payload, allow_nan=False)
    if any(key in payload for key in ('request_id', 'protocol_version', 'payload', 'expected_context')):
        raise InputError('Métadonnées natives dans les réglages refusées', code='schema')
    return payload, identifier


@contextmanager
def execution(identifier, payload, expected_context=None, *, checked_context=None):
    if identifier is None:
        yield
        return
    from contextlib import nullcontext
    from . import projects, review_journal
    root = Path(payload['path']).resolve() if expected_context is not None and isinstance(payload.get('path'), str) else None
    if expected_context is not None and root is None:
        raise InputError('Projet du contexte attendu absent', code='schema')
    if expected_context is not None and (not isinstance(expected_context, str) or not re.fullmatch(r'[a-f0-9]{64}', expected_context)):
        raise InputError('Contexte attendu incompatible', code='schema')
    # Hold the existing project lock through every domain publication. No staging
    # artifact is produced before freshness has been checked.
    with projects.project_writer(root) if root is not None else nullcontext():
        if root is not None:
            state = review_journal.inspect(root)
            if state['state_sha256'] != (checked_context or expected_context):
                raise InputError('Le projet a changé. Rouvrez-le avant de modifier ses données.', code='review_journal_conflict')
            if state['state'] in ('pending', 'command_pending'):
                raise InputError('Reprenez l’enregistrement avant cette modification.', code='review_journal_pending')
            if state['state'] == 'inconsistent' and payload['operation'] != 'recover_recipe':
                raise InputError('Le projet et son journal diffèrent.', code='review_journal_conflict')
        hashed = {**payload, **({'expected_context': expected_context} if expected_context is not None else {})}
        token = _current.set({'request_id': request_id(identifier), 'operation': payload['operation'],
                              'request_sha256': digest(hashed), 'publications': {},
                              'expected_context': expected_context, 'root': root})
        try:
            yield
        finally:
            _current.reset(token)


def publication(root, explicit_id=None):
    context = _current.get()
    if context is None:
        return explicit_id, None
    key = str(Path(root).resolve())
    index = context['publications'].get(key, 0) + 1
    context['publications'][key] = index
    identifier = publication_id(context['request_id'], index)
    if explicit_id is not None and explicit_id != identifier:
        raise InputError('Identifiant de publication en conflit avec la demande native', code='review_request_conflict')
    origin = {key: deepcopy(context[key]) for key in ('request_id', 'operation', 'request_sha256')}
    origin.update(schema_version=1, kind='NativeRequestOrigin', publication_index=index)
    if context['expected_context'] is not None:
        origin['expected_context'] = context['expected_context']
    validate_origin(origin, identifier)
    return identifier, origin


def owned_request_id():
    context = _current.get()
    return context['request_id'] if context else None


def moved_root(before, after):
    """A prepared project keeps its invocation counter when its directory moves."""
    context = _current.get()
    if context is None:
        return
    before_key, after_key = str(Path(before).resolve()), str(Path(after).resolve())
    if before_key == after_key or before_key not in context['publications']:
        return
    if after_key in context['publications']:
        raise InputError('Origine native de la copie déplacée incompatible', code='review_request_conflict')
    context['publications'][after_key] = context['publications'].pop(before_key)


@contextmanager
def resuming_execution(intent, root, history):
    """Validated command recovery publishes revocation, never replays domain work."""
    largest = 0
    for record in history['requests'].values():
        if record['intent']['action']=='aux_intent':
            from .review_auxiliary import _manifest
        else:
            from .review_journal import _manifest
        plan, _ = _manifest(root, record['intent'])
        origin = plan.get('origin', {})
        if origin.get('request_id') == intent['request_id']:
            largest = max(largest, origin['publication_index'])
    token = _current.set({'request_id': intent['request_id'], 'operation': intent['payload']['operation'],
                          'request_sha256': intent['request_sha256'], 'publications': {str(Path(root).resolve()): largest},
                          'expected_context': intent['expected_context'], 'root': Path(root).resolve()})
    try:
        yield
    finally:
        _current.reset(token)
