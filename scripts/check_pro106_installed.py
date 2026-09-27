"""One bounded worker-level project recipe; original project remains unchanged."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import uuid

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/pro106-installed-2026-09-27'
SOURCE=ROOT/'artifacts/pro63-ramures-project-2026-09-25/project'
RELEASE=Path('/home/legoussejerome/.local/opt/acier-corten/releases/release-6849c8791e4748ce')
PYTHON=RELEASE/'lib/acier-corten/bin/python'


def hashes(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}


def main():
    OUT.mkdir(exist_ok=False)
    before=hashes(SOURCE); (OUT/'source-before.json').write_text(json.dumps(before,indent=2))
    reference=json.loads((ROOT/'artifacts/pro105-ramures-canonical-study-2026-09-27/case.json').read_text())
    protocol=json.loads((ROOT/'artifacts/pro105-ramures-canonical-study-2026-09-27/protocol.json').read_text())
    image=subprocess.run(['docker','image','inspect',protocol['image'],'--format','{{.Id}}'],capture_output=True,text=True,check=True,timeout=30).stdout.strip()
    assert image==protocol['image_id']
    steps=[]
    def request(operation,**payload):
        index=len(steps)+1
        req={'operation':operation,**payload}
        (OUT/f'{index:02d}-{operation}-request.json').write_text(json.dumps(req,ensure_ascii=False,indent=2))
        result=subprocess.run([str(PYTHON),'-I','-m','oxypanel.desktop_worker'],input=json.dumps(req),capture_output=True,text=True,cwd=RELEASE,timeout=2500)
        (OUT/f'{index:02d}-{operation}.jsonl').write_text(result.stdout)
        (OUT/f'{index:02d}-{operation}.stderr').write_text(result.stderr)
        events=[json.loads(line) for line in result.stdout.splitlines()]
        assert result.returncode==0 and events[-1]['event']=='result', events[-1]
        steps.append(operation)
        return events[-1]['data']
    request('backup_project',path=str(SOURCE),destination=str(OUT/'source.acier.zip'))
    project=OUT/'project'; request('restore_project',archive=str(OUT/'source.acier.zip'),destination=str(project))
    state=request('open_project',path=str(project)); old_history=copy.deepcopy(state['project']['history'])
    assert any(r.get('execution_status')=='failed' for r in old_history)
    saved=(project/'project.json').read_bytes()
    values={key:copy.deepcopy(state['project'][key]) for key in ('settings','mechanical','raster')}
    values['mechanical']['mesh']['contour_order']='canonical_v1'
    identifier=str(uuid.uuid4())
    request('save_settings_draft',path=str(project),id=identifier,sequence=1,base_sha256=state['settings_base_sha256'],values=values)
    reopened=request('open_project',path=str(project))
    row=next(d for d in reopened['settings_drafts'] if d['id']==identifier)
    assert row['status']=='recoverable' and row['values']==values
    assert (project/'project.json').read_bytes()==saved
    request('configure',path=str(project),**values)
    built=subprocess.run([str(PYTHON),'-I','-c',
        'import json,sys; from oxypanel.projects import build_case; print(json.dumps(build_case(sys.argv[1],1)["case"].to_dict()))',str(project)],
        cwd=RELEASE,capture_output=True,text=True,check=True,timeout=30)
    case=json.loads(built.stdout);(OUT/'built-case.json').write_text(json.dumps(case,indent=2))
    for key in ('width_mm','height_mm','thickness_mm','support','loads','material','mesh','resources','aster_postprocessing','source_sha256'):
        assert case[key]==reference[key], key
    (OUT/'attempt.json').write_text(json.dumps({'max_project_study_calls':1,'image_id':image,'release':RELEASE.name}))
    calculated=request('calculate',path=str(project),panel=1,solver='aster',study=True)
    assert calculated['project']['history'][:-1]==old_history
    latest=calculated['project']['history'][-1]
    assert latest['execution_status']=='completed' and latest['numerical_status']=='satisfactory',latest
    assert len(calculated['project']['history'])==len(old_history)+1
    reopened=request('open_project',path=str(project))
    shown=next(r for r in reopened['runs'] if r['id']==latest['id'])
    assert shown['current'] and shown['execution_status']=='completed'
    view=request('view_3d',path=str(project),panel=1,run_id=latest['id'])
    request('export_review',path=str(project),destination=str(OUT/'review'))
    after=hashes(SOURCE);assert before==after
    report={'release':RELEASE.name,'steps':steps,'source_files_unchanged':len(before),'draft_reopened_without_mutating_project':True,
        'old_history_unchanged':True,'new_calculation':latest,'view_keys':list(view),'native_ui_tested':False,'gpu_render_tested':False}
    (OUT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
