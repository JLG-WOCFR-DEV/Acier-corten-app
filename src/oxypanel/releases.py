"""Versioned local installations: prepare an independent runtime, then switch once."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib
import uuid

from .distribution import install_pilot, _reject_prefix, _write_executable
from .mechanical_case import file_digest, read_json, write_json
from .model import InputError

ID = re.compile(r'release-[0-9a-f]{16}\Z')
PENDING = 'activation-pending.json'


def package_files(root):
    return {str(p.relative_to(root)):file_digest(p) for p in sorted(root.rglob('*'))
            if p.is_file() and '__pycache__' not in p.parts and (p.suffix=='.py' or 'data' in p.relative_to(root).parts)}


@contextmanager
def locked(prefix):
    prefix=Path(prefix).resolve()
    prefix.mkdir(parents=True,exist_ok=True)
    with (prefix/'.releases.lock').open('a+') as handle:
        try:
            fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise InputError('Une installation ou activation est déjà en cours') from None
        try:
            yield prefix
        finally:
            fcntl.flock(handle,fcntl.LOCK_UN)


def release_dir(prefix,identifier):
    if not isinstance(identifier,str) or not ID.fullmatch(identifier):
        raise InputError('Identifiant de version invalide')
    base=Path(prefix).resolve()
    path=base/'releases'/identifier
    if path.is_symlink() or not path.resolve().is_relative_to(base):
        raise InputError('Version hors du préfixe')
    return path


def selected(prefix,name='current'):
    path=Path(prefix)/name
    if not path.exists() and not path.is_symlink():
        return None
    if not path.is_symlink():
        raise InputError(f'{name} doit être un sélecteur de version')
    target=Path(os.readlink(path))
    if len(target.parts)!=2 or target.parts[0]!='releases':
        raise InputError('Sélecteur hors du préfixe')
    release_dir(prefix,target.name)
    return target.name


def _local(root,relative):
    if not isinstance(relative,str) or Path(relative).is_absolute() or '..' in Path(relative).parts:
        raise InputError('Chemin de preuve de version invalide')
    path=root/relative
    if not path.resolve().is_relative_to(root.resolve()):
        raise InputError('Preuve hors de la version')
    return path


def verify(prefix,identifier):
    root=release_dir(prefix,identifier)
    data=read_json(root/'release.json')
    if (not isinstance(data,dict) or data.get('schema_version')!=1 or data.get('kind')!='AcierCortenRelease'
            or data.get('id')!=identifier or not isinstance(data.get('worker_files'),dict)
            or not isinstance(data.get('files'),dict) or not data['worker_files'] or not data['files']):
        raise InputError('Version incomplète ou incompatible')
    package=_local(root,data['worker_package'])
    if package_files(package)!=data['worker_files']:
        raise InputError('Worker modifié depuis son installation')
    for name,sha in data['files'].items():
        path=_local(root,name)
        if not path.is_file() or file_digest(path)!=sha:
            raise InputError('Composant installé modifié : '+name)
    if data.get('worker')!='lib/acier-corten/bin/python':
        raise InputError('Chemin Python de la version invalide')
    # A venv normally links its interpreter to the host Python. Track those bytes
    # explicitly instead of treating that expected link as a project-file escape.
    worker=root/data['worker']
    if not worker.is_file() or file_digest(worker)!=data.get('python_sha256'):
        raise InputError('Python de la version absent ou modifié')
    return data


def _pointer(prefix,name,identifier):
    path=prefix/('.'+name+'-'+uuid.uuid4().hex)
    path.symlink_to(Path('releases')/identifier)
    try:
        os.replace(path,prefix/name)
    finally:
        if path.is_symlink():
            path.unlink()


def _journal(prefix):
    path=prefix/PENDING
    if path.is_symlink():
        raise InputError('Journal de bascule externe ou inconnu, conservé')
    if not path.exists():
        return None
    data=read_json(path)
    if not isinstance(data,dict) or data.get('schema_version')!=1 or data.get('kind')!='AcierCortenActivation':
        raise InputError('Journal de bascule invalide, conservé')
    if set(data)!={'schema_version','kind','source','previous','target'}:
        raise InputError('Journal de bascule incomplet, conservé')
    for key in ('source','previous','target'):
        value=data[key]
        if value is None and key!='target':
            continue
        release_dir(prefix,value)
    if data['source']==data['target']:
        raise InputError('Journal de bascule incohérent, conservé')
    return data


def _write_journal(prefix,source,previous,target):
    temporary=prefix/('.activation-'+uuid.uuid4().hex+'.json')
    try:
        with temporary.open('x') as handle:
            json.dump({'schema_version':1,'kind':'AcierCortenActivation','source':source,
                       'previous':previous,'target':target},handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary,prefix/PENDING)
    finally:
        temporary.unlink(missing_ok=True)


def _recover(prefix):
    """Under the prefix lock, reconcile an interrupted process's two selectors."""
    journal=_journal(prefix)
    if journal is None:
        return None
    current=selected(prefix)
    previous=selected(prefix,'previous')  # Refuse foreign files before changing anything.
    if previous not in (journal['previous'],journal['source']):
        raise InputError('Sélecteur précédent différent du journal ; bascule conservée pour examen')
    if current==journal['target']:
        restored=journal['source'] if journal['source'] is not None else journal['previous']
        outcome='committed'
    elif current==journal['source']:
        restored=journal['previous']
        outcome='rolled_back'
    else:
        raise InputError('Sélecteur courant différent du journal ; bascule conservée pour examen')
    if previous!=restored:
        if restored is None:
            (prefix/'previous').unlink(missing_ok=True)
        else:
            _pointer(prefix,'previous',restored)
    (prefix/PENDING).unlink()
    return {'outcome':outcome,'current':current,'previous':restored}


