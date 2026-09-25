"""G2 reproduction and compatible-pair campaign.

Writes a new directory. Does not reuse an old result. A finished execution
with numerical_status not_converged is recorded; it is not turned into a pass.
"""
import argparse
import html
import subprocess
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import oxypanel
from oxypanel.doctor import diagnose
from oxypanel.mechanical import run_study
from oxypanel.mechanical_case import MechanicalCase, file_digest, read_geometry, read_json, write_json
from oxypanel.mechanical_study import compare_studies
from oxypanel.model import InputError

ROOT = Path(__file__).resolve().parents[1]
# Measured on 2026-09-22, variant-study-eff292578916. Magnitudes, not signed uz.
HISTORICAL_IF17 = {
    2.0: [(50.0, 6.17409e-06), (25.0, 5.43512e-06), (12.5, 4.95453e-06), (6.25, 4.83485e-06)],
    3.0: [(50.0, 1.82936e-06), (25.0, 1.6104e-06), (12.5, 1.46801e-06), (6.25, 1.43255e-06)],
}


def rectangle_wkt(width, height):
    return f'POLYGON ((0 0, {width:g} 0, {width:g} {height:g}, 0 {height:g}, 0 0))'


def outer_rectangle_error(geometry, width, height):
    tolerance = max(width, height) * 1e-6
    minx, miny, maxx, maxy = geometry.bounds
    error = max(abs(minx), abs(miny), abs(maxx - width), abs(maxy - height))
    if error > tolerance:
        return f'Contour extérieur ({minx}, {miny}, {maxx}, {maxy}) hors du rectangle {width:g} × {height:g} mm'
    return None


def code_provenance():
    # Installed packages and minimal images need neither Git nor a checkout.
    # Hash the code actually imported even when HEAD is known (it may be dirty).
    package = Path(oxypanel.__file__).resolve().parent
    files = {str(path.relative_to(package)): file_digest(path)
             for path in sorted(package.rglob('*.py'))}
    result = {'commit': None, 'git_status': 'unavailable',
              'script_sha256': file_digest(Path(__file__)), 'worker_files_sha256': files}
    try:
        result['commit'] = subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True,
            stderr=subprocess.DEVNULL, timeout=5).strip()
        result['git_status'] = 'head_observed'
    except FileNotFoundError:
        result['git_status'] = 'git_not_installed'
    except subprocess.CalledProcessError:
        result['git_status'] = 'head_unavailable'
    except subprocess.TimeoutExpired:
        result['git_status'] = 'git_timed_out'
    except OSError:
        result['git_status'] = 'git_unavailable'
    return result


def write_case(folder, template, name, source_name, source_bytes, thickness, width, height):
    folder.mkdir(parents=True)
    source = folder / source_name
    source.write_bytes(source_bytes)
    case = replace(
        template, name=name, source=source_name, width_mm=width, height_mm=height, thickness_mm=thickness,
        source_sha256=file_digest(source),
        provenance='Campagne G2 du 23 septembre 2026 ; acier élastique générique expérimental, sans certificat matière')
    write_json(folder / 'case.json', case.to_dict())
    return folder / 'case.json'


def level_row(run):
    results = run.get('results') or {}
    balance = results.get('balance') or {}
    return {
        'mesh_size_mm': run.get('mesh_size_mm'),
        'execution_status': run.get('execution_status'),
        'numerical_status': run.get('numerical_status'),
        'max_displacement_mm': results.get('max_displacement_mm'),
        'min_uz_mm': results.get('min_uz_mm'),
        'max_uz_mm': results.get('max_uz_mm'),
        'mass_kg': results.get('mass_kg'),
        'max_von_mises_MPa': results.get('max_von_mises_MPa'),
        'stress_method': results.get('stress_method'),
        'balance_passed': balance.get('passed'),
        'relative_force_error': balance.get('relative_force_error'),
        'relative_moment_error': balance.get('relative_moment_error'),
        'reason': run.get('reason'),
    }


def summarize_study(folder):
    study = read_json(Path(folder) / 'study.json')
    return {
        'execution_status': study.get('execution_status'),
        'numerical_status': study.get('numerical_status'),
        'reason': study.get('reason'),
        'qualification_status': study.get('qualification_status'),
        'convergence': study.get('convergence'),
        'levels': [level_row(run) for run in study.get('runs', [])],
    }


