"""Owned API snapshots for UI review; never approve a user's project."""
import json
import tempfile
from pathlib import Path
from copy import deepcopy

from oxypanel import projects, cutting_review, review_people
from oxypanel.mechanical_case import read_json, write_json, file_digest

base = Path(tempfile.mkdtemp(prefix='acier-cutting-review-ui-'))
source = base/'source.svg'
source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 310"><path fill-rule="evenodd" d="M0 0H620V310H0Z M30 30H70V70H30Z"/></svg>')
root = base/'project'
projects.new_project(root, source, {'panels':3,'panel_width_mm':200,'panel_height_mm':310,'gap_mm':10})
projects.analyze_project(root)
identities = review_people.describe(projects.load(root)[1])
review_people.update(root, identities['etag'], {'action':'create','name':'Auteur de recette'})
project = projects.load(root)[1]
revision = project['revisions'][-1]
report_file = root/revision['directory']/'report.json'
report = read_json(report_file)
report['panels'][1]['findings'].append({'code':'THIN_BRIDGE','severity':'warning','message':'Observation fictive pour la recette du dialogue, sans qualification atelier.'})
write_json(report_file, report)
revision['report_sha256'] = file_digest(report_file)
projects.save(root, project)
states = {'missing': projects.snapshot(root)}
review = states['missing']['cutting_review']
args = (review['context']['context_sha256'], review['epoch'], review['journal_id'])
for index, item in enumerate(review['items']):
    result = cutting_review.examine(root, *args, item['id'], True)
    if index == 0:
        states['partial'] = deepcopy(result)
states['ready'] = deepcopy(result)
# This is an owned backend fixture, not a human validation or a UI click.
states['accepted'] = cutting_review.accept(root, *args)
states['stale'] = projects.analyze_project(root)
target = Path(__file__).with_suffix('.json')
target.write_text(json.dumps(states,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'owned_project':str(root),'states':list(states),'approval_ui_clicked':False}))
