"""Refresh an existing browser demo from verified project results, without a solver run."""
import argparse
import json
from pathlib import Path
from oxypanel import projects
from oxypanel.settings_drafts import base_key
from oxypanel.view3d import project_view

parser=argparse.ArgumentParser()
parser.add_argument('--project',required=True)
parser.add_argument('--template',required=True)
parser.add_argument('--out',required=True)
args=parser.parse_args()
value=json.loads(Path(args.template).read_text())
snapshot=projects.snapshot(args.project)
value['settings_base_sha256']=base_key(value['project'])
value['settings_drafts']=[]
actual={run['id']:run for run in snapshot['runs']}
for run in value['runs']:
    source=actual[run['id']]
    if source['read_error'] or source['revision']!=run['revision']:
        raise ValueError('Démonstration et source vérifiée incompatibles')
    view=project_view(args.project,run['panel'],run['id'])
    if view['thickness_mm']!=run['data']['case']['thickness_mm']:
        raise ValueError('Épaisseur différente de la démonstration')
    value['preview_3d'][run['id']]=view
    # Keep only scalar physical inputs, no local file paths in the browser fixture.
    for key in ('support','loads','material','width_mm','height_mm'):
        run['data']['case'][key]=source['data']['case'][key]
Path(args.out).write_text(json.dumps(value,ensure_ascii=False,allow_nan=False))
print(json.dumps({'runs_refreshed':len(value['runs']),'solver_executions':0,'output':args.out}))
