"""Read-only installed worker recipe; does not launch the native UI or solvers."""
import json
from pathlib import Path
import subprocess
import sys

from oxypanel.desktop_build import verify as verify_build
from oxypanel.releases import package_files, selected, verify

source = Path(__file__).resolve().parents[3]
prefix = Path(sys.argv[1]).absolute()
out = Path(__file__).resolve().parent
identifier = selected(prefix)
proof = verify(prefix, identifier)
assert proof['worker_files'] == package_files(source/'src/oxypanel')
root = prefix/'releases'/identifier
# Preserve the virtual environment interpreter path, including its final symlink.
process = subprocess.run([str(root/'lib/acier-corten/bin/python'), '-I', '-m', 'oxypanel.desktop_worker'],
                         input='{"operation":"doctor"}\n', cwd=root, text=True,
                         capture_output=True, timeout=90, check=True)
events = [json.loads(line) for line in process.stdout.splitlines()]
diagnostic = next(e['data'] for e in events if e['event'] == 'result')
identity = diagnostic['worker_runtime']
assert identity['state'] == 'verified'
assert identity['release_id'] == identifier
assert identity['package'] == str(root/proof['worker_package'])
assert identity['expected_desktop'] == str(root/'bin/acier-corten-desktop.bin')
verify_build(source, source/'desktop/src-tauri/target/debug/acier-corten-desktop')
(out/'installed-worker.json').write_text(json.dumps(diagnostic, ensure_ascii=False, indent=2)+'\n')
summary = {'release': identifier, 'previous': selected(prefix, 'previous'),
           'worker_files': len(proof['worker_files']), 'source_inventory_matches': True, 'build_receipt_verified': True,
           'installed_worker_diagnosis': 'passed', 'native_ui_recipe': False,
           'solver_runs_started': 0}
(out/'installation.json').write_text(json.dumps(summary, indent=2)+'\n')
print(json.dumps(summary, indent=2))
