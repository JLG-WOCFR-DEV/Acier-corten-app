"""Pilot prefix. The application runtime does not use the developer checkout or its .venv."""
import argparse
import json
import platform
import shutil
import stat
import subprocess
import sys
from pathlib import Path

from .model import InputError

APP_VERSION = '0.1.0'
KIND = 'PilotInstall'


def runtime_paths(prefix):
    prefix = Path(prefix)
    return (
        prefix/'lib'/'acier-corten',
        prefix/'share'/'acier-corten',
        prefix/'bin'/'acier-corten',
        prefix/'bin'/'acier-corten-desktop',
        prefix/'bin'/'acier-corten-desktop.bin',
    )


def install_commands(source, prefix, base_python):
    source, prefix = Path(source), Path(prefix)
    venv = prefix/'lib'/'acier-corten'
    return [
        [str(base_python), '-m', 'venv', str(venv)],
        [str(venv/'bin'/'python'), '-m', 'pip', 'install', '--disable-pip-version-check', '--no-input',
         '-c', str(source/'requirements.lock'), f'{source}[mesh]'],
    ]


def component_notes(report):
    notes = []
    if not report.get('gmsh', {}).get('available'):
        notes.append('Gmsh est absent. L’import et l’analyse géométrique restent possibles. Le maillage et le calcul ne le sont pas. Aucun composant n’est téléchargé.')
    if not report.get('docker', {}).get('available'):
        notes.append('Docker est absent. Le diagnostic s’arrête là : aucune image n’est téléchargée.')
    for name, solver in report.get('solvers', {}).items():
        if solver.get('available'):
            continue
        reason = solver.get('reason') or 'indisponible'
        notes.append(f'{name} : {reason}. Le calcul n’est lancé que si cette image est déjà présente. Aucun téléchargement silencieux.')
    if not notes:
        notes.append('Gmsh et les images demandées répondent au diagnostic. Un calcul reste une action explicite.')
    return notes


def platform_record():
    system, machine = platform.system(), platform.machine()
    mac_arm = system == 'Darwin' and machine in ('arm64', 'aarch64')
    return {
        'observed_system': system,
        'observed_architecture': machine,
        'mac_arm_tested': mac_arm,
        'note': 'Mac ARM observé dans cette installation.' if mac_arm else
                'Mac ARM non testé : cette installation n’est pas un Mac ARM. Linux ARM n’est pas un Mac ARM.',
    }


def _reject_prefix(source, prefix):
    source, prefix = Path(source).resolve(), Path(prefix).resolve()
    venv = source/'.venv'
    if prefix == source or prefix == venv or (venv.exists() and prefix.is_relative_to(venv)):
        raise InputError('Le préfixe pilote ne peut pas être le dépôt ni son .venv de développement.')
    if source.is_relative_to(prefix):
        raise InputError('Le préfixe ne doit pas contenir le dépôt source.')
    return source, prefix


