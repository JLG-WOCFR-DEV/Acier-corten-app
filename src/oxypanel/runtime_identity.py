"""Identify the running worker, independently of the installation's current pointer."""
from importlib import metadata
from pathlib import Path
import sys

import oxypanel
from .model import InputError
from .releases import ID, verify


def worker_identity():
    package = Path(oxypanel.__file__).resolve().parent
    environment = Path(sys.prefix).resolve()
    try:
        version = metadata.version('acier-corten-app')
    except metadata.PackageNotFoundError:
        version = None
    result = {'version': version, 'package': str(package), 'environment': str(environment),
              'executable': sys.executable, 'state': 'unversioned', 'release_id': None}
    # sys.executable can be a symlink to the system Python: resolving it would
    # lose the virtual environment. sys.prefix identifies the environment used.
    if environment.name != 'acier-corten' or environment.parent.name != 'lib':
        return result
    root = environment.parent.parent
    if root.parent.name != 'releases' or not ID.fullmatch(root.name):
        return result
    result.update(release_id=root.name, root=str(root), state='unverified')
    if not (root/'release.json').exists():
        result['detail'] = 'Manifeste de version absent ; installation possiblement en préparation.'
        return result
    try:
        proof = verify(root.parent.parent, root.name)
        if package != (root/proof['worker_package']).resolve():
            raise InputError('Le module Python chargé ne provient pas du paquet de cette version.')
        if version != proof['version']:
            raise InputError('La version du paquet chargé ne correspond pas au manifeste.')
        result['state'] = 'verified'
        if proof.get('desktop_binary') and 'bin/acier-corten-desktop.bin' in proof['files']:
            result['expected_desktop'] = str(root/'bin/acier-corten-desktop.bin')
    except (InputError, OSError, ValueError, KeyError, TypeError) as exc:
        result.update(state='invalid', detail=str(exc))
    return result
