"""Installed-worker correction/configuration acceptance; no solver or native UI."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import oxypanel
from oxypanel.mechanical_case import file_digest
from oxypanel.projects import build_case


def check(destination, forbidden):
    package = Path(oxypanel.__file__).resolve()
    if package.is_relative_to(Path(forbidden).resolve()):
        raise RuntimeError('Worker chargé depuis le dépôt')
    root = Path(destination).resolve()
    if root.exists():
        raise RuntimeError('Destination déjà utilisée ; preuves conservées')

    def worker(operation, **options):
        proc = subprocess.run([sys.executable, '-I', '-m', 'oxypanel.desktop_worker'],
                              input=json.dumps({'operation':operation, 'path':str(root), **options})+'\n',
                              text=True, capture_output=True, cwd=root.parent, timeout=60)
        event = json.loads(proc.stdout.splitlines()[-1])
        if proc.returncode or event['event'] != 'result':
            raise RuntimeError(f'{operation}: {event}')
        return event['data']

    worker('new_project_from_motif', motif='atelier-ramures')
    initial = worker('analyze')
    initial_source = initial['project']['source']
    original_path = root/initial_source['path']
    proposal = worker('propose_correction', panel=1, correction='simplify_contours', parameters={'tolerance_mm':.05})
    unchanged = worker('open_project')
    assert unchanged['project']['source'] == initial_source and not unchanged['runs']
    assert proposal['change_metrics']['boundary_deviation_mm'] <= .05+1e-9
    applied = worker('apply_correction', proposal=proposal['id'])
    assert applied['project']['source']['sha256'] != initial_source['sha256']
    assert applied['panels'][0]['dxf_roundtrip']['passed']
    assert applied['panels'][0]['metrics']['holes'] == initial['panels'][0]['metrics']['holes'] == 14
    project = applied['project']
    mechanical = {**project['mechanical'], 'aster_postprocessing':'force'}
    mechanical['mesh'] = {**mechanical['mesh'], 'size_source_policy':'background_field', 'local_size_mm':10}
    worker('configure', settings=project['settings'], mechanical=mechanical, raster=project['raster'])
    reopened = worker('open_project')
    assert reopened['project']['mechanical'] == mechanical
    case = build_case(root, 1)['case']
    assert case.aster_postprocessing == 'force' and case.mesh.size_source_policy == 'background_field'
    undone = worker('undo')
    assert undone['project']['source'] == initial_source
    redone = worker('redo')
    assert redone['project']['source']['sha256'] == applied['project']['source']['sha256']
    assert redone['panels'][0]['dxf_roundtrip']['passed'] and not redone['runs']
    assert file_digest(original_path) == initial_source['sha256']
    return {'status':'passed','installed_worker':str(package),'python':sys.executable,
            'operations':['open packaged Ramures','analyze','propose without applying','apply and DXF re-read',
                          'save/reopen FORCE and mesh policy','undo','redo'],
            'change_metrics':proposal['change_metrics'],'original_source_unchanged':True,
            'mechanical_settings_preserved':True,'solver_runs':0,'native_ui_tested':False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--forbid-root', required=True)
    args=parser.parse_args()
    print(json.dumps(check(args.out,args.forbid_root),ensure_ascii=False,indent=2))
