"""Real worker replies, including the single-pixel island, for Effect and UI checks."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw
from oxypanel.desktop_worker import dispatch

records = []
with tempfile.TemporaryDirectory(prefix='acier-cleanup-contracts-') as directory:
    base = Path(directory)
    os.environ['XDG_DATA_HOME'] = str(base / 'data')

    def call(operation, **payload):
        request = {'operation': operation, **payload}
        with redirect_stdout(io.StringIO()):
            response = dispatch(request)
        records.append({'request': request, 'response': response})
        return response

    for resolution in (1, 2):
        source = base / f'image-{resolution}.png'
        image = Image.new('RGB', (200 * resolution, 100 * resolution), 'white')
        draw = ImageDraw.Draw(image)
        for x, y, w, h, metal in [(0, 0, 180, 100, True), (10, 10, 30, 20, False),
                                  (70, 40, 2, 2, False), (190, 10, 1, 1, True), (190, 20, 3, 3, True)]:
            draw.rectangle((x * resolution, y * resolution, (x + w) * resolution - 1,
                            (y + h) * resolution - 1), fill='black' if metal else 'white')
        image.save(source)
        current = call('new_project', path=str(base / f'project-{resolution}'), source=str(source),
                       settings={'panel_width_mm': 200, 'panel_height_mm': 100})
        current = call('analyze', path=current['path'])
        for raster in [{'threshold': 128, 'invert': False, 'dust_area_mm2': 10, 'smoothing_mm': .02, 'simplify_mm': .01},
                       {'threshold': 128, 'invert': False}]:
            current = call('configure', path=current['path'], settings=current['project']['settings'],
                           mechanical=current['project']['mechanical'], raster=raster)
            current = call('analyze', path=current['path'])
data = {'scope': 'real dispatcher and VTracer; temporary projects; no UI or solver',
        'records': records, 'snapshot': records[1]['response']}
if len(sys.argv) > 1:
    Path(sys.argv[1]).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
else:
    print(json.dumps(data, ensure_ascii=False))
