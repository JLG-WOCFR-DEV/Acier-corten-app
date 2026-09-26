"""Exercise installed worker with isolated synthetic projects; no solver."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def main():
    python = Path(sys.argv[1]).absolute()  # Preserve the venv symlink.
    output = Path(sys.argv[2]).resolve()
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
    original = request('create_motif_draft', motif='preset-rounds')
    copy = request('duplicate_project', path=original['path'], expected_updated_utc=original['project']['updated_utc'], name='Variante 1 mm')
    config = copy['project']
    config['settings']['thickness_mm'] = 1
    config['mechanical']['material']['E_MPa'] = 180000
    request('configure', path=copy['path'], settings=config['settings'], mechanical=config['mechanical'], raster=config['raster'])
    def inventory():
        return {str(p.relative_to(output)):hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (output/'library').rglob('*') if p.is_file()}
    before = inventory()
    listed = request('list_drafts')['drafts']
    rows = {row['path']: row['summary'] for row in listed}
    assert len(rows) == 2
    a, b = rows[original['path']], rows[copy['path']]
    assert a['settings']['thickness_mm'] == 3 and b['settings']['thickness_mm'] == 1
    assert a['material']['E_MPa'] == 210000 and b['material']['E_MPa'] == 180000
    assert b['origin_name'] == original['project']['name'] and b['dirty']
    assert a['source_sha256'] == b['source_sha256']
    assert inventory() == before
    result = {'status':'passed','worker':str(python),'operations':operations,'listed_projects':len(rows),
              'thicknesses_mm':[a['settings']['thickness_mm'],b['settings']['thickness_mm']],
              'E_MPa':[a['material']['E_MPa'],b['material']['E_MPa']],
              'files_unchanged_by_listing':len(before),'solver_runs_started':0,'native_ui_recipe':False}
    (output/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
