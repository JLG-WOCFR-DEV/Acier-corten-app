"""Read a historical package and reject two altered copies with installed Python."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from oxypanel import releases
from oxypanel.mechanical import manifest
from oxypanel.mechanical_case import file_digest, read_json, write_json


prefix = Path('/home/legoussejerome/.local/opt/acier-corten')
identifier = releases.selected(prefix)
release = releases.verify(prefix, identifier)
python = prefix/'releases'/identifier/release['worker']
source = Path('artifacts/pro87-installed-2026-09-27-r2/package-moved').resolve()
before = {str(p.relative_to(source)): file_digest(p) for p in source.rglob('*') if p.is_file()}
rows = []
with tempfile.TemporaryDirectory(prefix='acier-pro110-') as scratch:
    for mutation in ('original', 'silhouette', 'inventory'):
        destination = Path(scratch)/mutation
        shutil.copytree(source, destination)
        if mutation == 'silhouette':
            (destination/'A/geometry.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
            manifest(destination)
        elif mutation == 'inventory':
            data = read_json(destination/'manifest.json')
            name = next(name for name in data['files'] if name.startswith('A/result/') and name.endswith('run.json'))
            del data['files'][name]
            write_json(destination/'manifest.json', data)
        run = subprocess.run([str(python), '-I', '-m', 'oxypanel.cli', 'comparison-inspect', '--package', str(destination)],
                             cwd=scratch, capture_output=True, text=True, timeout=30)
        assert run.returncode == (0 if mutation == 'original' else 2), run.stdout + run.stderr
        if mutation == 'original':
            assert json.loads(run.stdout)['status'] == 'verified'
        else:
            assert ('Silhouette' if mutation == 'silhouette' else 'Inventaire') in run.stdout + run.stderr
        rows.append({'case': mutation, 'exit_code': run.returncode, 'stdout': run.stdout, 'stderr': run.stderr})
after = {str(p.relative_to(source)): file_digest(p) for p in source.rglob('*') if p.is_file()}
assert before == after
write_json(Path(__file__).with_name('installed.json'), {
    'release': identifier, 'previous': releases.selected(prefix, 'previous'),
    'verified_worker_files': len(release['worker_files']), 'historical_files_unchanged': len(before), 'cases': rows})
print(identifier, 'installed checks passed; historical files unchanged:', len(before))
