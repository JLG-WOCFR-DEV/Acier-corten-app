"""Real JSON-line worker, unchanged project hashes and registered layer coordinates."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw

proof = Path(__file__).resolve().parent
repository = proof.parents[2]
checks, requests = [], []


def check(name, condition):
    assert condition, name
    checks.append(name)
    print(name, flush=True)


def tree(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(root).rglob('*') if p.is_file()}


with tempfile.TemporaryDirectory(prefix='acier-i305-worker-') as directory:
    base = Path(directory)
    env = {**os.environ, 'XDG_DATA_HOME': str(base / 'data')}

    def request(operation, refused=False, **payload):
        body = {'operation': operation, **payload}
        requests.append(body)
        completed = subprocess.run([str(repository / '.venv/bin/python'), '-I', '-u', '-m', 'oxypanel.desktop_worker'],
                                   input=json.dumps(body), text=True, capture_output=True, cwd=repository, env=env, timeout=100)
        events = [json.loads(line) for line in completed.stdout.splitlines()]
        assert completed.returncode == (2 if refused else 0), (operation, events, completed.stderr)
        return next(e['data'] for e in events if e['event'] == ('error' if refused else 'result'))

    source = base / 'motif.png'
    image = Image.new('RGB', (200, 100), 'black')
    ImageDraw.Draw(image).rectangle((10, 10, 39, 29), fill='white')
    image.save(source)
    current = request('new_project', path=str(base / 'project'), source=str(source),
                      settings={'panel_width_mm': 200, 'panel_height_mm': 100})
    root = current['path']

    def compare(snapshot=None, raster=None, panel=1, refused=False):
        snapshot = snapshot or current
        p = snapshot['project']
        return request('preview_import', refused=refused, path=root, expected_updated_utc=p['updated_utc'],
                       expected_source_sha256=p['source']['sha256'], expected_revision=p['active_revision'],
                       settings=p['settings'], raster=raster or p['raster'], panel=panel)

    before = tree(root)
    fresh = compare()
    check('preview before first analysis creates no revision or project file',
          not fresh['persisted'] and fresh['base_revision'] is None and tree(root) == before)
    current = request('analyze', path=root)
    before = tree(root)
    reused = compare()
    check('same inputs reuse the checked geometry without writing files', reused['reused_geometry'] and tree(root) == before)
    inverted = compare(raster={'threshold': 128, 'invert': True})
    check('draft polarity is previewed without saving the draft or replacing the revision',
          not inverted['reused_geometry'] and inverted['cleanup']['after']['area_mm2'] == 600 and tree(root) == before)
    mask_node = next(e for e in ET.fromstring(inverted['layers']['mask_svg']).iter() if e.tag.endswith('image'))
    source_node = next(e for e in ET.fromstring(inverted['layers']['source_svg']).iter() if e.tag.endswith('image'))
    with Image.open(io.BytesIO(base64.b64decode(mask_node.get('href').split(',')[1]))) as mask:
        mask_pixels = (mask.getpixel((20, 20)), mask.getpixel((100, 50)))
    with Image.open(io.BytesIO(base64.b64decode(source_node.get('href').split(',')[1]))) as original:
        source_pixels = (original.getpixel((20, 20)), original.getpixel((100, 50)))
    check('real source and binary mask show the correct reversed pixel polarity in the same mapping',
          mask_pixels == ((0, 0, 0), (255, 255, 255)) and source_pixels == ((255, 255, 255), (0, 0, 0))
          and mask_node.get('transform') == source_node.get('transform'))
    (proof / 'checked-preview.json').write_text(json.dumps(reused, ensure_ascii=False, indent=2)+'\n')
    p = current['project']
    current = request('set_import_framing', path=root, expected_updated_utc=p['updated_utc'],
                      expected_source_sha256=p['source']['sha256'],
                      options={'mode': 'pad', 'position_x': .5, 'position_y': .5, 'zoom': 1, 'margin': .1},
                      dimensions={'panel_width_mm': 100, 'panel_height_mm': 100, 'panels': 3, 'gap_mm': 10})
    before = tree(root)
    panels = [compare(panel=p) for p in (1, 2, 3)]
    matrices = [next(e for e in ET.fromstring(p['layers']['source_svg']).iter() if e.tag.endswith('image')).get('transform') for p in panels]
    check('three panels keep uniform physical scale and exact interval offsets',
          matrices == ['matrix(0.8 0 0 0.8 80.0 10.0)', 'matrix(0.8 0 0 0.8 -30.0 10.0)', 'matrix(0.8 0 0 0.8 -140.0 10.0)'])
    check('all layer comparisons keep the persistent project byte-for-byte unchanged', tree(root) == before)
    previous = current
    settings = {**current['project']['settings'], 'profile_name': 'Profil de recette modifié'}
    current = request('configure', path=root, settings=settings, mechanical=current['project']['mechanical'],
                      raster=current['project']['raster'])
    before = tree(root)
    error = compare(snapshot=previous, refused=True)
    check('old supplier profile context is rejected without project writes',
          error['code'] == 'import_preview_conflict' and tree(root) == before)
    current_preview = compare()
    check('new supplier profile context has a distinct preview identity',
          current_preview['context_sha256'] != panels[0]['context_sha256'] and tree(root) == before)

(proof / 'backend-checks.json').write_text(json.dumps({'scope': 'real isolated JSON-line worker and VTracer; no native UI or solver',
                                                     'checks': checks, 'passed': len(checks)}, ensure_ascii=False, indent=2)+'\n')
(proof / 'backend-requests.json').write_text(json.dumps(requests, ensure_ascii=False, indent=2)+'\n')
