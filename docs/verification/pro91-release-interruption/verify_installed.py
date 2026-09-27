"""Installed CLI smoke test; destructive interruption tests use synthetic prefixes only."""
import json
from pathlib import Path
import subprocess
import sys

from oxypanel.desktop_build import verify as verify_build
from oxypanel.mechanical_case import file_digest
from oxypanel.releases import package_files, selected, verify

source=Path(__file__).resolve().parents[3]
out=Path(__file__).resolve().parent
prefix=Path(sys.argv[1]).absolute()
project=source/'artifacts/poids-contraintes-3d-project'
assert project.is_dir()
def snapshot():
    return {str(p.relative_to(project)):file_digest(p) for p in sorted(project.rglob('*')) if p.is_file()}
before=snapshot()
current=selected(prefix);previous=selected(prefix,'previous')
proof=verify(prefix,current)
assert proof['worker_files']==package_files(source/'src/oxypanel')
verify_build(source,source/'desktop/src-tauri/target/debug/acier-corten-desktop')
cli=prefix/'bin/acier-corten'
def run(command):
    process=subprocess.run([str(cli),command,'--prefix',str(prefix)],capture_output=True,text=True,timeout=30,check=True)
    return json.loads(process.stdout)
listed=run('installation-list')
assert listed['current']==current and listed['pending_activation'] is None
recovered=run('installation-recover')
assert recovered=={'recovery':None,'current':current,'previous':previous}
assert before==snapshot()
result={'release':current,'previous':previous,'worker_files':len(proof['worker_files']),
        'source_inventory_matches':True,'desktop_build_receipt_verified':True,
        'installed_cli_list_and_recover':'passed','current_and_previous_unchanged':True,
        'project_files_unchanged':len(before),'crash_tests':'synthetic prefixes only',
        'native_ui_recipe':False,'solver_runs_started':0}
(out/'installation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