def diagnose_if17(rows):
    notes = []
    for row in rows:
        historical = HISTORICAL_IF17[row['thickness_mm']]
        observed = [(level['mesh_size_mm'], level['max_displacement_mm']) for level in row['levels']]
        sizes_match = [item[0] for item in observed] == [item[0] for item in historical]
        changes = []
        for (size, old), (_, new) in zip(historical, observed):
            if new is None:
                changes.append(None)
            else:
                changes.append(abs(new - old) / max(abs(old), abs(new)))
        notes.append({
            'thickness_mm': row['thickness_mm'],
            'numerical_status': row['numerical_status'],
            'same_mesh_sizes_as_2026_09_22': sizes_match,
            'relative_difference_vs_historical_max_displacement': changes,
            'monotonic_decrease': all(
                earlier['max_displacement_mm'] > later['max_displacement_mm']
                for earlier, later in zip(row['levels'], row['levels'][1:])
                if earlier.get('max_displacement_mm') is not None and later.get('max_displacement_mm') is not None),
        })
    finest = {row['thickness_mm']: row['levels'][-1]['max_displacement_mm'] for row in rows if row['levels']}
    ratio = None
    if finest.get(2.0) and finest.get(3.0):
        ratio = finest[2.0] / finest[3.0]
    return {
        'historical_date': '2026-09-22',
        'historical_conclusion': 'not_converged after four mesh levels; execution completed',
        'thicknesses': notes,
        'finest_displacement_ratio_2mm_over_3mm': ratio,
        'thin_plate_thickness_ratio_(3/2)^3': (1.5) ** 3,
        'reading': [
            'La référence de Navier ne s’applique pas : le pourtour est encastré, pas simplement appuyé.',
            'Le critère non atteint est l’écart entre les deux derniers maillages, pas une comparaison analytique.',
            'Une décroissance monotone du déplacement avec le raffinement indique une maille initiale grossière encore en cours de stabilisation.',
            'Un rapport proche de (3/2)^3 entre les déplacements maximaux à 2 mm et 3 mm suit la raideur de plaque mince et n’indique pas une épaisseur perdue ou un signe inversé.',
        ],
    }


