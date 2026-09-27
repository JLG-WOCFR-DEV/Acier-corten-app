"""Export existing results with the installed worker; never starts a solver.

Usage: python verify_installed.py INSTALLED_PYTHON PROJECT_A PROJECT_B OUTPUT
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def main():
    python = Path(sys.argv[1]).absolute()  # Preserve the installed venv symlink.
    paths = [str(Path(value).resolve()) for value in sys.argv[2:4]]
    output = Path(sys.argv[4]).resolve()
    output.mkdir(parents=True, exist_ok=False)

    def inventory():
        return {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                for path in paths for p in Path(path).rglob('*') if p.is_file()}

    def request(operation, **payload):
        run = subprocess.run([str(python), '-I', '-m', 'oxypanel.desktop_worker'],
                             input=json.dumps({'operation': operation, **payload})+'\n',
                             text=True, capture_output=True, cwd=output, timeout=180)
        if run.returncode:
            raise RuntimeError(run.stdout+run.stderr)
        return next(json.loads(line)['data'] for line in run.stdout.splitlines()
                    if json.loads(line).get('event') == 'result')

    before = inventory()
    choices = request('project_result_choices', paths=paths)
    selected = []
    for project in choices['projects']:
        row = next(r for r in project['runs'] if r['usable'] and r['solver'] == 'aster')
        selected.append({'path': project['path'], 'run_id': row['id'], 'signature': row['signature']})
    exported = request('export_project_comparison', left=selected[0], right=selected[1],
                       destination=str(output/'package'))
    assert exported['inspection']['status'] == 'verified'
    moved = output/'package-moved'
    (output/'package').rename(moved)
    check = subprocess.run([str(python), '-I', '-m', 'oxypanel.cli', 'comparison-inspect',
                            '--package', str(moved)], text=True, capture_output=True,
                           cwd=output, timeout=180)
    (output/'inspection.log').write_text(check.stdout+check.stderr)
    if check.returncode:
        raise RuntimeError(check.stdout+check.stderr)
    inspected = json.loads(check.stdout)
    assert inspected['status'] == 'verified'
    data = json.loads((moved/'comparison.json').read_text())
    assert all(row['thickness_mm'] == 3 for row in data['results'])
    assert data['compatible'] and all(value == 0 for value in data['delta_b_minus_a'].values())
    assert inventory() == before
    assert not (moved/'INCOMPLETE').exists()
    summary = {'status': 'passed', 'worker': str(python), 'selections': selected,
               'inspection_after_move': inspected, 'files_unchanged': len(before),
               'calculated_thicknesses_mm': [row['thickness_mm'] for row in data['results']],
               'historical': [not row['current'] for row in data['results']],
               'package_bytes': sum(p.stat().st_size for p in moved.rglob('*') if p.is_file()),
               'package': str(moved), 'solver_runs_started': 0, 'native_ui_recipe': False,
               'limitation': 'Deux copies du même calcul réel : contrôle du transport, pas comparaison indépendante des solveurs.'}
    (output/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
