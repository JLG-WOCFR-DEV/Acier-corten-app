"""G7 — pilot prefix, explicit worker, and no silent solver download."""
import json
import os
import platform
import subprocess
from pathlib import Path

import pytest

from oxypanel.distribution import (component_notes, install_commands, install_pilot, platform_record, runtime_paths)
from oxypanel.mechanical_case import Resources
from oxypanel.model import InputError
from oxypanel.solver_runner import execute


def test_install_commands_copy_the_package_instead_of_editing_the_checkout(tmp_path):
    commands = install_commands(tmp_path/'source', tmp_path/'prefix', tmp_path/'python')
    pip = commands[1]
    assert '-e' not in pip and '--editable' not in pip
    assert str(pip[-1]).endswith('[mesh]')
    assert '-c' in pip


def test_the_development_venv_cannot_be_the_install_prefix(tmp_path):
    source = tmp_path/'repo'
    (source/'.venv').mkdir(parents=True)
    with pytest.raises(InputError, match='.venv'):
        install_pilot(source, source/'.venv', base_python=Path('/bin/sh'))
    with pytest.raises(InputError, match='dépôt'):
        install_pilot(source, source, base_python=Path('/bin/sh'))


def test_a_missing_solver_is_explained_and_not_described_as_downloaded():
    notes = component_notes({'gmsh': {'available': True}, 'docker': {'available': True},
                             'solvers': {'aster': {'available': False, 'reason': 'image_missing'},
                                         'calculix': {'available': True, 'reason': 'available'}}})
    assert any('image_missing' in note and 'téléchargement' in note for note in notes)


def test_this_machine_does_not_claim_a_mac_arm_run():
    record = platform_record()
    assert record['observed_system'] == platform.system()
    assert record['observed_architecture'] == platform.machine()
    if platform.system() != 'Darwin' or platform.machine() not in ('arm64', 'aarch64'):
        assert record['mac_arm_tested'] is False
        assert 'non testé' in record['note']


def test_runtime_paths_leave_a_project_directory_alone(tmp_path):
    prefix = tmp_path/'prefix'
    project = prefix/'projects'/'panneau'/'project.json'
    project.parent.mkdir(parents=True)
    project.write_text('{"schema_version": 1}')
    before = project.read_bytes()
    for path in runtime_paths(prefix):
        assert not project.is_relative_to(path)
    assert project.read_bytes() == before


def test_a_missing_image_is_not_downloaded(monkeypatch, tmp_path):
    from oxypanel import solver_runner
    calls = []

    def fake(args, **kwargs):
        calls.append(list(args))
        if args[:3] == ['docker', 'image', 'inspect']:
            return subprocess.CompletedProcess(args, 1, '', 'absent')
        if args[:2] == ['docker', 'info']:
            return subprocess.CompletedProcess(args, 0, 'x86_64\n', '')
        if args[:2] == ['docker', 'run']:
            assert '--pull=never' in args
            return subprocess.CompletedProcess(args, 125, b'', b'image absente')
        if args[:3] == ['docker', 'rm', '-f']:
            return subprocess.CompletedProcess(args, 0, '', '')
        raise AssertionError(args)

    monkeypatch.setattr(solver_runner.subprocess, 'run', fake)
    folder = tmp_path/'decks'
    folder.mkdir()
    (folder/'panel.inp').write_text('input')
    result = execute(folder, 'calculix', Resources(timeout_seconds=1))
    assert result['execution_status'] == 'failed'
    assert any(item[:2] == ['docker', 'run'] and '--pull=never' in item for item in calls)
    assert not any(len(item) > 1 and item[1] == 'pull' for item in calls)


