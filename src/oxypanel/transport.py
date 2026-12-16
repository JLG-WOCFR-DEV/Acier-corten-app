"""Explicit SSH transport; no daemon, credentials or public listener created."""
from dataclasses import replace
from pathlib import Path
import io
import re
import shlex
import shutil
import subprocess
import tarfile
import threading
import uuid
from .mechanical_case import MechanicalCase,read_geometry,read_json,write_json,file_digest
from .mechanical import physical_digest,manifest
from .mechanical_study import verified_json
from .model import InputError


def pack_case(case_path,out):
    case,source=MechanicalCase.load(case_path)
    geometry=read_geometry(case,source)
    out=Path(out).resolve()
    out.mkdir(parents=True,exist_ok=False)
    name='source'+source.suffix.lower()
    shutil.copyfile(source,out/name)
    write_json(out/'case.json',replace(case,source=name,source_sha256=file_digest(source)).to_dict())
    manifest(out)
    return {'schema_version':1,'directory':str(out),'physical_sha256':physical_digest(case,geometry)}


def archive(folder):
    stream=io.BytesIO()
    folder=Path(folder)
    with tarfile.open(fileobj=stream,mode='w:gz') as tar:
        for path in sorted(folder.rglob('*')):
            if path.is_file():
                tar.add(path,arcname=str(path.relative_to(folder)),recursive=False)
    return stream.getvalue()


def extract(data,out,max_bytes=256*1024**2):
    out=Path(out)
    if len(data)>max_bytes:
        raise InputError('Archive trop volumineuse')
    names=set()
    total=0
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:*') as tar:
        for member in tar:
            relative=Path(member.name)
            total+=member.size
            if not member.isfile() or relative.is_absolute() or '..' in relative.parts or relative in names or len(names)>=10000 or total>max_bytes:
                raise InputError('Archive de transport non conforme')
            names.add(relative)
            target=out/relative
            if not target.resolve().is_relative_to(out.resolve()):
                raise InputError('Chemin hors du paquet')
            target.parent.mkdir(parents=True,exist_ok=True)
            if target.exists():
                raise InputError('Le paquet ne doit pas écraser un fichier existant')
            target.write_bytes(tar.extractfile(member).read())


def connection(path):
    return validate_connection(read_json(path))


def validate_connection(value):
    if not isinstance(value,dict):
        raise InputError('Configuration SSH objet requise')
    if set(value)!={'host','python'}:
        raise InputError('Connexion : seuls host (alias SSH) et python (chemin distant) sont acceptés')
    if not isinstance(value['host'],str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.@-]{0,127}',value['host']):
        raise InputError('Alias SSH invalide')
    if not isinstance(value['python'],str) or not value['python'] or '\n' in value['python'] or '\x00' in value['python']:
        raise InputError('Chemin Python distant invalide')
    return value


def drain_bounded(stream, limit):
    """Read a stream to EOF and keep only its last `limit` bytes."""
    if type(limit) is not int or isinstance(limit, bool) or limit < 1:
        raise InputError('Limite de journal invalide')
    kept = bytearray()
    while True:
        chunk = stream.read(8192)
        if not chunk:
            break
        kept.extend(chunk)
        if len(kept) > limit:
            del kept[:len(kept) - limit]
    return bytes(kept)


