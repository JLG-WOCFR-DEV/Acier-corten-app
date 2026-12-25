"""Editable names and independent duplication of frozen thickness batches."""
from pathlib import Path
import shutil
import tempfile

from .mechanical_case import file_digest, read_json
from .model import InputError
from .site_conditions import fr


def _label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 120 or any(ord(c) < 32 for c in value):
        raise InputError('Nom requis : 1 à 120 caractères, sans caractères de contrôle')
    return value.strip()


def defaults(study):
    return {'name': 'Épaisseurs — panneau ' + str(study['panel']),
            'variants': {str(v['index']): f"Tôle {fr(v['thickness_mm'])} mm" for v in study['variants']}}


def _names(value, study):
    if not isinstance(value, dict) or set(value) != {'name', 'variants'} or not isinstance(value['variants'], dict):
        raise InputError('Noms de variantes invalides')
    if set(value['variants']) != {str(v['index']) for v in study['variants']}:
        raise InputError('Noms incohérents avec les variantes du lot')
    return {'name': _label(value['name']), 'variants': {key: _label(label) for key, label in value['variants'].items()}}


def load(directory, study):
    path = directory/'identity.json'
    if not path.exists():
        return {'schema_version': 1, 'kind': 'VariantIdentity', 'study_id': study['id'], 'version': 0,
                'cursor': 0, 'history': [defaults(study)], 'origin': {'source': None, 'parent_study_id': None}}
    if path.is_symlink() or path.stat().st_size > 512*1024:
        raise InputError('Identité du lot refusée')
    data = read_json(path)
    return validate(data,study)


def validate(data,study):
    if (not isinstance(data, dict) or data.get('schema_version') != 1 or data.get('kind') != 'VariantIdentity'
            or data.get('study_id') != study['id'] or type(data.get('version')) is not int or data['version'] < 0
            or not isinstance(data.get('history'), list) or not 1 <= len(data['history']) <= 256
            or type(data.get('cursor')) is not int or not 0 <= data['cursor'] < len(data['history'])
            or not isinstance(data.get('origin'), dict)):
        raise InputError('Identité ou historique du lot incompatible ; fichier conservé')
    for value in data['history']:
        _names(value, study)
    return data


def summary(directory, study):
    data = load(directory, study)
    return {**data['history'][data['cursor']], 'version': data['version'], 'origin': data['origin'],
            'can_undo': data['cursor'] > 0, 'can_redo': data['cursor']+1 < len(data['history'])}


def initial_data(directory, study, source=None, names=None, parent=None):
    data = load(directory, study)
    data['origin'] = {'source': source, 'parent_study_id': parent}
    if names is not None:
        data['history'] = [_names(names, study)]
    return data


def initialize(directory, study, source=None, names=None, parent=None):
    from .review_auxiliary import write
    root = directory.parent.parent
    data = initial_data(directory, study, source, names, parent)
    write(root, {str((directory/'identity.json').relative_to(root)): data})


def edit(root, identifier, expected_version, names=None, direction=None):
    from . import projects, variant_study as batches
    with projects.project_writer(root) as root:
        directory = batches._study_dir(root, identifier)
        study = batches._load_stored(directory)
        data = load(directory, study)
        if type(expected_version) is not int or expected_version != data['version']:
            raise InputError('Les noms ont changé : rouvrez le lot avant de réessayer', code='identity_conflict')
        if direction is not None:
            if type(direction) is not int or direction not in (-1, 1) or not 0 <= data['cursor']+direction < len(data['history']):
                raise InputError('Annuler/rétablir indisponible pour ces noms')
            data['cursor'] += direction
        else:
            value = _names(names, study)
            if value != data['history'][data['cursor']]:
                data['history'] = data['history'][:data['cursor']+1] + [value]
                if len(data['history']) > 256:
                    raise InputError('Historique des noms plein ; créer une copie indépendante')
                data['cursor'] += 1
        data['version'] += 1
        from .review_auxiliary import write
        write(root,{str((directory/'identity.json').relative_to(root)):data})
        result = projects.snapshot(root)
        result['variant_study_id'] = identifier
        return result


def duplicate(root, identifier):
    from . import projects, variant_study as batches
    from .review_package import verified_files
    with projects.project_writer(root) as root:
        directory = batches._study_dir(root, identifier)
        study = batches._load_stored(directory)
        if batches._running_held(directory):
            raise InputError('Attendre la fin du calcul avant de dupliquer le lot')
        identity = summary(directory, study)
        batches.validate_request(study['solver'], study['mode'], study['thicknesses_mm'])
        if ([v['thickness_mm'] for v in study['variants']] != study['thicknesses_mm']
                or [v['index'] for v in study['variants']] != list(range(1,len(study['variants'])+1))):
            raise InputError('Liste de variantes incohérente')
        inputs = directory/'inputs'
        files = dict(verified_files(inputs, read_json(inputs/'manifest.json')))
        required = {'geometry.wkt': study['inputs']['geometry_sha256'], 'base-case.json': study['inputs']['base_case_sha256']}
        required.update({v['case']: v['case_sha256'] for v in study['variants']})
        for name, expected in required.items():
            if name not in files or file_digest(files[name]) != expected:
                raise InputError('Entrée figée modifiée ou absente : ' + name)
        # Check semantic context too, before publishing a new batch.
        base, source = batches.MechanicalCase.load(files['base-case.json'])
        if source.resolve() != (inputs/'geometry.wkt').resolve():
            raise InputError('Source du cas hors des entrées figées')
        context, sha = batches._context(base, file_digest(source), study['solver'], study['mode'])
        if context != study['context'] or sha != study['context_sha256']:
            raise InputError('Contexte figé incohérent')
        for variant in study['variants']:
            case, geometry = batches.MechanicalCase.load(files[variant['case']])
            if (geometry.resolve() != (inputs/'geometry.wkt').resolve() or case.thickness_mm != variant['thickness_mm'] or file_digest(geometry) != required['geometry.wkt']
                    or batches._context(case, required['geometry.wkt'], study['solver'], study['mode'])[0] != context):
                raise InputError('Cas de variante incohérent')
        new_id = batches._identifier(root)
        staging = Path(tempfile.mkdtemp(prefix='.copy-', dir=root/'variant-studies'))
        (staging/'inputs').mkdir()
        for name in required:
            target = staging/'inputs'/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(files[name], target)
            if file_digest(target) != required[name]:
                raise InputError('Copie des entrées interrompue ; préparation conservée : '+str(staging))
        copied = batches.json_copy(study)
        copied.update(id=new_id, created_utc=batches.now(), execution_status='created', batch_complete=False,
                      numerical_status='per_variant', qualification_status='not_evaluated', reason=None, pid=None)
        for variant in copied['variants']:
            variant.update(status='pending', reason=None, attempts=[], active_attempt=None)
        copied['updated_utc'] = batches.now()
        batches.manifest(staging/'inputs')
        metadata = initial_data(staging, copied, identity['origin'].get('source'),
                                {'name': identity['name'][:112]+' — copie', 'variants': identity['variants']}, identifier)
        destination = root/'variant-studies'/new_id
        from .project_creation import _rename_noreplace
        _rename_noreplace(staging,destination)
        from .review_auxiliary import write
        batches._sync_evidence(destination/'inputs',root)
        write(root, {str((destination/'study.json').relative_to(root)):copied,
                     str((destination/'identity.json').relative_to(root)):metadata})
        result = projects.snapshot(root)
        result['variant_study_id'] = new_id
        return result
