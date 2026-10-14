"""Backend recipe, distinct from a native UI walkthrough and a human usability session."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,tempfile
from oxypanel.cutting_package import inspect_package
repo=Path(__file__).resolve().parents[3];proof=Path(__file__).resolve().parent
requests=[];checks=[]
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def check(name,condition):
    if not condition:raise AssertionError(name)
    checks.append(name);print(name,flush=True)
with tempfile.TemporaryDirectory(prefix='acier-u206-worker-') as temporary:
    base=Path(temporary);project=base/'project';destination=base/'dossier-exercice.zip'
    env={**os.environ,'XDG_DATA_HOME':str(base/'app-data')}
    def request(operation,expect_error=False,**payload):
        value={'operation':operation,**payload};requests.append(value)
        proc=subprocess.run([str(repo/'.venv/bin/python'),'-I','-u','-m','oxypanel.desktop_worker'],input=json.dumps(value),text=True,capture_output=True,env=env,cwd=repo,timeout=45)
        events=[json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        matching=[e['data'] for e in events if e['event']==('error' if expect_error else 'result')]
        assert matching and proc.returncode==(2 if expect_error else 0),(operation,proc.returncode,proc.stderr,events[-2:])
        return matching[-1]
    source=proof/'inputs/motif-a-relier.svg'
    created=request('new_project',path=str(project),source=str(source),settings={'panel_width_mm':900,'panel_height_mm':1800,'thickness_mm':3})
    check('import retains exact source bytes and physical dimensions',created['project']['source']['sha256']==digest(source) and created['project']['settings']['panel_width_mm']==900 and created['project']['settings']['panel_height_mm']==1800)
    analyzed=request('analyze',path=str(project));panel=analyzed['panels'][0]
    check('the exercise exposes a real disconnected-metal error',panel['geometry_status']=='rejected' and any(f['code']=='DISCONNECTED_METAL' and f['severity']=='error' for f in panel['findings']))
    revision=analyzed['project']['active_revision'];before=(project/'project.json').read_bytes()
    refused=request('export_cutting_package',expect_error=True,path=str(project),destination=str(destination),expected_revision=revision,quantity=2)
    check('blocked export creates no archive and preserves the project',not destination.exists() and (project/'project.json').read_bytes()==before)
    proposal=request('suggest_bridge',path=str(project),panel=1,center=[450,900],expected_revision=revision)
    check('suggested bridge stays an unapplied proposal',proposal['purpose']=='proposal_only_not_applied' and (project/'project.json').read_bytes()==before)
    applied=request('apply_correction',path=str(project),proposal=proposal['id'])
    check('explicit apply publishes a distinct source and analyzes it',applied['project']['source_cursor']==1 and applied['project']['source']['sha256']!=digest(source) and not applied['project']['dirty'])
    check('corrected metal has one connected component and reread DXF',applied['panels'][0]['metrics']['metal_components']==1 and applied['panels'][0]['geometry_status']!='rejected' and applied['panels'][0]['dxf_roundtrip']['passed'])
    check('the original imported source remains recoverable',digest(project/applied['project']['source_versions'][0]['path'])==digest(source))
    exported=request('export_cutting_package',path=str(project),destination=str(destination),expected_revision=applied['project']['active_revision'],quantity=2)
    manifest=inspect_package(destination)
    check('explicit export yields a verified ZIP with the expected revision and quantity',exported['archive_verified'] and manifest['revision']==applied['project']['active_revision'] and manifest['quantity_per_panel']==2 and len(manifest['panels'])==1)
    check('package retains review scope without manufacturing approval',manifest['purpose']=='review_and_quote_not_manufacturing_authorization' and manifest['workshop_status']!='confirmed')
    check('SVG and DXF rereads are present for the exported panel',all(r['svg']['passed'] and r['dxf']['passed'] for r in manifest['rereads']))
    copied=proof/'exports/dossier-exercice.zip';copied.parent.mkdir(exist_ok=True);shutil.copyfile(destination,copied)
    check('copied evidence archive still passes its inventory and hashes',inspect_package(copied)==manifest)
    (proof/'package-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    (proof/'backend-requests.json').write_text(json.dumps(requests,ensure_ascii=False,indent=2)+'\n')
    (proof/'backend-checks.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'scope':'real Python JSON-line worker and filesystem in temporary project; no native UI/dialog, browser or human session','original_sha256':digest(source),'package_sha256':digest(copied),'refusal':refused,'solvers_run':False},ensure_ascii=False,indent=2)+'\n')