def render(summary, path):
    def cell(value):
        if value is None:
            return '—'
        if isinstance(value, float):
            return f'{value:.6g}'
        return html.escape(str(value))

    blocks = []
    for row in summary['studies']:
        levels = ''.join(
            '<tr>' + ''.join(f'<td>{cell(level.get(key))}</td>' for key in (
                'mesh_size_mm', 'execution_status', 'numerical_status', 'max_displacement_mm', 'min_uz_mm', 'max_uz_mm',
                'mass_kg', 'max_von_mises_MPa', 'balance_passed', 'relative_force_error', 'relative_moment_error')) + '</tr>'
            for level in row['levels'])
        blocks.append(
            f'<h2>{html.escape(row["id"])}</h2><p>Exécution {cell(row["execution_status"])} · '
            f'numérique {cell(row["numerical_status"])} · qualification non évaluée. {html.escape(row.get("reason") or "")}</p>'
            '<table><tr><th>Maille mm</th><th>Exécution</th><th>Contrôles</th><th>Déplacement max mm</th>'
            '<th>uz min</th><th>uz max</th><th>Masse kg</th><th>σVM max MPa</th><th>Équilibre</th>'
            '<th>Forces</th><th>Moments</th></tr>' + levels + '</table>')
    path.write_text(
        '<!doctype html><html lang="fr"><meta charset="utf-8"><title>Campagne G2</title>'
        '<style>body{font:16px/1.5 system-ui;max-width:1100px;margin:32px auto;padding:0 16px}'
        'table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ccc;text-align:left;padding:6px}'
        'aside{background:#fff6e8;padding:12px}</style>'
        '<h1>Campagne G2 — résultats mesurés</h1>'
        '<aside>Acier élastique générique expérimental. Une exécution terminée n’est pas une convergence. '
        'La qualification physique n’est pas évaluée. Les contraintes Aster et CalculiX ne sont pas déclarées égales.</aside>'
        + ''.join(blocks), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit('Le dossier de sortie doit être vide.')
    out.mkdir(parents=True)
    template, _ = MechanicalCase.load(ROOT / 'examples/mechanical/perforated.json')
    perforated_svg = (ROOT / 'examples/02-round-holes.svg').read_bytes()
    checks = []
    campaign_cases = []
    for geometry_name, source_name, source_bytes, width, height in (
        ('pleine', 'pleine.wkt', rectangle_wkt(300, 600).encode(), 300, 600),
        ('ajouree', 'ajouree.svg', perforated_svg, 300, 600),
    ):
        for thickness in (1, 1.5, 2, 3):
            folder = out / 'cases' / f'{geometry_name}-{thickness:g}'
            path = write_case(folder, template, f'G2 {geometry_name} {thickness:g} mm', source_name, source_bytes, thickness, width, height)
            case, source = MechanicalCase.load(path)
            geometry = read_geometry(case, source)
            error = outer_rectangle_error(geometry, width, height)
            checks.append({'id': folder.name, 'error': error, 'area_mm2': geometry.area, 'source_sha256': case.source_sha256})
            campaign_cases.append((folder.name, path))
    if17 = []
    for thickness in (2, 3):
        folder = out / 'cases' / f'if17-{thickness:g}'
        path = write_case(folder, template, f'IF1.7 reproduction {thickness:g} mm', 'pleine.wkt', rectangle_wkt(100, 80).encode(), thickness, 100, 80)
        case, source = MechanicalCase.load(path)
        geometry = read_geometry(case, source)
        error = outer_rectangle_error(geometry, 100, 80)
        checks.append({'id': folder.name, 'error': error, 'area_mm2': geometry.area, 'source_sha256': case.source_sha256})
        if17.append((folder.name, path))
    areas = {item['id']: item['area_mm2'] for item in checks}
    if areas['pleine-1'] != 180000 or areas['ajouree-1'] >= areas['pleine-1']:
        checks.append({'id': 'areas', 'error': 'La plaque ajourée doit rester strictement intérieure à 180000 mm²'})
    provenance = code_provenance()
    write_json(out / 'bounds.json', {'commit': provenance['commit'], 'code_provenance': provenance, 'checks': checks})
    if any(item.get('error') for item in checks):
        raise SystemExit('Contrôle de contour refusé avant solveur.')
    if args.prepare_only:
        print('PREPARE_ONLY_OK', flush=True)
        return
    summary = {
        'started_utc': datetime.now(timezone.utc).isoformat(), 'commit': provenance['commit'],
        'code_provenance': provenance,
        'qualification_status': 'not_evaluated', 'doctor': diagnose(), 'studies': [], 'comparisons': [],
    }
    write_json(out / 'summary.json', summary)

    def execute(identifier, case_path, solver):
        print(f'START {identifier} {solver}', flush=True)
        folder = out / identifier / solver
        try:
            run_study(case_path, solver, folder)
            row = {'id': f'{identifier}/{solver}', 'solver': solver, **summarize_study(folder)}
        except (OSError, ValueError, InputError) as exc:
            row = {'id': f'{identifier}/{solver}', 'solver': solver, 'execution_status': 'failed', 'numerical_status': 'not_evaluated',
                   'reason': str(exc), 'levels': [], 'convergence': []}
        summary['studies'].append(row)
        write_json(out / 'summary.json', summary)
        render(summary, out / 'index.html')
        print(f'DONE {row["id"]} {row["execution_status"]} {row["numerical_status"]}', flush=True)
        return row

    if17_rows = []
    for identifier, case_path in if17:
        if17_rows.append({**execute(identifier, case_path, 'aster'), 'thickness_mm': float(identifier.split('-')[1])})
    summary['if17_diagnosis'] = diagnose_if17(if17_rows)
    write_json(out / 'summary.json', summary)
    for identifier, case_path in campaign_cases:
        execute(identifier, case_path, 'aster')
    for geometry_name in ('pleine', 'ajouree'):
        for thickness in (1, 3):
            execute(f'{geometry_name}-{thickness:g}', out / 'cases' / f'{geometry_name}-{thickness:g}' / 'case.json', 'calculix')
            aster = out / f'{geometry_name}-{thickness:g}' / 'aster'
            calculix = out / f'{geometry_name}-{thickness:g}' / 'calculix'
            if (aster / 'study.json').is_file() and (calculix / 'study.json').is_file():
                try:
                    comparison = compare_studies(aster, calculix, out / f'{geometry_name}-{thickness:g}-comparison')
                except (OSError, ValueError, InputError) as exc:
                    comparison = {'numerical_status': 'insufficient', 'reason': str(exc)}
                comparison['geometry'] = geometry_name
                comparison['thickness_mm'] = thickness
                comparison['stress_note'] = 'Aucune égalité exigée entre les contraintes de face DKT et l’enveloppe de Gauss S6.'
                summary['comparisons'].append(comparison)
    summary['finished_utc'] = datetime.now(timezone.utc).isoformat()
    executed = [row for row in summary['studies'] if row['execution_status'] == 'completed']
    summary['execution_complete'] = len(executed) == len(summary['studies']) and len(summary['studies']) == 2 + 8 + 4
    write_json(out / 'summary.json', summary)
    render(summary, out / 'index.html')
    if not summary['execution_complete']:
        raise SystemExit('Au moins une exécution n’est pas terminée. Le statut numérique est dans summary.json.')


if __name__ == '__main__':
    main()
