"""Real candidate and publication responses; UI uses declared simulated transport."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile

from shapely.geometry import box
from shapely.ops import unary_union
from oxypanel.desktop_worker import dispatch
from oxypanel.svg import write_svg

with tempfile.TemporaryDirectory(prefix='acier-candidates-') as directory:
    base = Path(directory)
    os.environ['XDG_DATA_HOME'] = str(base / 'data')
    records = []
    def call(operation, **fields):
        request = {'operation': operation, **fields}
        with redirect_stdout(io.StringIO()):
            response = dispatch(request)
        # Protocol JSON turns tuples into arrays, as the real JSON-line worker does.
        row = json.loads(json.dumps({'request': request, 'response': response}))
        records.append(row)
        return row['response']

    source = base / 'master.svg'
    geometry = unary_union([box(0, 0, 100, 100), box(90, 45, 320, 55), box(102, 45, 108, 85),
                            box(106, 75, 170, 85), box(150, 65, 170, 85)])
    write_svg(source, geometry, 320, 100)
    initial = call('new_project', path=str(base / 'project'), source=str(source),
                   settings={'panel_width_mm': 100, 'panel_height_mm': 100, 'panels': 3, 'gap_mm': 10})
    snapshot = call('analyze', path=initial['path'])

    def prepare(snapshot, normalize=False):
        p = snapshot['project']
        return call('prepare_import_candidate', path=snapshot['path'], expected_updated_utc=p['updated_utc'],
                    expected_source_sha256=p['source']['sha256'], expected_revision=p['active_revision'],
                    settings=p['settings'], mechanical=p['mechanical'], raster=p['raster'], normalize_svg=normalize)
    prepared = prepare(snapshot)
    p = snapshot['project']
    applied = call('apply_import_candidate', path=snapshot['path'], candidate=prepared['id'],
                   candidate_sha256=prepared['sha256'], expected_updated_utc=p['updated_utc'],
                   expected_source_sha256=p['source']['sha256'], expected_revision=p['active_revision'])
    call('undo', path=snapshot['path'])
    call('redo', path=snapshot['path'])
    # A separate unmodified project supplies transient previews for the UI.
    preview_root = str(base / 'preview-project')
    preview_snapshot = call('new_project', path=preview_root, source=str(source), settings=initial['project']['settings'])
    preview_snapshot = call('analyze', path=preview_root)
    for panel in (1, 2, 3):
        p = preview_snapshot['project']
        call('preview_import', path=preview_root, expected_updated_utc=p['updated_utc'], expected_source_sha256=p['source']['sha256'],
             expected_revision=p['active_revision'], settings=p['settings'], raster=p['raster'], panel=panel)
    preview_candidate = prepare(preview_snapshot)
    p = preview_snapshot['project']
    preview_applied = call('apply_import_candidate', path=preview_root, candidate=preview_candidate['id'], candidate_sha256=preview_candidate['sha256'],
                           expected_updated_utc=p['updated_utc'], expected_source_sha256=p['source']['sha256'], expected_revision=p['active_revision'])
    source = base / 'editor.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="20cm" height="10cm" viewBox="0 0 100 100"><defs><path id="unused" d="M0 0H1V1Z"/></defs><rect width="100" height="100"/></svg>')
    svg_snapshot = call('new_project', path=str(base / 'svg-project'), source=str(source), settings={'panel_width_mm': 200, 'panel_height_mm': 100})
    svg_candidate = prepare(svg_snapshot, True)
    p = svg_snapshot['project']
    call('apply_import_candidate', path=svg_snapshot['path'], candidate=svg_candidate['id'], candidate_sha256=svg_candidate['sha256'],
         expected_updated_utc=p['updated_utc'], expected_source_sha256=p['source']['sha256'], expected_revision=None)
    data = {'records': records, 'snapshot': preview_snapshot, 'svg_snapshot': svg_snapshot,
            'candidate': preview_candidate, 'svg_candidate': svg_candidate, 'applied': preview_applied,
            'scope': 'real dispatcher, geometry, rechecks, undo/redo; simulated transport in browser, no solver'}
if len(sys.argv) > 1:
    Path(sys.argv[1]).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n')
else:
    print(json.dumps(data, ensure_ascii=False))
