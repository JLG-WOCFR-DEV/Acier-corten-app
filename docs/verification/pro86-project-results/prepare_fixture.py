"""Generate local browser data from two projects (same selected run index).

Usage: python prepare_fixture.py PROJECT_A PROJECT_B
The resulting large JSON is ignored by Git. No solver or project write.
"""
from pathlib import Path
import sys
from oxypanel.project_comparison import choices, compare
from oxypanel.mechanical_case import write_json

value = choices(sys.argv[1:])
selected = [{'path':p['path'], 'run_id':p['runs'][0]['id'], 'signature':p['runs'][0]['signature']}
            for p in value['projects']]
result = compare(*selected)
for i, project in enumerate(value['projects']):
    project['path'] = '/fixture/'+str(i)
write_json(Path('desktop/tests/projectResults.data.json'), {'choices':value, 'comparison':result})
