"""Explicit journal replacement with preserved originals and resumable publication."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import uuid
import re

from . import review_journal as journal
from .mechanical_case import digest
from .model import FutureSchema, InputError

FOLDER = '.journal-repairs'
PENDING = 'journal-repair.pending.json'
MAX_FILES = 500000
MAX_BYTES = 4 * 1024**3
MAX_FILE_BYTES = 64 * 1024**2


def _hash(path):
    if path.is_symlink():
        raise InputError('Lien de récupération refusé, fichier conservé', code='review_journal')
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
        raise InputError('Fichier de récupération incompatible ou trop volumineux', code='review_journal')
    value = sha256()
    with path.open('rb') as stream:
        while data := stream.read(1024*1024):
            value.update(data)
    return value.hexdigest()


def _inventory(root):
    return _inventory_tree(Path(root)/journal.FOLDER)


def _inventory_tree(folder):
    result = {}
    total = 0
    if folder.is_symlink():
        raise InputError('Journal lié conservé ; récupération refusée', code='review_journal')
    for path in sorted(folder.rglob('*')) if folder.exists() else []:
        if path.is_symlink():
            raise InputError('Lien de journal conservé ; récupération refusée', code='review_journal')
        if path.is_dir():
            continue
        total += path.stat().st_size
        if len(result) >= MAX_FILES or total > MAX_BYTES:
            raise InputError('Journal trop volumineux pour cette récupération', code='review_journal')
        result[str(path.relative_to(folder))] = _hash(path)
    return result


def _context(root):
    return digest({'journal': _inventory(root), 'project': _hash(Path(root)/'project.json'),
                   'previous': _hash(Path(root)/'project.previous.json'), 'pending': _hash(Path(root)/PENDING)})


def _future_and_seed(root, project):
    epochs = {'cutting': 0, 'dossier': 0}
    values = [project]
    previous = Path(root)/'project.previous.json'
    if previous.is_file():
        try:
            values.append(journal._read(previous))
        except InputError:
            pass
    folder = Path(root)/journal.FOLDER
    for path in folder.rglob('*.json') if folder.exists() else []:
        try:
            value = journal._read(path, MAX_FILE_BYTES)
        except (InputError, OSError, ValueError):
            continue
        if isinstance(value, dict):
            supported = 2 if value.get('kind') == 'WorkshopProfile' else 1
            if type(value.get('schema_version')) is int and value['schema_version'] > supported:
                raise FutureSchema('Version future du journal conservée. Aucun remplacement.')
            values.append(value)
    for value in values:
        if not isinstance(value, dict):
            continue
        candidates = [value.get('review_journal', {}).get('epochs') if isinstance(value.get('review_journal'), dict) else None,
                      value.get('before_epochs'), value.get('after_epochs')]
        recovery = value.get('recovery')
        if isinstance(recovery, dict):
            candidates.append(recovery.get('epochs'))
        for candidate in candidates:
            if candidate is None:
                continue
            try:
                journal._epochs(candidate)
            except InputError:
                continue  # Malformed raw evidence is preserved, never treated as authority.
            for key in epochs:
                epochs[key] = max(epochs[key], candidate[key])
    if any(value >= 2**53-1 for value in epochs.values()):
        raise InputError('Compteurs trop grands pour une nouvelle révocation', code='review_journal')
    return epochs


def _selected(root, choice):
    from . import projects
    current, _ = projects._read_state(root, Path(root)/'project.json')
    if current == 'future':
        raise FutureSchema('Projet futur conservé. Aucun remplacement par une copie ancienne.')
    name = 'project.json' if choice == 'current' else 'project.previous.json' if choice == 'previous' else None
    if name is None:
        raise InputError('Copie de récupération incompatible', code='schema')
    state, value = projects._read_state(root, Path(root)/name)
    if state == 'future':
        raise FutureSchema('Copie future conservée. Aucun remplacement.')
    if state != 'ok':
        raise InputError('La copie choisie n’est pas validée ; fichiers conservés', code='review_journal')
    journal._validate_project(root, value)
    return value


def _plan(root):
    pending = journal._read(journal._safe(root, PENDING))
    journal._schema(pending, 'JournalRepairPointer')
    if set(pending) != {'schema_version', 'kind', 'directory', 'intent_sha256'}:
        journal._error('Reprise de récupération incompatible')
    relative = pending['directory']
    if not isinstance(relative, str) or not re.fullmatch(r'\.journal-repairs/repair-[a-f0-9]{32}', relative):
        journal._error('Dossier de récupération incompatible')
    folder = journal._safe(root, relative)
    path = journal._safe(root, relative+'/intent.json')
    if _hash(path) != pending['intent_sha256']:
        journal._error('Préparation de récupération modifiée')
    value = journal._read(path)
    journal._schema(value, 'JournalRepairIntent')
    if set(value) != {'schema_version', 'kind', 'repair_id', 'project_copy', 'original_context', 'original_journal',
                       'original_project_sha256', 'original_previous_sha256', 'new_journal_id', 'after_project_sha256', 'epoch_seed'}:
        journal._error('Intention de récupération incompatible')
    journal._epochs(value['epoch_seed'])
    hashes = ('original_context', 'after_project_sha256')
    nullable_hashes = ('original_project_sha256', 'original_previous_sha256')
    if (value['repair_id'] != folder.name or value['project_copy'] not in ('current', 'previous')
            or not isinstance(value['new_journal_id'], str)
            or not re.fullmatch('journal-[a-f0-9]{32}', value['new_journal_id'])
            or any(not isinstance(value[key], str) or not re.fullmatch('[a-f0-9]{64}', value[key]) for key in hashes)
            or any(value[key] is not None and (not isinstance(value[key], str)
                    or not re.fullmatch('[a-f0-9]{64}', value[key])) for key in nullable_hashes)
            or not isinstance(value['original_journal'], dict)):
        journal._error('Identité de récupération incompatible')
    for name, fingerprint in value['original_journal'].items():
        journal._safe(root, journal.FOLDER+'/'+name)
        if not isinstance(fingerprint, str) or not re.fullmatch('[a-f0-9]{64}', fingerprint):
            journal._error('Inventaire de récupération incompatible')
    return value, folder


def describe(root):
    root = Path(root).resolve()
    if (root/PENDING).exists():
        _plan(root)
        return {'state': 'interrupted', 'context_sha256': _context(root), 'can_current': False, 'can_previous': False}
    try:
        state = journal.inspect(root)['state']
        if state in ('current', 'legacy', 'pending', 'command_pending'):
            return None
    except FutureSchema:
        return None
    except (InputError, OSError, ValueError, KeyError, TypeError):
        pass
    token = _context(root)
    choices = {}
    for choice in ('current', 'previous'):
        try:
            project = _selected(root, choice)
            _future_and_seed(root, project)
            choices[choice] = True
        except (InputError, OSError, ValueError, KeyError, TypeError):
            choices[choice] = False
    return {'state': 'needed', 'context_sha256': token, 'can_current': choices['current'], 'can_previous': choices['previous']}


def guard(root):
    if (Path(root)/PENDING).exists():
        journal._error('Terminez la récupération du projet avant une nouvelle modification.', 'review_journal_pending')


def _prepare(root, project, choice, context):
    from . import projects
    from .worker_execution import publication
    originals = _inventory(root)
    seed = _future_and_seed(root, project)
    identifier = 'repair-'+uuid.uuid4().hex
    base = journal._safe(root, FOLDER)
    if not base.exists():
        base.mkdir()
        journal._sync(root)
    folder = base/identifier
    folder.mkdir()
    journal._sync(base)
    preserved = folder/'preserved'
    preserved.mkdir()
    for name in ('project.json', 'project.previous.json'):
        if (root/name).is_file():
            journal._exclusive(preserved/name, (root/name).read_bytes())
    candidate = folder/'new-journal'
    candidate.mkdir()
    identity = {'schema_version': 1, 'kind': 'ReviewJournalIdentity', 'journal_id': 'journal-'+uuid.uuid4().hex,
                'actor_id': 'actor-'+uuid.uuid4().hex, 'actor_declared': False,
                'recovery': {'schema_version': 1, 'kind': 'JournalRecoverySeed', 'repair_id': identifier,
                             'previous_journal_sha256': digest(originals), 'epochs': seed}}
    journal._exclusive(candidate/'identity.json', journal._json(identity))
    tx = 'tx-'+uuid.uuid4().hex
    staging = candidate/'transactions'/tx
    staging.mkdir(parents=True)
    request_id, origin = publication(root)
    request_id = request_id or 'repair-publication-'+uuid.uuid4().hex
    value = deepcopy(project)
    value.pop('review_journal', None)
    value['journal_recovery'] = {'schema_version': 1, 'kind': 'JournalRecovery', 'repair_id': identifier,
        'preserved_directory': str(preserved.relative_to(root)), 'original_context': context,
        'project_copy': choice, 'review_status': 'revalidation_required'}
    value['updated_utc'] = projects.stamp()
    after_epochs = {key: count+1 for key, count in seed.items()}
    value['review_journal'] = {'schema_version': 1, 'kind': 'ReviewJournalBinding', 'journal_id': identity['journal_id'],
        'transaction_id': tx, 'intent_sequence': 1, 'epochs': after_epochs}
    journal._validate_project(root, value)
    before_sha = _hash(root/'project.json')
    if before_sha is not None:
        journal._exclusive(staging/'before-0.json', (root/'project.json').read_bytes())
    after = journal._json(value)
    journal._exclusive(staging/'after-0.json', after)
    request_sha = digest({'repair': identifier, 'project': value, 'origin': origin})
    manifest = {'schema_version': 1, 'kind': 'ProjectPublication', 'transaction_id': tx, 'request_id': request_id,
        'request_sha256': request_sha, 'before_epochs': seed, 'after_epochs': after_epochs, 'expected_context': context,
        'files': {'project.json': {'before_sha256': before_sha, 'after_sha256': sha256(after).hexdigest(),
                                 'before_file': 'before-0.json' if before_sha else None, 'after_file': 'after-0.json'}}}
    if origin is not None:
        manifest['origin'] = origin
    journal._exclusive(staging/'manifest.json', journal._json(manifest))
    events = candidate/'events'
    events.mkdir()
    event = {'schema_version': 1, 'kind': 'ReviewJournalEvent', 'sequence': 1, 'previous_sha256': journal.ZERO,
             'utc': projects.stamp(), 'actor_id': identity['actor_id'], 'action': 'intent',
             'data': {'transaction_id': tx, 'request_id': request_id, 'request_sha256': request_sha, 'manifest_sha256': digest(manifest)}}
    event['sha256'] = digest(event)
    journal._exclusive(events/('000000000001-'+event['sha256']+'.json'), journal._json(event))
    journal._sync(candidate/'transactions')
    journal._sync(candidate)
    plan = {'schema_version': 1, 'kind': 'JournalRepairIntent', 'repair_id': identifier, 'project_copy': choice,
            'original_context': context, 'original_journal': originals, 'original_project_sha256': before_sha,
            'original_previous_sha256': _hash(root/'project.previous.json'), 'new_journal_id': identity['journal_id'],
            'after_project_sha256': sha256(after).hexdigest(), 'epoch_seed': seed}
    journal._exclusive(folder/'intent.json', journal._json(plan))
    journal._sync(folder)
    journal._checkpoint('repair_prepared')
    if _context(root) != context:
        journal._error('Le projet a changé pendant la préparation ; copie conservée', 'review_journal_conflict')
    pointer = {'schema_version': 1, 'kind': 'JournalRepairPointer', 'directory': str(folder.relative_to(root)),
               'intent_sha256': _hash(folder/'intent.json')}
    journal._exclusive(root/PENDING, journal._json(pointer))
    journal._checkpoint('repair_intent')
    return plan, folder


def _resume(root, plan, folder):
    relative = str(folder.relative_to(root))
    preserved = journal._safe(root, relative+'/preserved')
    original = journal._safe(root, relative+'/preserved/review-journal')
    candidate = journal._safe(root, relative+'/new-journal')
    active = root/journal.FOLDER
    for name, expected in (('project.json', plan['original_project_sha256']), ('project.previous.json', plan['original_previous_sha256'])):
        if _hash(preserved/name) != expected:
            journal._error('Copie originale de récupération modifiée')
    if candidate.exists():
        if _hash(root/'project.json') != plan['original_project_sha256'] or _hash(root/'project.previous.json') != plan['original_previous_sha256']:
            journal._error('Le projet a changé depuis la préparation', 'review_journal_conflict')
        # Preserve the old tree intact, including every unknown/truncated byte.
        if not original.exists():
            if _inventory(root) != plan['original_journal']:
                journal._error('Le journal a changé depuis la préparation', 'review_journal_conflict')
            if active.exists():
                active.rename(original)
                journal._sync(root)
                journal._sync(preserved)
        elif active.exists():
            journal._error('Un autre journal occupe le projet', 'review_journal_conflict')
        journal._checkpoint('repair_original_preserved')
        candidate.rename(active)
        journal._sync(root)
        journal._sync(folder)
    if _inventory_tree(original) != plan['original_journal']:
        journal._error('Copie originale du journal modifiée')
    history = journal._history(root)
    expected_origin = {'schema_version': 1, 'kind': 'JournalRecoverySeed', 'repair_id': plan['repair_id'],
                       'previous_journal_sha256': digest(plan['original_journal']), 'epochs': plan['epoch_seed']}
    if history['identity'].get('recovery') != expected_origin:
        journal._error('Origine du nouveau journal modifiée')
    if history['identity']['journal_id'] != plan['new_journal_id']:
        journal._error('La récupération vise un autre journal', 'review_journal_conflict')
    current_sha = _hash(root/'project.json')
    if current_sha not in (plan['original_project_sha256'], plan['after_project_sha256']):
        journal._error('Le projet a changé depuis la préparation', 'review_journal_conflict')
    journal._checkpoint('repair_journal_installed')
    if history['pending']:
        journal._publish(root, history['pending'])
    if _hash(root/'project.json') != plan['after_project_sha256']:
        journal._error('Publication de récupération non confirmée')
    state = journal.inspect(root)
    if state['state'] != 'current' or any(state['epochs'][key] <= plan['epoch_seed'][key] for key in plan['epoch_seed']):
        journal._error('Nouvelle révocation non confirmée')
    completion = journal._safe(root, relative+'/complete.json')
    completed_value = {'schema_version': 1, 'kind': 'JournalRepairComplete', 'repair_id': plan['repair_id'],
                       'project_sha256': plan['after_project_sha256'], 'journal_id': plan['new_journal_id']}
    if not completion.exists():
        journal._exclusive(completion, journal._json(completed_value))
    elif journal._read(completion) != completed_value:
        journal._error('Fin de récupération modifiée')
    journal._checkpoint('repair_completed')
    (root/PENDING).unlink()
    journal._sync(root)
    from . import projects
    return projects.snapshot(root)


def repair(root, expected_context, project_copy='current'):
    from . import projects
    with projects.project_writer(root) as root:
        if not isinstance(expected_context, str) or not re.fullmatch('[a-f0-9]{64}', expected_context):
            raise InputError('Contexte de récupération incompatible', code='schema')
        if (root/PENDING).exists():
            plan, folder = _plan(root)
            if _context(root) != expected_context:
                journal._error('La récupération affichée a changé', 'review_journal_conflict')
            return _resume(root, plan, folder)
        project = _selected(root, project_copy)
        completed = project.get('journal_recovery', {})
        if (isinstance(completed, dict) and completed.get('original_context') == expected_context
                and completed.get('project_copy') == project_copy):
            # A lost final reply cannot start a second repair.
            state = journal.inspect(root)
            if state['state'] == 'current':
                return projects.snapshot(root)
        description = describe(root)
        if description is None or description['context_sha256'] != expected_context:
            journal._error('Le contexte de récupération a changé', 'review_journal_conflict')
        if not description['can_'+project_copy]:
            journal._error('Copie non récupérable ; fichiers conservés')
        plan, folder = _prepare(root, project, project_copy, expected_context)
        return _resume(root, plan, folder)
