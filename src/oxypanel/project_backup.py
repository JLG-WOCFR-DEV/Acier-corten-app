"""Complete local project archives, verified before publication or restoration."""
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import stat
import tempfile
import shutil
import uuid
import zipfile

from .mechanical_case import file_digest
from .model import InputError

MAX_FILES = 20000
MAX_FILE_BYTES = 1024**3
MAX_TOTAL_BYTES = 4*1024**3
MAX_MANIFEST_BYTES = 8*1024**2
LOCKS = {'.writer.lock', '.running.lock'}


def _relative(name):
    if (not isinstance(name, str) or not name or '\\' in name or ':' in name or '\x00' in name
            or any(ord(c) < 32 for c in name)):
        raise InputError('Chemin de sauvegarde refusé')
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or '.' in name.split('/') or str(path) != name:
        raise InputError('Chemin de sauvegarde non local : '+name)
    return path


def _files(root):
    rows = {}
    folded = set()
    total = 0
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise InputError('Lien symbolique non sauvegardé : '+str(path.relative_to(root)))
        if path.is_dir():
            continue
        if path.name in LOCKS:
            continue
        if not path.is_file():
            raise InputError('Fichier spécial non sauvegardé : '+str(path))
        name = str(path.relative_to(root).as_posix())
        _relative(name)
        if name.casefold() in folded:
            raise InputError('Noms incompatibles avec une restauration insensible à la casse : '+name)
        folded.add(name.casefold())
        size = path.stat().st_size
        total += size
        if size > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES or len(rows) >= MAX_FILES:
            raise InputError('Projet trop volumineux pour cette sauvegarde bornée (4 Gio, 1 Gio/fichier, 20 000 fichiers)')
        rows[name] = path
    return rows


def _manifest(archive):
    items = archive.infolist()
    names = [item.filename for item in items]
    if len(items) > MAX_FILES+1 or len(set(names)) != len(names) or names.count('backup.json') != 1:
        raise InputError('Inventaire ZIP absent, dupliqué ou trop volumineux')
    total = 0
    folded = set()
    for item in items:
        _relative(item.filename)
        mode = item.external_attr >> 16
        if item.is_dir() or stat.S_IFMT(mode) not in (0,stat.S_IFREG) or item.flag_bits & 1:
            raise InputError('Entrée ZIP spéciale ou chiffrée refusée')
        if item.filename.casefold() in folded:
            raise InputError('Collision de noms dans la sauvegarde')
        folded.add(item.filename.casefold())
        limit = MAX_MANIFEST_BYTES if item.filename == 'backup.json' else MAX_FILE_BYTES
        if item.file_size > limit:
            raise InputError('Fichier ZIP trop volumineux')
        total += item.file_size
    known = {name.casefold() for name in names}
    directories = {}
    for name in names:
        for parent in PurePosixPath(name).parents:
            if str(parent) == '.':
                continue
            folded_parent = str(parent).casefold()
            if folded_parent in known or directories.get(folded_parent,str(parent)) != str(parent):
                raise InputError('Conflit fichier/dossier ou casse des chemins ZIP')
            directories[folded_parent] = str(parent)
    if total > MAX_TOTAL_BYTES+MAX_MANIFEST_BYTES:
        raise InputError('Sauvegarde décompressée trop volumineuse')
    try:
        manifest = json.loads(archive.read('backup.json'))
    except (ValueError,UnicodeError) as exc:
        raise InputError('Manifeste de sauvegarde illisible') from exc
    if (not isinstance(manifest,dict) or type(manifest.get('schema_version')) is not int
            or manifest['schema_version'] != 1 or manifest.get('kind') != 'AcierCortenProjectBackup'
            or not isinstance(manifest.get('files'),dict)):
        raise InputError('Version ou format de sauvegarde incompatible')
    files = manifest['files']
    if 'project/project.json' not in files or set(files) != set(names)-{'backup.json'}:
        raise InputError('Sauvegarde incomplète ou fichiers non annoncés')
    for name, record in files.items():
        if not name.startswith('project/') or len(PurePosixPath(name).parts)<2:
            raise InputError('Fichier hors du projet sauvegardé')
        if (not isinstance(record,dict) or type(record.get('bytes')) is not int or record['bytes'] < 0
                or record['bytes'] != archive.getinfo(name).file_size
                or not isinstance(record.get('sha256'),str) or len(record['sha256']) != 64
                or any(c not in '0123456789abcdef' for c in record['sha256'])):
            raise InputError('Empreinte ou taille invalide : '+name)
        if PurePosixPath(name).name in LOCKS:
            raise InputError('Verrou de processus présent dans la sauvegarde')
    return manifest


def _verify(archive, manifest, destination=None):
    for name, record in manifest['files'].items():
        target = destination/Path(*PurePosixPath(name).parts[1:]) if destination else None
        output = None
        try:
            if target:
                target.parent.mkdir(parents=True,exist_ok=True)
                output = target.open('xb')
            digest = hashlib.sha256()
            size = 0
            with archive.open(name) as source:
                while chunk := source.read(1024*1024):
                    size += len(chunk)
                    if size > record['bytes']:
                        raise InputError('Taille décompressée incohérente : '+name)
                    digest.update(chunk)
                    if output:
                        output.write(chunk)
            if size != record['bytes'] or digest.hexdigest() != record['sha256']:
                raise InputError('Fichier absent, tronqué ou modifié : '+name)
        finally:
            if output:
                output.close()


