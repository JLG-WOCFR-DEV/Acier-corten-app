"""Real JSON-line candidate publication, original retention and context refusals."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

from shapely.geometry import box
from shapely.ops import unary_union
from oxypanel.svg import write_svg, read_svg

proof = Path(__file__).resolve().parent
repository = proof.parents[2]
checks, requests = [], []

def check(name, condition):
    assert condition, name
    checks.append(name)
    print(name, flush=True)

with tempfile.TemporaryDirectory(prefix='acier-i306-worker-') as directory:
    base = Path(directory)
    env = {**os.environ, 'XDG_DATA_HOME': str(base / 'data')}
    def request(operation, refused=False, **fields):
        body = {'operation': operation, **fields}
        requests.append(body)
        completed = subprocess.run([str(repository / '.venv/bin/python'), '-I', '-u', '-m', 'oxypanel.desktop_worker'],
                                   input=json.dumps(body), text=True, capture_output=True, cwd=repository, env=env, timeout=100)
        events = [json.loads(line) for line in completed.stdout.splitlines()]
        assert completed.returncode == (2 if refused else 0), (operation, events, completed.stderr)
        return next(e['data'] for e in events if e['event'] == ('error' if refused else 'result'))
    def prepare(snapshot, normalize=False, refused=False):
        p=snapshot['project']
        return request('prepare_import_candidate', path=snapshot['path'], expected_updated_utc=p['updated_utc'],
                       expected_source_sha256=p['source']['sha256'], expected_revision=p['active_revision'],
                       settings=p['settings'], mechanical=p['mechanical'], raster=p['raster'], normalize_svg=normalize, refused=refused)
    def apply(snapshot, candidate, refused=False):
        p=snapshot['project']
        return request('apply_import_candidate', path=snapshot['path'], candidate=candidate['id'], candidate_sha256=candidate['sha256'],
                       expected_updated_utc=p['updated_utc'], expected_source_sha256=p['source']['sha256'], expected_revision=p['active_revision'], refused=refused)
    geometry=unary_union([box(0,0,100,100),box(90,45,320,55),box(102,45,108,85),box(106,75,170,85),box(150,65,170,85)])
    source=base/'master.svg'; write_svg(source, geometry,320,100)
    root=base/'project'
    current=request('new_project',path=str(root),source=str(source),settings={'panel_width_mm':100,'panel_height_mm':100,'panels':3,'gap_mm':10})
    current=request('analyze',path=str(root)); before=(root/'project.json').read_bytes()
    candidate=prepare(current)
    check('Preparing a checked candidate preserves the project pointer and previous revision', (root/'project.json').read_bytes()==before and len(candidate['before_panels'])==3)
    check('Connected master becomes a localized island only in the middle panel', geometry.geom_type=='Polygon' and candidate['after_panels'][1]['metrics']['metal_components']==2 and any(f['code']=='DISCONNECTED_METAL' and f['position_mm'] for f in candidate['after_panels'][1]['findings']))
    applied=apply(current,candidate)
    check('All three checked panel findings are persisted in the selected revision', len(applied['panels'])==3 and [p['findings'] for p in applied['panels']]==[p['findings'] for p in candidate['after_panels']] and applied['project']['active_revision']==candidate['revision']['id'])
    undone=request('undo',path=str(root)); redone=request('redo',path=str(root))
    check('Undo and redo select preserved revisions without additional revisions', undone['project']['active_revision']==current['project']['active_revision'] and redone['project']['active_revision']==applied['project']['active_revision'] and len(redone['project']['revisions'])==2)
    before=(root/'project.json').read_bytes(); error=apply(current,candidate,True)
    check('Stale application is refused without replacing the current project', error['code']=='import_preview_conflict' and (root/'project.json').read_bytes()==before)
    source=base/'editor.svg';source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="20cm" height="10cm" viewBox="0 0 100 100"><defs><path id="unused" d="M0 0H1V1Z"/></defs><rect width="100" height="100"/></svg>')
    current=request('new_project',path=str(base/'svg-project'),source=str(source),settings={'panel_width_mm':200,'panel_height_mm':100})
    normalized=prepare(current,True);applied=apply(current,normalized)
    selected=Path(applied['path'])/applied['project']['source']['path']
    check('Normalized SVG matches the explicit equivalent physical geometry', read_svg(selected,200,100,.15).symmetric_difference(box(50,0,150,100)).area<1e-7 and normalized['normalization']['roundtrip']['passed'])
    check('Original SVG bytes are preserved separately from the canonical source', (Path(current['path'])/current['project']['source']['path']).read_bytes()==source.read_bytes() and applied['project']['source']['path']!=current['project']['source']['path'])
    undone=request('undo',path=current['path']);redone=request('redo',path=current['path'])
    check('Normalization is reversible even when the original has no analyzed revision', undone['project']['source']==current['project']['source'] and undone['project']['active_revision'] is None and redone['project']['active_revision']==applied['project']['active_revision'])
    source=base/'ambiguous.svg';source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="200px" height="100px" viewBox="0 0 200 100"><rect width="200" height="100"/></svg>')
    current=request('new_project',path=str(base/'ambiguous-project'),source=str(source),settings={'panel_width_mm':200,'panel_height_mm':100})
    before=(Path(current['path'])/'project.json').read_bytes();error=prepare(current,True,True)
    check('Ambiguous physical units refuse normalization and preserve the project',error['code']=='svg_normalization_units' and (Path(current['path'])/'project.json').read_bytes()==before)
    (proof/'checked-candidate.json').write_text(json.dumps(candidate,ensure_ascii=False,indent=2)+'\n')
(proof/'backend-checks.json').write_text(json.dumps({'scope':'real isolated JSON-line workers, geometry and source files; no native UI or solver','passed':len(checks),'checks':checks},ensure_ascii=False,indent=2)+'\n')
(proof/'backend-requests.json').write_text(json.dumps(requests,ensure_ascii=False,indent=2)+'\n')
