"""Fresh geometry corpus for the G0 recipe folder.

The script reads tracked examples only. It does not open previous campaign
artifacts. Reports stay in the chosen output directory; a light summary is
printed on stdout.
"""
import argparse
import hashlib
import json
from pathlib import Path

from oxypanel.cli import process
from oxypanel.model import Settings


ROOT = Path(__file__).resolve().parents[1]

CASES = (
    {'id': 'pleine', 'source': 'examples/01-solid.svg', 'expected': 'checked_in_supported_scope', 'panels': 1},
    {'id': 'trou', 'source': 'examples/02-round-holes.svg', 'expected': 'checked_in_supported_scope', 'panels': 1},
    {'id': 'fente', 'source': 'examples/06-long-slots.svg', 'expected': 'any', 'panels': 1},
    {'id': 'image', 'source': 'examples/09-raster.png', 'expected': 'any', 'panels': 1},
    {'id': 'triptyque', 'source': 'examples/08-triptych.svg', 'expected': 'any', 'panels': 3},
)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def settings_for(case):
    return Settings(
        panel_width_mm=900, panel_height_mm=1800, panels=case['panels'], gap_mm=30,
        thickness_mm=3, density_kg_m3=7850, tolerance_mm=0.15,
        ligament_alert_mm=8, hole_alert_mm=3,
    )


def panel_row(panel):
    metrics = panel['metrics']
    return {
        'index': panel['index'],
        'geometry_status': panel['geometry_status'],
        'manufacturing_status': panel['manufacturing_status'],
        'mechanical_status': panel['mechanical_status'],
        'metal_area_mm2': metrics['metal_area_mm2'],
        'open_area_percent': metrics['open_area_percent'],
        'mass_kg': metrics['mass_kg'],
        'holes': metrics['holes'],
        'metal_components': metrics['metal_components'],
        'dxf_roundtrip_passed': (panel.get('dxf_roundtrip') or {}).get('passed'),
        'dxf_sha256': panel.get('dxf_sha256'),
        'findings': [item['code'] for item in panel['findings']],
    }


def run_case(case, source, out):
    target = out / case['id']
    report = process(source, target, settings_for(case))
    statuses = [panel['geometry_status'] for panel in report['panels']]
    expected = case['expected']
    matched = expected == 'any' or all(status == expected for status in statuses)
    return {
        'id': case['id'],
        'source': str(Path(source).resolve().relative_to(ROOT) if Path(source).resolve().is_relative_to(ROOT) else Path(source).name),
        'source_sha256': report['source']['sha256'],
        'source_bytes': Path(source).stat().st_size,
        'parameters': report['settings'],
        'expected_geometry': expected,
        'observed_geometry': statuses,
        'expected_check_passed': matched,
        'elapsed_seconds': report['elapsed_seconds'],
        'panels': [panel_row(panel) for panel in report['panels']],
        'mechanical_status': report['mechanical_status'],
        'supplier_profile_confirmed': report['supplier_profile_confirmed'],
    }


def main():
    parser = argparse.ArgumentParser(description='Prépare le corpus de recette G0 sans réutiliser d’anciens artefacts.')
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit('Le dossier de sortie doit être vide.')
    out.mkdir(parents=True)
    rows = [run_case(case, ROOT / case['source'], out) for case in CASES]
    dxf = out / 'pleine' / 'panel-01.dxf'
    copied = out / 'sources' / 'pleine-panel.dxf'
    copied.parent.mkdir()
    copied.write_bytes(dxf.read_bytes())
    rows.append(run_case(
        {'id': 'dxf', 'source': str(copied), 'expected': 'checked_in_supported_scope', 'panels': 1},
        copied, out,
    ))
    rows[-1]['note'] = 'DXF produit par l’analyse de la plaque pleine, puis relu comme source. Même format 900 × 1800 mm.'
    summary = {
        'purpose': 'Corpus de recette géométrique. Aucune qualification mécanique.',
        'units': 'mm, kg',
        'profile': 'DEMONSTRATION — règles Oxymax non confirmées',
        'cases': rows,
    }
    if not all(row['expected_check_passed'] for row in rows):
        (out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
        raise SystemExit('Un cas ne correspond pas au statut attendu.')
    (out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps({row['id']: row['observed_geometry'] for row in rows}, ensure_ascii=False))


if __name__ == '__main__':
    main()