@pytest.mark.skipif(os.environ.get('ACIER_CORTEN_PILOT') != '1', reason='Installation réelle demandée par ACIER_CORTEN_PILOT=1')
def test_pilot_prefix_imports_and_analyzes_without_the_developer_venv(tmp_path):
    source = Path(__file__).resolve().parents[1]
    prefix = tmp_path/'prefix'
    project_dir = prefix/'projects'/'conserve'
    project_dir.mkdir(parents=True)
    marker = project_dir/'note.txt'
    marker.write_text('projet conservé')
    before = marker.read_bytes()
    manifest = install_pilot(source, prefix, desktop_binary=source/'desktop'/'src-tauri'/'target'/'debug'/'acier-corten-desktop')
    assert manifest['worker'].startswith(str(prefix))
    assert '.venv' not in manifest['worker']
    assert any(package['name'].lower() == 'shapely' for package in manifest['packages'])
    assert (prefix/'share'/'acier-corten'/'LICENSES.txt').is_file()
    environment = {'PATH': '/usr/bin:/bin', 'HOME': str(tmp_path/'home'), 'PYTHONNOUSERSITE': '1', 'LANG': 'C.UTF-8'}
    (tmp_path/'home').mkdir()
    worker = prefix/'lib'/'acier-corten'/'bin'/'python'
    doctor = subprocess.run([str(worker), '-m', 'oxypanel.cli', 'doctor'], capture_output=True, text=True, env=environment, check=False)
    assert doctor.returncode == 0, doctor.stderr
    report = json.loads(doctor.stdout)
    assert report['python']['executable'] == str(worker)
    assert 'clones/Acier-corten-app/.venv' not in report['python']['executable']
    location = subprocess.run([str(worker), '-c', 'import oxypanel,inspect,json; print(json.dumps(inspect.getfile(oxypanel)))'],
                              capture_output=True, text=True, env=environment, check=True)
    assert json.loads(location.stdout).startswith(str(prefix))
    drawing = tmp_path/'motif.svg'
    drawing.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    created = subprocess.run([str(worker), '-c', CREATE, str(tmp_path/'projet'), str(drawing)],
                             capture_output=True, text=True, env=environment, check=False)
    assert created.returncode == 0, created.stderr
    view = json.loads(created.stdout)
    assert view['kind'] == 'geometry'
    assert 'stress' not in view
    assert marker.read_bytes() == before
    with pytest.raises(InputError, match='réinstallation en place refusée'):
        install_pilot(source, prefix, desktop_binary=source/'desktop'/'src-tauri'/'target'/'debug'/'acier-corten-desktop')
    assert marker.read_bytes() == before


CREATE = r'''
import json, sys
from oxypanel import projects
from oxypanel.view3d import project_view
root, source = sys.argv[1], sys.argv[2]
projects.new_project(root, source, {"panel_width_mm": 100, "panel_height_mm": 200})
projects.analyze_project(root)
print(json.dumps(project_view(root, 1), ensure_ascii=False))
'''


def test_the_installed_desktop_launcher_sets_the_display_defaults_of_the_development_launcher(tmp_path):
    # Recette of 17 December 2026 (D25): the installed launcher lacked the GDK_BACKEND and
    # WEBKIT_DISABLE_DMABUF_RENDERER defaults of scripts/start-desktop.sh; a direct start had shown an empty
    # surface and GBM errors on this machine (docs/verification/implementation-r0-2026-10-10).
    from oxypanel.distribution import _launcher
    root = tmp_path/'prefix'
    (root/'bin').mkdir(parents=True)
    launcher = root/'bin'/'acier-corten-desktop'
    launcher.write_text(_launcher('desktop'))
    binary = root/'bin'/'acier-corten-desktop.bin'
    binary.write_text('#!/bin/sh\necho "$GDK_BACKEND|$WEBKIT_DISABLE_DMABUF_RENDERER|$ACIER_CORTEN_PYTHON|$*"\n')
    fake = tmp_path/'fake-bin'
    fake.mkdir()
    uname = fake/'uname'
    for path in (launcher, binary, uname):
        path.touch()
        path.chmod(0o755)

    def start(system, **variables):
        uname.write_text(f'#!/bin/sh\necho {system}\n')
        environment = {'PATH': f'{fake}:/usr/bin:/bin', **variables}
        return subprocess.run([str(launcher), '--project', 'p'], capture_output=True, text=True, env=environment,
                              check=True).stdout.strip()

    python = str(root/'lib'/'acier-corten'/'bin'/'python')
    assert start('Linux') == f'x11|1|{python}|--project p'
    assert start('Linux', GDK_BACKEND='', WEBKIT_DISABLE_DMABUF_RENDERER='') == f'x11|1|{python}|--project p'
    assert start('Linux', GDK_BACKEND='wayland,x11', WEBKIT_DISABLE_DMABUF_RENDERER='0') == f'wayland,x11|0|{python}|--project p'
    assert start('Darwin') == f'||{python}|--project p'
