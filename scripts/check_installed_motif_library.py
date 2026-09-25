"""Run with the installed Python and -I: no checkout imports or source assets."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

import oxypanel
from oxypanel.motif_catalog import CATALOG_PATH, read_catalog, open_motif
from oxypanel.motif_presets import open_preset
from oxypanel.privacy_trials import open_trial
from oxypanel.projects import analyze_project, load


def check(destination, forbidden):
    forbidden = Path(forbidden).resolve()
    module = Path(oxypanel.__file__).resolve()
    if module.is_relative_to(forbidden) or Path(CATALOG_PATH).resolve().is_relative_to(forbidden):
        raise RuntimeError('La bibliothèque provient encore du dépôt de développement')
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    catalog = read_catalog()
    records = []
    for entry in catalog['entries']:
        created = open_motif(destination/entry['id'], entry['id'])
        root, project = load(created['path'])
        copied = root/project['source']['path']
        if sha256(copied.read_bytes()).hexdigest() != entry['sourceSha256']:
            raise RuntimeError('Copie de motif différente : '+entry['id'])
        if created['runs'] or project['revisions']:
            raise RuntimeError('Ouvrir un motif ne doit pas démarrer une analyse ou un solveur')
        if project['source']['catalog']['id'] != entry['id']:
            raise RuntimeError('Provenance de motif perdue')
        records.append({'id': entry['id'], 'source_sha256': project['source']['sha256'], 'reopened': True})
    open_preset(destination/'legacy-preset', 'rounds')
    open_trial(destination/'legacy-trial', 'fronds')
    analysis = analyze_project(destination/'preset-rounds')
    if analysis['panels'][0]['metrics']['holes'] <= 0:
        raise RuntimeError('Analyse géométrique du preset installé incorrecte')
    command = [sys.executable, '-I', '-m', 'oxypanel.desktop_worker']
    result = subprocess.run(command, cwd=destination, text=True, capture_output=True,
                            input=json.dumps({'operation':'motif_catalog'})+'\n', check=True)
    event = json.loads(result.stdout.splitlines()[-1])
    if event != {'event':'result', 'data':catalog}:
        raise RuntimeError('Catalogue worker différent')
    # Exercise the actual desktop protocol and OS data directory from the wheel.
    environment = {**os.environ, 'XDG_DATA_HOME': str(destination/'user-data')}
    if sys.platform.startswith('linux'):
        created = subprocess.run(command, cwd=destination, env=environment, text=True, capture_output=True,
                                 input=json.dumps({'operation':'create_motif_draft', 'motif':'trial-fronds'})+'\n', check=True)
        draft_event = json.loads(created.stdout.splitlines()[-1])
        if draft_event['event'] != 'result' or draft_event['data']['runs']:
            raise RuntimeError('Création du brouillon installé incorrecte')
        listed = subprocess.run(command, cwd=destination, env=environment, text=True, capture_output=True,
                                input=json.dumps({'operation':'list_drafts'})+'\n', check=True)
        rows = json.loads(listed.stdout.splitlines()[-1])['data']['drafts']
        if len(rows) != 1 or rows[0]['path'] != draft_event['data']['path'] or rows[0]['state'] != 'ready':
            raise RuntimeError('Brouillon absent après redémarrage du worker')
        load(rows[0]['path'])
        options = {'thickness_mm': 1.5, 'density_kg_m3': 8000}
        configured = subprocess.run(command, cwd=destination, env=environment, text=True, capture_output=True,
                                    input=json.dumps({'operation':'create_motif_draft', 'motif':'atelier-canopee', 'options':options})+'\n', check=True)
        configured_event = json.loads(configured.stdout.splitlines()[-1])
        if configured_event['event'] != 'result':
            raise RuntimeError('Options de galerie refusées par le worker installé')
        configured_path = configured_event['data']['path']
        reopened = subprocess.run(command, cwd=destination, env=environment, text=True, capture_output=True,
                                  input=json.dumps({'operation':'open_project', 'path':configured_path})+'\n', check=True)
        reopened_data = json.loads(reopened.stdout.splitlines()[-1])['data']
        project = reopened_data['project']
        if any(project['settings'][key] != value for key,value in options.items()) or project['mechanical']['material']['density_kg_m3'] != options['density_kg_m3']:
            raise RuntimeError('Options de galerie perdues après réouverture')
        if reopened_data['runs'] or reopened_data['panels']:
            raise RuntimeError('Ouverture du motif : analyse ou calcul imprévu')
        analyzed = analyze_project(configured_path)
        reference = next(row['reference'] for row in catalog['entries'] if row['id']=='atelier-canopee')
        expected = reference['metalAreaMm2']*options['thickness_mm']*options['density_kg_m3']*1e-9
        actual = sum(row['metrics']['mass_kg'] for row in analyzed['panels'])
        if abs(actual-expected)>1e-8:
            raise RuntimeError('Masse de galerie différente après analyse installée')
        gallery_options = {'options':options,'mass_kg':actual,'panels':len(analyzed['panels']),'status':'passed'}
    return {'status':'passed', 'python':sys.version, 'worker':str(module), 'catalog':str(CATALOG_PATH),
            'forbidden_root':str(forbidden), 'examples':records, 'legacy_commands':'passed',
            'analysis':'round holes detected', 'worker_catalog':'passed',
            'managed_draft_protocol':'passed' if sys.platform.startswith('linux') else 'not_tested',
            'gallery_options':gallery_options if sys.platform.startswith('linux') else 'not_tested',
            'limits':['No native Tauri UI tested', 'No solver or Mac ARM validation']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--forbid-root', required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.out, args.forbid_root), ensure_ascii=False, indent=2))
