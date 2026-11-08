"""Read-only capability diagnostics; Gmsh is probed in a separate process."""
from concurrent.futures import ThreadPoolExecutor
import platform
import shutil
import subprocess
import sys

from .solver_runner import IMAGES
from .runtime_identity import worker_identity


def probe(args, timeout=15):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return {'available': result.returncode == 0, 'detail': (result.stdout if result.returncode == 0 else result.stderr).strip()[-1500:]}
    except (OSError, subprocess.SubprocessError) as exc:
        return {'available': False, 'detail': str(exc)}


def diagnose():
    result = {'schema_version': 1, 'python': {'version': platform.python_version(), 'executable': sys.executable,
              'supported': (3, 12) <= sys.version_info[:2] < (3, 15)}, 'host': {'system': platform.system(), 'architecture': platform.machine()}}
    result['worker_runtime'] = worker_identity()
    # Each probe may wait up to its timeout: Gmsh and the Docker chain run side by side, the images together.
    with ThreadPoolExecutor() as pool:
        gmsh = pool.submit(probe, [sys.executable, '-c', 'from oxypanel.mesh_worker import gmsh; gmsh.initialize(); print(gmsh.__version__); gmsh.finalize()'])
        docker = probe(['docker', 'info', '--format', '{{.OSType}}/{{.Architecture}}']) if shutil.which('docker') else {'available': False, 'detail': 'docker absent du PATH'}
        images = {solver: pool.submit(probe, ['docker', 'image', 'inspect', image, '--format', '{{.Os}}/{{.Architecture}} {{.Id}}'])
                  for solver, image in IMAGES.items()} if docker['available'] else {}
        result['gmsh'] = gmsh.result()
        images = {solver: future.result() for solver, future in images.items()}
    result['docker'] = docker
    result['solvers'] = {}
    for solver, image in IMAGES.items():
        image_probe = images[solver] if docker['available'] else {'available': False, 'detail': docker['detail']}
        state = {'image': image, 'available': False, 'reason': 'docker_unavailable', 'detail': image_probe['detail']}
        if docker['available']:
            state['reason'] = 'image_missing' if not image_probe['available'] else 'available'
            if solver == 'aster' and docker['detail'] not in ('linux/x86_64', 'linux/amd64'):
                state['reason'] = 'native_linux_x86_required'
            state['available'] = state['reason'] == 'available'
        result['solvers'][solver] = state
    result['ready_for_geometry'] = result['python']['supported']
    result['ready_for_meshing'] = result['python']['supported'] and result['gmsh']['available']
    result['qualification_status'] = 'not_evaluated'
    return result