def inspect_backup(path):
    try:
        with zipfile.ZipFile(path) as archive:
            manifest = _manifest(archive)
            _verify(archive,manifest)
        return {'verified':True,'files':len(manifest['files']),
                'bytes':sum(row['bytes'] for row in manifest['files'].values()),
                'creator':manifest.get('creator'),'created_utc':manifest.get('created_utc'),
                'scope':'Intégrité de l’archive ; aucune qualification mécanique ajoutée.'}
    except (zipfile.BadZipFile,zipfile.LargeZipFile,RuntimeError) as exc:
        raise InputError('Archive de sauvegarde illisible : '+str(exc)) from exc


def backup_project(root, destination):
    from . import projects
    destination = Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise InputError('La sauvegarde de destination existe déjà')
    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        if destination.resolve().is_relative_to(root):
            raise InputError('Sauvegarder hors du dossier du projet')
        source_files = _files(root)
        destination.parent.mkdir(parents=True,exist_ok=True)
        handle, name = tempfile.mkstemp(prefix='.'+destination.name+'.',suffix='.partial',dir=destination.parent)
        os.close(handle)
        staging = Path(name)
        inventory = {}
        try:
            with zipfile.ZipFile(staging,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as archive:
                for relative, source in source_files.items():
                    entry = 'project/'+relative
                    digest = hashlib.sha256()
                    size = 0
                    with source.open('rb') as file, archive.open(entry,'w',force_zip64=True) as output:
                        while chunk := file.read(1024*1024):
                            size += len(chunk)
                            if size > MAX_FILE_BYTES:
                                raise InputError('Fichier agrandi pendant la sauvegarde')
                            digest.update(chunk)
                            output.write(chunk)
                    inventory[entry] = {'bytes':size,'sha256':digest.hexdigest()}
                if sum(row['bytes'] for row in inventory.values()) > MAX_TOTAL_BYTES:
                    raise InputError('Projet agrandi pendant la sauvegarde')
                manifest = {'schema_version':1,'kind':'AcierCortenProjectBackup',
                            'created_utc':datetime.now(timezone.utc).isoformat(),
                            'creator':{'application':'acier-corten-app','version':version('acier-corten-app'),
                                       'project_schema_version':project['schema_version']},
                            'files':inventory,'excluded_process_files':sorted(LOCKS)}
                archive.writestr('backup.json',json.dumps(manifest,ensure_ascii=False))
            if set(_files(root)) != set(source_files) or any(file_digest(file) != inventory['project/'+name]['sha256'] for name,file in source_files.items()):
                raise InputError('Le projet a changé pendant la sauvegarde ; recommencez après son arrêt')
            checked = inspect_backup(staging)
            # Hard-link publication refuses even a destination created concurrently.
            os.link(staging,destination)
            staging.unlink()
            return {**checked,'archive':str(destination),'sha256':file_digest(destination)}
        except Exception as exc:
            raise InputError(f'Sauvegarde interrompue : {exc}. Préparation conservée : {staging}') from exc


def restore_project(archive_path, destination):
    from . import projects
    destination = Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise InputError('Restaurer dans un nouveau dossier ; destination déjà présente')
    # Validate the entire archive before writing any project files.
    archive_sha = file_digest(archive_path)
    checked = inspect_backup(archive_path)
    destination.parent.mkdir(parents=True,exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.restoring-',dir=destination.parent))
    try:
        with zipfile.ZipFile(archive_path) as archive:
            manifest = _manifest(archive)
            _verify(archive,manifest,staging)
        _, restored_project = projects.load(staging)  # Future schemas and changed sources fail closed.
        if file_digest(archive_path) != archive_sha:
            raise InputError('Archive modifiée pendant la restauration')
        # Preserve every archive byte that publication will replace. History,
        # sources and artifacts stay in place; the active binding is new.
        from .review_journal import inspect as inspect_journal
        journal_before = inspect_journal(staging)
        if journal_before['state'] not in ('current', 'legacy'):
            raise InputError('La sauvegarde contient une écriture à reprendre. Copie conservée avant toute publication.',
                             code='review_journal_pending')
        preservation_name = '.restore-' + uuid.uuid4().hex
        preserved = staging / preservation_name
        preserved.mkdir()
        replaced = {}
        for filename in ('project.json', 'project.previous.json'):
            source = staging / filename
            if source.is_file():
                shutil.copyfile(source, preserved / filename)
                replaced[filename] = file_digest(source)
        (preserved / 'archive-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
        restored_project['restoration'] = {'schema_version': 1, 'kind': 'ProjectRestoration',
            'archive_sha256': archive_sha, 'preserved_directory': preservation_name,
            'replaced_files_sha256': replaced, 'review_status': 'revalidation_required'}
        projects.save(staging, restored_project, force_revoke=True, recovery=True)
        journal_after = inspect_journal(staging)
        if (journal_after['state'] != 'current' or any(journal_after['epochs'][key] <= journal_before['epochs'][key]
                                                   for key in ('cutting', 'dossier'))):
            raise InputError('Restauration sans nouvelle liaison de revue refusée', code='review_journal')
        if file_digest(archive_path) != archive_sha:
            raise InputError('Archive modifiée pendant la préparation restaurée')
        if destination.exists() or destination.is_symlink():
            raise InputError('La destination vient d’être créée ; elle reste intacte')
        staging.rename(destination)
        from .worker_execution import moved_root
        moved_root(staging, destination)
        # Opening performs the usual independent geometry/result checks and recovery diagnosis.
        return {**checked,'directory':str(destination),'archive':str(Path(archive_path).resolve()),'sha256':archive_sha,
                'preserved_directory':str(destination / preservation_name),
                'review_status':'revalidation_required', 'review_epochs':journal_after['epochs'],
                'message':'Projet restauré. Les anciennes revues restent historiques ; une nouvelle revue est nécessaire.'}
    except Exception as exc:
        raise InputError(f'Restauration interrompue : {exc}. Copie de préparation conservée : {staging}',
                         code=getattr(exc, 'code', None)) from exc
