"""Export a real existing project with the installed worker, then inspect a moved copy."""
import json
from pathlib import Path
import subprocess
import sys

from oxypanel.desktop_build import verify as verify_build
from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.releases import package_files, selected, verify

source=Path(__file__).resolve().parents[3]
out=Path(__file__).resolve().parent
prefix=Path(sys.argv[1]).absolute()
identifier=selected(prefix);proof=verify(prefix,identifier)
assert proof['worker_files']==package_files(source/'src/oxypanel')
verify_build(source,source/'desktop/src-tauri/target/debug/acier-corten-desktop')
runtime=prefix/'releases'/identifier
python=runtime/'lib/acier-corten/bin/python'
project=source/'artifacts/poids-contraintes-3d-project'
assert project.is_dir()
def snapshot():
    return {str(p.relative_to(project)):file_digest(p) for p in sorted(project.rglob('*')) if p.is_file()}
before=snapshot()
destination=source/'artifacts/pro94-review/export'
moved=source/'artifacts/pro94-review/moved'
assert not destination.exists() and not moved.exists(), 'Use a new output directory, never overwrite evidence'
request={'operation':'export_review','path':str(project),'destination':str(destination)}
process=subprocess.run([str(python),'-I','-m','oxypanel.desktop_worker'],input=json.dumps(request)+'\n',
    cwd=runtime,text=True,capture_output=True,check=True,timeout=120)
events=[json.loads(line) for line in process.stdout.splitlines()]
assert any(e['event']=='result' for e in events),events
assert not any(e['event']=='error' for e in events),events
destination.rename(moved)
command=[str(python),'-I','-m','oxypanel.cli','review-inspect','--package',str(moved)]
complete=subprocess.run(command,cwd=runtime,text=True,capture_output=True,check=True,timeout=60)
inspection=json.loads(complete.stdout)
assert inspection['status']=='verified' and inspection['qualification_status']=='not_evaluated'
# Remove only an exported copy; leave the real project and a recoverable document intact.
profile=moved/'workshop-profile.json'
saved_profile=profile.read_bytes();inventory_path=moved/'manifest.json';saved_inventory=inventory_path.read_bytes()
inventory=read_json(inventory_path)
try:
    profile.rename(moved.parent/'saved-workshop-profile.json')
    del inventory['files']['workshop-profile.json'];write_json(inventory_path,inventory)
    incomplete=subprocess.run(command,cwd=runtime,text=True,capture_output=True,timeout=60)
    assert incomplete.returncode==2 and 'Inventaire de revue incomplet' in incomplete.stderr
finally:
    (moved.parent/'saved-workshop-profile.json').rename(profile)
    inventory_path.write_bytes(saved_inventory)
assert profile.read_bytes()==saved_profile
subprocess.run(command,cwd=runtime,text=True,capture_output=True,check=True,timeout=60)
assert snapshot()==before
review=read_json(moved/'review.json')
summary={'release':identifier,'previous':selected(prefix,'previous'),'worker_files':len(proof['worker_files']),
    'source_inventory_matches':True,'desktop_build_receipt_verified':True,
    'exported_package':str(moved),'relocated_inspection':inspection,
    'missing_profile_exit_code':incomplete.returncode,'missing_profile_error':incomplete.stderr.strip(),
    'package_restored_and_verified':True,'source_project_files_unchanged':len(before),
    'material':review['material']['name'],'thickness_mm':review['settings']['thickness_mm'],
    'quantity':review['quantity'],'native_ui_recipe':False,'solver_runs_started':0}
(out/'installation.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,ensure_ascii=False,indent=2))