def recover(prefix):
    with locked(prefix) as prefix:
        result=_recover(prefix)
        return {'recovery':result,'current':selected(prefix),'previous':selected(prefix,'previous')}


def _activate(prefix,identifier):
    recovery=_recover(prefix)
    data=verify(prefix,identifier)
    old=selected(prefix)
    previous=selected(prefix,'previous')
    warning=None
    if old!=identifier:
        _write_journal(prefix,old,previous,identifier)
        try:
            if old is not None:
                _pointer(prefix,'previous',old)
            _pointer(prefix,'current',identifier)  # Atomic commit point.
        except Exception:
            result=_recover(prefix)
            if result['outcome']!='committed':
                raise
            warning='Bascule effectuée malgré une erreur de retour ; sélecteurs réconciliés.'
        else:
            try:
                (prefix/PENDING).unlink()
            except OSError:
                warning='Version activée ; journal conservé. Exécuter recover avant la prochaine bascule.'
    return {'current':identifier,'previous':selected(prefix,'previous'),'version':data['version'],
            'recovery':recovery,'warning':warning,
            'projects':'Aucun fichier de projet modifié ; ouvrir une copie compatible après changement de version.'}


def activate(prefix,identifier=None):
    with locked(prefix) as prefix:
        recovery=_recover(prefix)
        identifier=identifier or selected(prefix,'previous')
        if not identifier:
            raise InputError('Aucune version précédente enregistrée')
        result=_activate(prefix,identifier)
        result['recovery']=recovery
        return result


def listing(prefix):
    prefix=Path(prefix).resolve()
    rows=[]
    for path in sorted((prefix/'releases').glob('release-*')):
        try:
            proof=verify(prefix,path.name)
            rows.append({'id':path.name,'version':proof['version'],'ready':True,'created_utc':proof['created_utc']})
        except (InputError,OSError,ValueError,KeyError) as exc:
            rows.append({'id':path.name,'ready':False,'reason':str(exc)})
    return {'prefix':str(prefix),'current':selected(prefix),'previous':selected(prefix,'previous'),
            'pending_activation':_journal(prefix),'releases':rows}


def _launcher(command):
    # Resolve the pointer once: a concurrent update cannot mix the two runtimes.
    return f'''#!/bin/sh
prefix=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
release=$(CDPATH= cd -- "$prefix/current" && pwd -P) || exit 2
exec "$release/bin/{command}" "$@"
'''


WORKER_PROBE = r'''
import importlib.metadata,json
from pathlib import Path
import oxypanel
from oxypanel.releases import package_files
root=Path(oxypanel.__file__).resolve().parent
print(json.dumps({'path':str(root),'version':importlib.metadata.version('acier-corten-app'),'files':package_files(root)}))
'''


