"""Bounded, isolated solver execution with immutable output directories."""
import io
import re
import subprocess
import tarfile
import time
import uuid
from pathlib import Path

from .mechanical_case import Resources, file_digest, write_json
from .failure_diagnostics import solver_failure

ASTER = 'simvia/code_aster@sha256:4629a21a109309bb97fbdc27d750445cc869e151e2e2ed6290f69539614e4435'
CALCULIX = 'oxypanel-calculix:2.20'
IMAGES = {'aster': ASTER, 'calculix': CALCULIX}


def docker_architecture():
    return subprocess.run(['docker', 'info', '--format', '{{.Architecture}}'], capture_output=True, text=True,
                          check=True, timeout=15).stdout.strip()


def execute(folder, solver, resources=None, allow_emulation=False, *, solver_threads=1, large_calculix_dat=False):
    if solver not in IMAGES:
        raise ValueError('Solveur inconnu')
    resources = resources or Resources()
    if type(solver_threads) is not int or not 1 <= solver_threads <= max(1, int(resources.cpus)):
        raise ValueError('Nombre entier de threads requis, borné par le quota CPU')
    if solver != 'calculix' and solver_threads != 1:
        raise ValueError('Parallélisme expérimental réservé à CalculiX')
    environment = {'OMP_NUM_THREADS': str(solver_threads), 'OPENBLAS_NUM_THREADS': '1'}
    if solver == 'calculix':
        environment.update({key: str(solver_threads) for key in (
            'CCX_NPROC_STIFFNESS', 'CCX_NPROC_EQUATION_SOLVER', 'CCX_NPROC_RESULTS')})
    folder = Path(folder).resolve()
    dest = folder / solver
    # Never combine a fresh failed attempt with outputs from an earlier successful one.
    dest.mkdir(exist_ok=False)
    started = time.perf_counter()
    name = 'acier-corten-' + uuid.uuid4().hex
    meta = {'schema_version': 1, 'solver': solver, 'image': IMAGES[solver], 'execution_status': 'prepared',
            'completed_without_solver_error': False, 'container_return_code': None,
            'numerical_status': 'not_evaluated', 'qualification_status': 'not_evaluated',
            'resources': vars(resources), 'execution_environment': environment,
            'solver_threads_requested': solver_threads, 'status': 'experimental_run_not_engineering_validation'}
    launched = False
    try:
        inspected = subprocess.run(['docker', 'image', 'inspect', IMAGES[solver], '--format', '{{.Id}}'],
                                   capture_output=True, text=True, timeout=15)
        meta['image_id'] = inspected.stdout.strip() if isinstance(inspected.stdout,str) and inspected.returncode == 0 else None
        if solver == 'aster' and not allow_emulation and docker_architecture() not in ('amd64', 'x86_64'):
            raise RuntimeError('Code_Aster requiert ici un moteur Docker Linux x86 natif. Aucun remplacement automatique du solveur.')
        chosen = ['panel.inp'] if solver == 'calculix' else ['panel.comm', 'panel.mail', 'panel.export']
        meta['input_sha256'] = {key: file_digest(folder/key) for key in chosen}
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w') as archive:
            for key in chosen:
                data = (folder/key).read_bytes()
                if key == 'panel.export':
                    lines = []
                    for line in data.decode().splitlines():
                        if line.startswith('F '):
                            fields = line.split()
                            if len(fields) != 5 or Path(fields[2]).name != fields[2]:
                                raise ValueError('Chemin de fichier Code_Aster non local')
                            fields[2] = '/tmp/oxypanel/' + fields[2]
                            line = ' '.join(fields)
                        lines.append(line)
                    data = ('\n'.join(lines)+'\n').encode()
                member = tarfile.TarInfo(key)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        command = 'ccx panel' if solver == 'calculix' else 'source /opt/activate.sh && run_aster /tmp/oxypanel/panel.export'
        shell = ("ulimit -c 0; mkdir -p /tmp/oxypanel; cd /tmp/oxypanel; tar xf - || exit 2; { " + command +
                 f'; }} > {solver}.log 2>&1; result=$?; printf "%s" "$result" > process-exit.txt; '
                 "tar --exclude='core' --exclude='*.core' -cf - .")
        args = ['docker', 'run', '--rm', '--pull=never', '--name', name, '-i', '--network', 'none',
                '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--cpus', str(resources.cpus),
                '--memory', f'{resources.memory_mb}m']
        for key, value in environment.items():
            args += ['--env', f'{key}={value}']
        if solver == 'aster':
            args += ['--platform', 'linux/amd64']
        args += ['--entrypoint', '/bin/bash', IMAGES[solver], '-lc', shell]
        meta['execution_status'] = 'running'
        write_json(dest/'run.json', meta)
        launched = True
        completed = subprocess.run(args, input=stream.getvalue(), capture_output=True, timeout=resources.timeout_seconds)
        (dest/'docker.stderr').write_bytes(completed.stderr)
        if completed.returncode:
            if completed.returncode == 137:
                meta['resource_failure'] = 'container_killed_possible_memory_limit'
            raise RuntimeError(f'Docker ({completed.returncode}): {completed.stderr.decode(errors="replace")[-2000:]}')
        if len(completed.stdout) > 256 * 1024**2:
            raise RuntimeError('Archive de résultats supérieure à 256 Mio')
        names = set()
        with tarfile.open(fileobj=io.BytesIO(completed.stdout), mode='r:') as archive:
            for member in archive:
                if member.isdir():
                    continue
                relative = Path(member.name)
                member_limit = 192 if large_calculix_dat and solver == 'calculix' and relative == Path('panel.dat') else 128
                if (not member.isfile() or relative.is_absolute() or '..' in relative.parts or relative in names
                        or relative.name == 'run.json' or member.size > member_limit * 1024**2):
                    raise RuntimeError('Archive de résultats invalide')
                names.add(relative)
                if len(names) > 5000:
                    raise RuntimeError('Trop de fichiers de résultats')
                output = dest/relative
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(archive.extractfile(member).read())
        log = (dest/f'{solver}.log').read_text(errors='replace')
        code = int((dest/'process-exit.txt').read_text())
        diagnostics = re.findall(r'^\s*--- DIAGNOSTIC JOB\s*:\s*(\S+)\s*$', log, re.MULTILINE)
        ended = ('Job finished' in log if solver == 'calculix' else bool(diagnostics and diagnostics[-1] in ('OK', '<I>_OK')))
        required = ('panel.dat',) if solver == 'calculix' else ('aster-displacements.txt', 'aster-reactions.txt')
        missing = [key for key in required if not (dest/key).is_file() or not (dest/key).stat().st_size]
        complete = not missing
        success = bool(code == 0 and '*ERROR' not in log and ended and complete)
        meta.update(container_return_code=code, completed_without_solver_error=success,
                    execution_status='completed' if success else 'failed', diagnostic=diagnostics[-1] if diagnostics else None,
                    warnings=[line.strip()[:300] for line in log.splitlines() if '*WARNING' in line or '<A>' in line][:50])
        if not success:
            meta['failure_diagnostic'] = solver_failure(solver, log, code, missing)
            meta['reason'] = meta['failure_diagnostic']['message']
    except subprocess.TimeoutExpired as exc:
        meta.update(execution_status='timed_out', reason=f'Délai de {resources.timeout_seconds:g} s dépassé')
        (dest/'docker.stderr').write_bytes(exc.stderr or b'')
    except KeyboardInterrupt:
        meta.update(execution_status='cancelled', reason='Annulé par l’utilisateur')
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError, tarfile.TarError) as exc:
        meta.update(execution_status='failed', reason=str(exc))
    finally:
        if launched and meta['execution_status'] != 'completed':
            try:
                subprocess.run(['docker', 'rm', '-f', name], capture_output=True, timeout=15)
            except (OSError, subprocess.SubprocessError):
                meta['cleanup_warning'] = f'Verifier le conteneur {name}'
        meta['wall_seconds_including_container'] = time.perf_counter()-started
        write_json(dest/'run.json', meta)
    return meta
