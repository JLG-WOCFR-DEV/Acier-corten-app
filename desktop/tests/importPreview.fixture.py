"""Real transient requests/replies for Effect and the declared UI fixture."""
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
with tempfile.TemporaryDirectory(prefix='acier-preview-contracts-') as directory:
    base = Path(directory)
    os.environ['XDG_DATA_HOME'] = str(base / 'data')

    def call(operation, **payload):
        request = {'operation': operation, **payload}
        with redirect_stdout(io.StringIO()):
            response = dispatch(request)
        records.append({'request': request, 'response': response})
        return response

    source = base / 'image.png'
    image = Image.new('RGB', (200, 100), 'black')
    drawing = ImageDraw.Draw(image)
    drawing.rectangle((10, 10, 39, 29), fill='white')
    image.save(source)
    snapshot = call('new_project', path=str(base / 'project'), source=str(source),
                    settings={'panel_width_mm': 200, 'panel_height_mm': 100})

    def compare(raster=None):
        p = snapshot['project']
        return call('preview_import', path=snapshot['path'], expected_updated_utc=p['updated_utc'],
                    expected_source_sha256=p['source']['sha256'], expected_revision=p['active_revision'],
                    panel=1, settings=p['settings'], raster=raster or p['raster'])

    compare()
    snapshot = call('analyze', path=snapshot['path'])
    compare()
    compare({'threshold': 128, 'invert': True})
    compare({'threshold': 128, 'invert': False, 'smoothing_mm': .02, 'simplify_mm': .01})
data = {'scope': 'real dispatcher and VTracer, temporary projects, no UI or solver', 'records': records,
        'snapshot': snapshot, 'preview': records[3]['response'], 'request': records[3]['request']}
if len(sys.argv) > 1:
    Path(sys.argv[1]).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n')
else:
    print(json.dumps(data, ensure_ascii=False))
