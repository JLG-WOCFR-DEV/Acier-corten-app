"""Installed protocol on a copy of a real project; all workshop declarations are fictitious."""
from pathlib import Path
import json
import subprocess
import sys
from oxypanel.releases import selected,verify,package_files
from oxypanel.desktop_build import verify as verify_build
from oxypanel.mechanical_case import file_digest,read_json

source=Path(__file__).resolve().parents[3];out=Path(__file__).resolve().parent
prefix=Path(sys.argv[1]).absolute();release=selected(prefix);proof=verify(prefix,release)
assert proof['worker_files']==package_files(source/'src/oxypanel')
verify_build(source,source/'desktop/src-tauri/target/debug/acier-corten-desktop')
runtime=prefix/'releases'/release;python=runtime/'lib/acier-corten/bin/python'
original=source/'artifacts/poids-contraintes-3d-project'
def inventory(root):return {str(p.relative_to(root)):file_digest(p) for p in root.rglob('*') if p.is_file()}
before=inventory(original)
root=source/'artifacts/pro96-workshop';root.mkdir(exist_ok=False)
def worker(operation,**values):
    process=subprocess.run([str(python),'-I','-m','oxypanel.desktop_worker'],
        input=json.dumps({'operation':operation,**values})+'\n',cwd=runtime,text=True,capture_output=True,timeout=120,check=True)
    return next(json.loads(line)['data'] for line in process.stdout.splitlines() if json.loads(line)['event']=='result')
copy=root/'project-copy'
worker('backup_project',path=str(original),destination=str(root/'original.zip'))
worker('restore_project',archive=str(root/'original.zip'),destination=str(copy))
copy_before=inventory(copy)
initial=worker('load_workshop_profile',path=str(copy))
profile=initial['profile'];profile['name']='Atelier FICTIF — recette PRO96'
profile['rules']['bridges'].update(value='8 mm, fixture de test uniquement',source='Document FICTIF PRO96',date='2026-09-27',confirmed_by='Personne FICTIVE',status='confirmed')
saved=worker('save_workshop_profile',path=str(copy),expected=initial['etag'],profile=profile)
assert saved['profile']['revision']==1 and saved['confirmed_count']==1 and saved['status']=='provisional'
assert worker('load_workshop_profile',path=str(copy))==saved
for name,sha in copy_before.items():assert file_digest(copy/name)==sha,name
archive=root/'with-workshop.zip';restored=root/'restored'
worker('backup_project',path=str(copy),destination=str(archive))
worker('restore_project',archive=str(archive),destination=str(restored))
assert worker('load_workshop_profile',path=str(restored))==saved
worker('export_review',path=str(restored),destination=str(root/'review'))
moved=root/'moved-review';(root/'review').rename(moved)
process=subprocess.run([str(python),'-I','-m','oxypanel.cli','review-inspect','--package',str(moved)],cwd=runtime,text=True,capture_output=True,check=True,timeout=60)
inspection=json.loads(process.stdout);review=read_json(moved/'review.json')
assert review['schema_version']==2 and review['supplier_profile_confirmed'] is False
assert review['workshop_profile_sha256']==saved['etag']
assert inspection['qualification_status']=='not_evaluated'
assert 'Document FICTIF PRO96' in (moved/'index.html').read_text()
assert inventory(original)==before
result={'release':release,'previous':selected(prefix,'previous'),'worker_files':len(proof['worker_files']),
 'source_inventory_matches':True,'desktop_build_receipt_verified':True,
 'installed_profile_saved_and_reopened':True,'backup_restoration_preserves_profile':True,
 'source_project_files_unchanged':len(before),'copied_existing_files_unchanged':len(copy_before),
 'exported_schema':review['schema_version'],'confirmed_rules':saved['confirmed_count'],'profile_status':saved['status'],
 'relocated_inspection':inspection,'package':str(moved),'native_ui_recipe':False,'solver_runs_started':0,
 'data_warning':'Every workshop declaration in this verification is fictitious.'}
(out/'installation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
