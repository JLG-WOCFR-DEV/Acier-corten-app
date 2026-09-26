"""Read a real reference project, duplicate into an isolated library, edit copy.

Usage: python verify_installed.py SOURCE INSTALLED_PYTHON OUTPUT_DIRECTORY
No solver is run. OUTPUT_DIRECTORY must not exist.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def inventory(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and p.name not in ('.writer.lock', '.running.lock')}


def main():
    source = Path(sys.argv[1]).resolve()
    # Keep the venv interpreter path: resolving its symlink loses the venv.
    python = Path(sys.argv[2]).absolute()
    output = Path(sys.argv[3]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    env = {**os.environ, 'XDG_DATA_HOME': str(output/'library')}
    operations = []

    def request(operation, **payload):
        operations.append(operation)
        run = subprocess.run([str(python), '-I', '-m', 'oxypanel.desktop_worker'],
                             input=json.dumps({'operation': operation, **payload})+'\n',
                             text=True, capture_output=True, cwd=output, env=env, timeout=120)
        if run.returncode:
            raise RuntimeError(run.stderr+run.stdout)
        return next(json.loads(line)['data'] for line in run.stdout.splitlines()
                    if json.loads(line).get('event') == 'result')

    before = inventory(source)
    original = request('open_project', path=str(source))
    copied = request('duplicate_project', path=str(source), name='Variante indépendante — essai 2 mm',
                     expected_updated_utc=original['project']['updated_utc'])
    destination = Path(copied['path'])
    assert destination.is_relative_to(output)
    assert copied['project']['history'] == original['project']['history']
    assert len(copied['runs']) > 0
    assert all(not run['read_error'] for run in copied['runs'])
    for relative, sha in before.items():
        if relative not in ('project.json', 'project.previous.json'):
            assert hashlib.sha256((destination/relative).read_bytes()).hexdigest() == sha
    config = copied['project']
    config['settings']['thickness_mm'] = 2
    config['mechanical']['material']['E_MPa'] = 180000
    changed = request('configure', path=str(destination), settings=config['settings'],
                      mechanical=config['mechanical'], raster=config['raster'])
    assert all(not row['current'] for row in changed['runs'])
    assert all(not row['read_error'] for row in changed['runs'])
    assert inventory(source) == before
    result = {'source': str(source), 'copy': str(destination), 'source_files_unchanged': len(before),
              'runs_preserved': len(copied['runs']), 'runs_marked_old_after_edit': len(changed['runs']),
              'operations': operations, 'solver_runs_started': 0, 'worker': str(python),
              'source_project_sha256': before['project.json'], 'status': 'passed'}
    (output/'summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
