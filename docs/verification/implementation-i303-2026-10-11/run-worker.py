"""Replay the browser's physical controls through the real JSON-line worker."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw
from oxypanel.cutting_package import inspect_package

proof = Path(__file__).resolve().parent
repository = proof.parents[2]
checks, requests = [], []


def check(name, condition):
    assert condition, name
    checks.append(name)
    print(name, flush=True)


with tempfile.TemporaryDirectory(prefix='acier-i303-worker-') as directory:
    base = Path(directory)
    environment = {**os.environ, 'XDG_DATA_HOME': str(base / 'data')}

    def request(operation, refused=False, **payload):
        body = {'operation': operation, **payload}
        requests.append(body)
        completed = subprocess.run([str(repository / '.venv/bin/python'), '-I', '-u', '-m', 'oxypanel.desktop_worker'],
                                   input=json.dumps(body), text=True, capture_output=True, cwd=repository,
                                   env=environment, timeout=100)
        events = [json.loads(line) for line in completed.stdout.splitlines()]
        assert completed.returncode == (2 if refused else 0), (operation, events, completed.stderr)
        return next(e['data'] for e in events if e['event'] == ('error' if refused else 'result'))

    source = base / 'motif.png'
    image = Image.new('RGB', (200, 100), 'white')
    draw = ImageDraw.Draw(image)
    for x, y, w, h, metal in [(0, 0, 180, 100, True), (10, 10, 30, 20, False),
                              (70, 40, 2, 2, False), (190, 10, 1, 1, True), (190, 20, 3, 3, True)]:
        draw.rectangle((x, y, x + w - 1, y + h - 1), fill='black' if metal else 'white')
    image.save(source)
    original = source.read_bytes()
    current = request('new_project', path=str(base / 'project'), source=str(source),
                      settings={'panel_width_mm': 200, 'panel_height_mm': 100})
    root = current['path']
    baseline = request('analyze', path=root)
    check('single-pixel island recovered from the actual frozen mask',
          baseline['source_import']['contract']['preprocessing'][2]['normalization']['isolated_pixels_recovered'] == 1)
    browser = json.loads((proof / 'browser-configure-request.json').read_text())
    current = request('configure', **{k: v for k, v in browser.items() if k not in ('operation', 'path')}, path=root)
    check('browser parameters saved without pixel conversion and previous result marked stale',
          current['project']['raster'] == browser['raster'] and current['source_import']['state'] == 'stale')
    current = request('analyze', path=root)
    cleanup = current['source_import']['contract']['cleanup']
    check('10 square millimeters removed and both small holes kept',
          cleanup['stages'][0]['removed_area_mm2'] == 10 and cleanup['after']['components'] == 1
          and cleanup['after']['holes'] == 2 and current['source_import']['state'] == 'current')
    check('physical cleanup remains within the recorded cumulative area and contour budgets',
          cleanup['boundary_deviation_mm'] <= cleanup['limits']['boundary_deviation_mm']
          and cleanup['difference_area_mm2_after_dust'] <= cleanup['stages'][0]['after']['area_mm2'] * .001)
    exported = request('export_cutting_package', path=root, destination=str(base / 'dossier.zip'),
                       expected_revision=current['project']['active_revision'], quantity=1)
    package = inspect_package(base / 'dossier.zip')
    check('real workshop review package and DXF rereads pass',
          exported['archive_verified'] and all(r['svg']['passed'] and r['dxf']['passed'] for r in package['rereads']))
    (proof / 'exports').mkdir(exist_ok=True)
    shutil.copyfile(base / 'dossier.zip', proof / 'exports/dossier-nettoye.zip')
    (proof / 'source-import.json').write_text(json.dumps(current['source_import']['contract'], ensure_ascii=False, indent=2)+'\n')
    (proof / 'package-inspection.json').write_text(json.dumps(package, ensure_ascii=False, indent=2)+'\n')
    raster = {'threshold': 128, 'invert': False}
    current = request('configure', path=root, settings=current['project']['settings'],
                      mechanical=current['project']['mechanical'], raster=raster)
    current = request('analyze', path=root)
    check('returning to zero replays the input, restoring the exact original metrics',
          current['source_import']['contract']['cleanup']['after'] == baseline['source_import']['contract']['cleanup']['after'])
    current = request('set_import_framing', path=root, expected_updated_utc=current['project']['updated_utc'],
                      expected_source_sha256=current['project']['source']['sha256'],
                      options={'mode': 'pad', 'position_x': .5, 'position_y': .5, 'zoom': 1, 'margin': .1},
                      dimensions={'panel_width_mm': 200, 'panel_height_mm': 100, 'panels': 1, 'gap_mm': 0})
    current = request('configure', path=root, settings=current['project']['settings'],
                      mechanical=current['project']['mechanical'], raster={**raster, 'dust_area_mm2': .7})
    current = request('analyze', path=root)
    c = current['source_import']['contract']
    check('dust area follows the uniform physical scale after framing',
          abs(c['cleanup']['stages'][0]['removed_area_mm2'] - .64) < 1e-8
          and c['cleanup']['after']['components'] == 2 and c['physical_mapping']['mm_per_unit'] == .8)
    check('original bytes remain intact through thresholding, framing and cleanup',
          source.read_bytes() == original == (Path(root) / current['project']['source']['path']).read_bytes())
    before = (Path(root) / 'project.json').read_bytes()
    error = request('configure', refused=True, path=root, settings=current['project']['settings'],
                    mechanical=current['project']['mechanical'], raster={**raster, 'smoothing_mm': .2})
    check('out-of-range request refused before any project write',
          error['code'] == 'schema' and (Path(root) / 'project.json').read_bytes() == before)

(proof / 'backend-checks.json').write_text(json.dumps({'scope': 'real isolated JSON-line worker, VTracer and export rereads; no native UI or solver',
                                                     'checks': checks, 'passed': len(checks)}, ensure_ascii=False, indent=2)+'\n')
(proof / 'backend-requests.json').write_text(json.dumps(requests, ensure_ascii=False, indent=2)+'\n')
