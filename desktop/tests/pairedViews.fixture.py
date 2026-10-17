"""Owned cut panels for the paired-view UI check; never touches a user project."""
import json
from pathlib import Path
import tempfile

from oxypanel import projects, view3d


with tempfile.TemporaryDirectory(prefix='acier-paired-views-') as base:
    base = Path(base)
    source = base / 'paired-slots.svg'
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2760 1800">'
        '<path fill-rule="evenodd" d="M0 0H2760V1800H0Z '
        'M200 300H700V1500H200Z M1130 300L1630 900L1130 1500Z '
        'M2060 300H2560V800H2060Z M2060 1000H2560V1500H2060Z"/></svg>'
    )
    root = base / 'project'
    projects.new_project(root, source, {
        'panels': 3, 'panel_width_mm': 900, 'panel_height_mm': 1800,
        'gap_mm': 30, 'thickness_mm': 3,
    })
    snapshot = projects.analyze_project(root)
    scenes = [view3d.project_view(root, panel) for panel in (1, 2, 3)]
    target = Path(__file__).with_suffix('.json')
    target.write_text(json.dumps({'snapshot': snapshot, 'scenes': scenes}, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'fixture': str(target), 'panels': len(scenes), 'user_project_modified': False}))
