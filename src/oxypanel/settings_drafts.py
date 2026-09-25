"""Recoverable editing copies; never mutate the saved project or a calculation."""
import json
import math
import re
from pathlib import Path
from . import projects
from .mechanical_case import digest, read_json, write_json, schema_of
from .model import InputError

SECTIONS = ('settings', 'mechanical', 'raster')


def values(project):
    return {key: project[key] for key in SECTIONS}


def base_key(project):
    return digest({'values': values(project), 'source': project['source']['sha256'],
                   'revision': project['active_revision']})


def _identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-f0-9-]{36}', value):
        raise InputError('Identifiant de saisie invalide', code='schema')
    return value


def _shape(value, template):
    if isinstance(template, dict):
        if not isinstance(value, dict) or set(value) != set(template):
            raise InputError('Structure de saisie incompatible', code='schema')
        for key in template:
            _shape(value[key], template[key])
    elif isinstance(template, list):
        if not isinstance(value, list) or len(value) != len(template):
            raise InputError('Vecteur de saisie incompatible', code='schema')
        for item, model in zip(value, template):
            _shape(item, model)
    elif value is None:
        if template is not None and (isinstance(template, bool) or not isinstance(template, (int, float))):
            raise InputError('Champ de saisie incomplet non numérique', code='schema')
    elif isinstance(value, bool):
        if not isinstance(template, bool):
            raise InputError('Booléen inattendu', code='schema')
    elif isinstance(value, (int, float)):
        if not math.isfinite(value) or (template is not None and (isinstance(template, bool) or not isinstance(template, (int, float)))):
            raise InputError('Nombre de saisie invalide', code='schema')
    elif isinstance(value, str):
        if len(value) > 8192 or (template is not None and not isinstance(template, str)):
            raise InputError('Texte de saisie invalide', code='schema')
    else:
        raise InputError('Type de saisie invalide', code='schema')


def _read(path, project):
    if path.stat().st_size > 131072:
        raise InputError('Copie de saisie trop volumineuse')
    data = read_json(path)
    schema_of(data, kind='SettingsDraft', version=1)
    if _identifier(data.get('id')) != path.stem:
        raise InputError('Identité de saisie incohérente')
    if type(data.get('sequence')) is not int or data['sequence'] < 1:
        raise InputError('Séquence de saisie invalide')
    if data.get('state') not in ('editing', 'dismissed') or not isinstance(data.get('saved_utc'), str):
        raise InputError('État de saisie invalide')
    if not isinstance(data.get('base_sha256'), str) or not re.fullmatch('[a-f0-9]{64}', data['base_sha256']):
        raise InputError('Base de saisie invalide')
    _shape(data.get('values'), values(project))
    return data


def list_drafts(root, project):
    folder = projects.local_file(Path(root), 'editing-drafts')
    result = []
    for path in sorted(folder.glob('*.json')) if folder.exists() else []:
        try:
            path = projects.local_file(Path(root), str(path.relative_to(root)))
            data = _read(path, project)
            if data['state'] == 'dismissed' or data['values'] == values(project):
                continue
            result.append({**data, 'status': 'recoverable' if data['base_sha256'] == base_key(project) else 'conflict'})
        except (InputError, OSError, ValueError, KeyError, TypeError) as exc:
            result.append({'id': path.stem, 'status': 'unreadable', 'reason': str(exc)})
    return sorted(result, key=lambda row: row.get('saved_utc', ''), reverse=True)


def save_draft(root, identifier, sequence, base, draft):
    identifier = _identifier(identifier)
    if type(sequence) is not int or sequence < 1:
        raise InputError('Séquence de saisie invalide', code='schema')
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        if base != base_key(project):
            raise InputError('Le projet enregistré a changé : copie de saisie non écrasée.', code='draft_conflict')
        _shape(draft, values(project))
        if len(json.dumps(draft, allow_nan=False)) > 65536:
            raise InputError('Copie de saisie trop volumineuse')
        folder = projects.local_file(root, 'editing-drafts')
        path = projects.local_file(root, 'editing-drafts/'+identifier+'.json')
        if path.exists():
            prior = _read(path, project)
            if prior['base_sha256'] != base or prior['state'] == 'dismissed':
                raise InputError('Cette session de saisie est fermée ou concerne une autre base.')
            if prior['sequence'] >= sequence:
                return {'saved': False, 'sequence': prior['sequence'], 'reason': 'older_or_duplicate'}
        data = {'schema_version': 1, 'kind': 'SettingsDraft', 'id': identifier, 'sequence': sequence,
                'base_sha256': base, 'values': draft, 'state': 'editing', 'saved_utc': projects.stamp()}
        folder.mkdir(exist_ok=True)
        write_json(path, data)
        return {'saved': True, 'sequence': sequence, 'saved_utc': data['saved_utc']}


def dismiss(root, identifier):
    identifier = _identifier(identifier)
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        path = projects.local_file(root, 'editing-drafts/'+identifier+'.json')
        if path.exists():
            data = _read(path, project)
            data['state'] = 'dismissed'
            write_json(path, data)
    return {'dismissed': identifier}