def install(source,prefix,base_python=None,desktop_binary=None):
    source,prefix=_reject_prefix(source,prefix)
    with locked(prefix) as prefix:
        recovery=_recover(prefix)
        if (prefix/'lib/acier-corten').exists() or (prefix/'share/acier-corten/manifest.json').exists():
            raise InputError('Ancien préfixe direct conservé. Choisissez un nouveau préfixe versionné ; aucun déplacement automatique du Python.')
        if selected(prefix) is not None:
            active=verify(prefix,selected(prefix))
            candidate=Path(desktop_binary) if desktop_binary else source/'desktop/src-tauri/target/debug/acier-corten-desktop'
            if active.get('desktop_binary') and not candidate.is_file():
                raise InputError('Interface de remplacement absente ; la version graphique active est conservée')
        for command in ('acier-corten','acier-corten-desktop'):
            entry=prefix/'bin'/command
            if entry.is_symlink() or (entry.exists() and entry.read_text()!=_launcher(command)):
                raise InputError('Lanceur existant inconnu, conservé : '+str(entry))
        expected=package_files(source/'src/oxypanel')
        if not expected:
            raise InputError('Sources du worker absentes')
        expected_version=tomllib.loads((source/'pyproject.toml').read_text())['project']['version']
        identifier='release-'+uuid.uuid4().hex[:16]
        release=release_dir(prefix,identifier)
        # Build at its permanent path: virtual environments must never be moved afterward.
        release.mkdir(parents=True)
        try:
            manifest=install_pilot(source,release,base_python=base_python,desktop_binary=desktop_binary)
            if manifest['app_version']!=expected_version:
                raise InputError('Versions application et paquet incohérentes')
            if manifest['desktop_binary']:
                ui_version=json.loads((source/'desktop/package.json').read_text())['version']
                rust_version=tomllib.loads((source/'desktop/src-tauri/Cargo.toml').read_text())['package']['version']
                if ui_version!=expected_version or rust_version!=expected_version:
                    raise InputError('Versions interface/worker incohérentes')
            worker=Path(manifest['worker'])
            run=subprocess.run([str(worker),'-I','-c',WORKER_PROBE],cwd=release,capture_output=True,text=True)
            if run.returncode:
                raise InputError('Worker installé non vérifiable : '+run.stderr[-1200:])
            probe=json.loads(run.stdout)
            package=Path(probe['path'])
            if (probe['version']!=expected_version or probe['files']!=expected
                    or package_files(source/'src/oxypanel')!=expected or not package.is_relative_to(release)):
                raise InputError('Les sources du worker et le paquet installé ne concordent pas')
            tracked=['bin/acier-corten','bin/acier-corten-desktop','share/acier-corten/manifest.json','share/acier-corten/LICENSES.txt']
            if manifest['desktop_binary']:
                tracked.append('bin/acier-corten-desktop.bin')
            proof={'schema_version':1,'kind':'AcierCortenRelease','id':identifier,'version':expected_version,
                   'created_utc':datetime.now(timezone.utc).isoformat(),'worker':str(worker.relative_to(release)),
                   'python_sha256':file_digest(worker),
                   'worker_package':str(package.relative_to(release)),'worker_files':expected,
                   'files':{name:file_digest(release/name) for name in tracked},'desktop_binary':manifest['desktop_binary'],
                   'native_ui_tested':False,'compatibility':'Aucune migration de projet. Conserver les sauvegardes avant changement de version.'}
            write_json(release/'release.json',proof)
            verify(prefix,identifier)
            for command in ('acier-corten','acier-corten-desktop'):
                if not (prefix/'bin'/command).exists():
                    _write_executable(prefix/'bin'/command,_launcher(command))
            result=_activate(prefix,identifier)
            return {**result,'recovery':recovery or result['recovery'],'prefix':str(prefix),'worker':str(worker),'desktop_binary':manifest['desktop_binary']}
        except Exception as exc:
            try:
                active=selected(prefix)==identifier
            except (InputError,OSError):
                active=None
            state='Installation activée, finalisation interrompue' if active else 'Installation non activée' if active is False else 'État de l’activation non vérifiable'
            raise InputError(f'{state} : {exc}. Préparation conservée : {release}') from exc


def main(argv=None):
    parser=argparse.ArgumentParser(description='Installations versionnées et retour explicite, sans modification des projets.')
    sub=parser.add_subparsers(dest='operation',required=True)
    created=sub.add_parser('install')
    created.add_argument('--source',required=True)
    created.add_argument('--prefix',required=True)
    created.add_argument('--base-python',default=sys.executable)
    created.add_argument('--desktop-binary')
    listed=sub.add_parser('list')
    listed.add_argument('--prefix',required=True)
    recovered=sub.add_parser('recover')
    recovered.add_argument('--prefix',required=True)
    activated=sub.add_parser('activate')
    activated.add_argument('--prefix',required=True)
    activated.add_argument('--release',help='Sans valeur : précédente version')
    args=parser.parse_args(argv)
    try:
        if args.operation=='install':
            result=install(args.source,args.prefix,args.base_python,args.desktop_binary)
        elif args.operation=='list':
            result=listing(args.prefix)
        elif args.operation=='recover':
            result=recover(args.prefix)
        else:
            result=activate(args.prefix,args.release)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 0
    except (InputError,OSError,ValueError,KeyError) as exc:
        print(str(exc),file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