def _write_executable(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _launcher(kind):
    if kind == 'cli':
        return """#!/bin/sh
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
unset PYTHONPATH PYTHONHOME
exec "$root/lib/acier-corten/bin/python" -I -m oxypanel.cli "$@"
"""
    return """#!/bin/sh
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
if [ ! -x "$root/bin/acier-corten-desktop.bin" ]; then
  echo "Le binaire d'interface est absent de cette installation. L'analyse et le diagnostic restent disponibles avec acier-corten. Aucun composant n'est téléchargé." >&2
  exit 2
fi
export ACIER_CORTEN_PYTHON="$root/lib/acier-corten/bin/python"
unset PYTHONPATH PYTHONHOME
if [ "$(uname -s)" = Linux ]; then
  # Same defaults as scripts/start-desktop.sh, kept when the session already sets them. With DMA-BUF,
  # WebKitGTK crashed at start under Wayland and showed an empty surface under XWayland (GTX 1070).
  : "${GDK_BACKEND:=x11}"
  : "${WEBKIT_DISABLE_DMABUF_RENDERER:=1}"
  export GDK_BACKEND WEBKIT_DISABLE_DMABUF_RENDERER
fi
exec "$root/bin/acier-corten-desktop.bin" "$@"
"""


def install_pilot(source, prefix, base_python=None, run=None, desktop_binary=None):
    """Install a non-editable worker into prefix. Projects outside the runtime paths are left in place."""
    source, prefix = _reject_prefix(source, prefix)
    if (prefix/'share/acier-corten/manifest.json').exists():
        raise InputError('Préfixe direct déjà installé : réinstallation en place refusée. Utiliser un nouveau préfixe versionné avec oxypanel.releases.')
    base_python = Path(base_python or sys.executable)
    if not base_python.is_file():
        raise InputError(f'Interpréteur de construction introuvable : {base_python}. Le .venv de développement n’est pas deviné.')
    from .desktop_build import verify
    binary = Path(desktop_binary) if desktop_binary else source/'desktop'/'src-tauri'/'target'/'debug'/'acier-corten-desktop'
    desktop_receipt = verify(source, binary) if binary.is_file() else None
    if desktop_receipt is None and (desktop_binary or (prefix/'bin'/'acier-corten-desktop.bin').exists()):
        raise InputError('Binaire source absent : installation arrêtée pour ne pas conserver une ancienne interface.')
    run = run or subprocess.run
    prefix.mkdir(parents=True, exist_ok=True)
    for command in install_commands(source, prefix, base_python):
        completed = run(command, capture_output=True, text=True)
        if completed.returncode:
            detail = (completed.stderr or completed.stdout or '').strip()[-2000:]
            raise InputError(f'Installation arrêtée : {detail or completed.returncode}')
    venv_python = prefix/'lib'/'acier-corten'/'bin'/'python'
    metadata = run([str(venv_python), '-c', METADATA_PROGRAM], capture_output=True, text=True)
    if metadata.returncode:
        raise InputError('Inventaire des paquets illisible : ' + (metadata.stderr or '')[-1000:])
    inventory = json.loads(metadata.stdout)
    doctor = run([str(venv_python), '-m', 'oxypanel.cli', 'doctor'], capture_output=True, text=True)
    if doctor.returncode:
        raise InputError('Diagnostic d’installation refusé : ' + (doctor.stderr or '')[-1000:])
    report = json.loads(doctor.stdout)
    copied = False
    if binary.is_file():
        # Recheck after package installation, before publishing the interface.
        desktop_receipt = verify(source, binary)
        destination = prefix/'bin'/'acier-corten-desktop.bin'
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(binary, destination)
        destination.chmod(destination.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        copied = True
    _write_executable(prefix/'bin'/'acier-corten', _launcher('cli'))
    _write_executable(prefix/'bin'/'acier-corten-desktop', _launcher('desktop'))
    observed = platform_record()
    manifest = {
        'schema_version': 1, 'kind': KIND, 'app_version': APP_VERSION,
        'python': inventory['python'], 'worker': str(venv_python),
        'packages': inventory['packages'], 'components': component_notes(report),
        'doctor': {'gmsh': report.get('gmsh', {}).get('available'), 'docker': report.get('docker', {}).get('available'),
                   'solvers': {name: item.get('reason') for name, item in report.get('solvers', {}).items()}},
        'desktop_binary': copied, 'platform': observed,
        'desktop_build': desktop_receipt,
        'projects': 'Les projets restent dans leurs dossiers. Cette installation ne les déplace ni ne les efface.',
        'download': 'Aucun docker pull n’est exécuté. Une image absente est expliquée.',
    }
    share = prefix/'share'/'acier-corten'
    share.mkdir(parents=True, exist_ok=True)
    (share/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    (share/'LICENSES.txt').write_text(_license_text(inventory['packages']))
    return manifest


METADATA_PROGRAM = r'''
import importlib.metadata, json, platform
rows = []
for dist in importlib.metadata.distributions():
    meta = dist.metadata
    name = meta["Name"]
    if not name:
        continue
    rows.append({"name": name, "version": dist.version,
                 "license": meta.get("License-Expression") or meta.get("License") or "non indiquée dans les métadonnées"})
rows.sort(key=lambda item: item["name"].lower())
print(json.dumps({"python": platform.python_version(), "packages": rows}, ensure_ascii=False))
'''


def _license_text(packages):
    lines = [f'Acier Corten {APP_VERSION} — prototype expérimental, sans certification.',
             'Versions installées dans ce préfixe. Une licence absente des métadonnées n’est pas inventée.', '']
    for package in packages:
        lines.append(f'{package["name"]} {package["version"]} — {package["license"]}')
    return '\n'.join(lines) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description='Installe un préfixe pilote sans utiliser ensuite le .venv du dépôt.')
    parser.add_argument('prefix')
    parser.add_argument('--source', required=True)
    parser.add_argument('--base-python', default=sys.executable)
    parser.add_argument('--desktop-binary')
    args = parser.parse_args(argv)
    try:
        manifest = install_pilot(args.source, args.prefix, args.base_python, desktop_binary=args.desktop_binary)
    except (InputError, OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps({'prefix': str(Path(args.prefix).resolve()), 'worker': manifest['worker'],
                      'desktop_binary': manifest['desktop_binary'], 'mac_arm_tested': manifest['platform']['mac_arm_tested']},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