def run_captured(args, data=None, timeout=60, stderr_limit=32768):
    """Run a process, drain stderr completely, and keep a bounded tail.

    On timeout or a broken pipe the process is killed and waited for.
    """
    proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    box = {}

    def read_err():
        box['stderr'] = drain_bounded(proc.stderr, stderr_limit)

    thread = threading.Thread(target=read_err)
    thread.start()
    state = {'killed': False, 'finished': False}
    lock = threading.Lock()

    def stop():
        with lock:
            if state['finished']:
                return
            state['killed'] = True
            try:
                proc.kill()
            except OSError:
                pass

    timer = threading.Timer(timeout, stop)
    timer.start()
    try:
        try:
            if data is not None and proc.stdin is not None:
                proc.stdin.write(data)
            if proc.stdin is not None:
                proc.stdin.close()
            stdout = proc.stdout.read() if proc.stdout is not None else b''
        except Exception as exc:
            stop()
            thread.join(5)
            proc.wait(timeout=5)
            raise InputError(f'Processus interrompu : {exc}') from exc
        thread.join(timeout + 5)
        if thread.is_alive():
            stop()
            thread.join(5)
        try:
            returncode = proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            stop()
            returncode = proc.wait(timeout=5)
    finally:
        with lock:
            state['finished'] = True
        timer.cancel()
    stderr = box.get('stderr', b'')
    if returncode:
        detail = stderr.decode(errors='replace')[-2000:]
        if state['killed']:
            detail = (detail + ' Délai dépassé. Le processus a été arrêté.').strip()
        raise InputError('Connexion distante : ' + detail)
    return stdout


def ssh(config,action,job=None,solver=None,data=None,timeout=60):
    config=validate_connection(config)
    args=[config['python'],'-m','oxypanel.remote_worker',action]
    if job:
        args += ['--id',job]
    if solver:
        args += ['--solver',solver]
    command=shlex.join(args)
    return run_captured(['ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=15',
                         '--',config['host'],command], data, timeout)


def remote_submit(case_path,config_path,solver,out):
    if solver not in ('aster','calculix'):
        raise InputError('Solveur inconnu')
    config=connection(config_path)
    out=Path(out).resolve()
    out.mkdir(parents=True,exist_ok=False)
    packet=pack_case(case_path,out/'packet')
    job=uuid.uuid4().hex
    state={'schema_version':1,'id':job,'connection':config,'solver':solver,'physical_sha256':packet['physical_sha256'],
           'execution_status':'submission_pending','qualification_status':'not_evaluated'}
    write_json(out/'remote.json',state)
    try:
        import json
        probe=json.loads(ssh(config,'doctor'))
        if probe['host']['system']!='Linux' or solver=='aster' and probe['host']['architecture'] not in ('x86_64','amd64'):
            raise InputError('La cible doit être Linux ; Code_Aster exige x86 natif')
        if not probe['solvers'][solver]['available']:
            raise InputError('Solveur indisponible sur la cible distante')
        state['remote_capabilities']=probe
        response=json.loads(ssh(config,'start',job,solver,archive(out/'packet')))
        if response['id']!=job or response['physical_sha256']!=state['physical_sha256']:
            raise InputError('Réponse distante incompatible')
        state.update(execution_status=response['execution_status'])
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        state.update(execution_status='connection_interrupted_or_submission_unknown',reason=str(exc))
    write_json(out/'remote.json',state)
    return state


def remote_status(folder,fetch=False):
    import json
    folder=Path(folder).resolve()
    state=read_json(folder/'remote.json')
    config=state['connection']
    # Revalidate persisted connection data instead of trusting edited remote.json.
    if not re.fullmatch(r'[a-f0-9]{32}',state['id']):
        raise InputError('Identifiant de calcul distant invalide')
    try:
        response=json.loads(ssh(config,'status',state['id']))
        if response['id']!=state['id'] or response.get('physical_sha256')!=state['physical_sha256']:
            raise InputError('Résultat distant associé à un autre cas')
        state['execution_status']=response['execution_status']
        state['remote_status']=response
        state.pop('reason',None)
        if fetch and state['execution_status'] in ('completed','failed','cancelled','timed_out'):
            destination=folder/('result-'+uuid.uuid4().hex[:8])
            destination.mkdir()
            extract(ssh(config,'fetch',state['id'],timeout=120),destination)
            study=verified_json(destination,'study.json')
            if study['physical_sha256']!=state['physical_sha256']:
                raise InputError('Empreinte physique du résultat incompatible')
            state.update(result_directory=destination.name,numerical_status=study['numerical_status'])
    except (ValueError,OSError,subprocess.SubprocessError,tarfile.TarError) as exc:
        state.update(execution_status='connection_interrupted_or_submission_unknown',reason=str(exc))
    write_json(folder/'remote.json',state)
    return state
