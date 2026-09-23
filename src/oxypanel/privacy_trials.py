"""Privacy-screen fixtures the desktop can open without a hand-made file.

The drawings are original foliage, not supplier artwork. Two of them are
outside the provisional workshop rule on purpose: importing a file is not the
same as asking the generator to invent a legal motif.
"""
import json
from pathlib import Path

from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from .geometry import polygons
from .model import InputError, Settings
from .patterns import (
    PRIVACY_FRONDS, PRIVACY_LEAVES, _foliage_centers, _foliage_opening, cut_pattern, normalize,
)
from .projects import new_project
from .svg import write_svg

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / 'examples'
CATALOG_PATH = ROOT / 'desktop' / 'src' / 'privacyTrials.json'

SPARSE = {
    'kind': 'foliage', 'motif': 'leaves', 'margin_mm': 90, 'pitch_mm': 240, 'row_pitch_mm': 360,
    'orientation_deg': 0, 'leaf_length_mm': 120, 'leaf_width_mm': 64, 'columns': 3, 'rows': 4,
    'stagger': True, 'gradient': {'enabled': False},
}
TIGHT = {
    **PRIVACY_LEAVES, 'pitch_mm': 56, 'row_pitch_mm': 82, 'leaf_length_mm': 78, 'leaf_width_mm': 46,
}
CLOSE = {
    **PRIVACY_LEAVES, 'pitch_mm': 54, 'row_pitch_mm': 80, 'leaf_length_mm': 78, 'leaf_width_mm': 46,
}


def _plate(settings):
    return box(0, 0, settings.panel_width_mm, settings.panel_height_mm)


def _cut_without_gap_rule(parameters, settings):
    """Place the same leaves as the generator, and keep a gap under the provisional rule."""
    spec = normalize(parameters, settings)
    plate = _plate(settings)
    margin = spec['margin_mm']
    inset = box(margin, margin, settings.panel_width_mm - margin, settings.panel_height_mm - margin)
    openings = []
    for column, row, x, y in _foliage_centers(spec, settings):
        hole, _length, _width = _foliage_opening(spec, settings, column, row, x, y)
        if not inset.buffer(1e-7).covers(hole):
            raise InputError('Ouverture hors de la bordure du fichier d’essai')
        openings.append(hole)
    for index, hole in enumerate(openings):
        for other in openings[index + 1:]:
            if hole.intersection(other).area > 1e-6:
                raise InputError('Deux feuilles du fichier d’essai se chevauchent')
    changed = plate.difference(unary_union(openings))
    if len(polygons(changed)) != 1:
        raise InputError('Le fichier sous le seuil ne doit pas encore séparer le métal')
    return changed


def _island(settings):
    screen, _report = cut_pattern(_plate(settings), settings, SPARSE)
    rings = [ring for part in polygons(screen) for ring in part.interiors]
    if not rings:
        raise InputError('Le feuillage clairsemé n’a pas de découpe où poser une pastille')
    opening = Polygon(max(rings, key=lambda ring: ring.length))
    island = opening.representative_point().buffer(6)
    if not opening.buffer(-0.5).covers(island):
        raise InputError('La pastille touche la découpe')
    pieces = unary_union([screen, island])
    if len(polygons(pieces)) < 2:
        raise InputError('La pastille n’est pas un morceau séparé')
    return pieces


def build(settings=None):
    settings = settings or Settings()
    plate = _plate(settings)
    sparse, sparse_report = cut_pattern(plate, settings, SPARSE)
    leaves, leaves_report = cut_pattern(plate, settings, PRIVACY_LEAVES)
    fronds, fronds_report = cut_pattern(plate, settings, PRIVACY_FRONDS)
    tight, tight_report = cut_pattern(plate, settings, TIGHT)
    close = _cut_without_gap_rule(CLOSE, settings)
    return {
        'sparse': sparse,
        'leaves': leaves,
        'fronds': fronds,
        'tight': tight,
        'close': close,
        'island': _island(settings),
        'reports': {
            'sparse': sparse_report, 'leaves': leaves_report, 'fronds': fronds_report, 'tight': tight_report,
        },
    }


def _entry(identifier, title, summary, look_for, source, geometry_status):
    return {
        'id': identifier,
        'title': title,
        'summary': summary,
        'lookFor': look_for,
        'source': source,
        'panels': 1,
        'panelWidthMm': 900,
        'panelHeightMm': 1800,
        'expectedGeometry': geometry_status,
    }


def catalog_entries():
    """Display copy. The numbers are checked against the SVG files by the test."""
    return [
        _entry(
            'sparse', 'Quelques feuilles',
            'Douze feuilles, ouverture faible, écarts larges.',
            'Référence raide : la découpe passe, la flexion doit rester faible.',
            '13-privacy-sparse.svg', 'checked_in_supported_scope'),
        _entry(
            'leaves', 'Feuillage',
            'Feuilles d’écran d’intimité, ouverture du même ordre que les annonces autour de 35 %.',
            'Découpe courante, au-dessus de la règle provisoire de 8 mm.',
            '10-privacy-leaves.svg', 'checked_in_supported_scope'),
        _entry(
            'fronds', 'Frondes',
            'Frondes étroites, plus d’amorces, une autre répartition du métal.',
            'La découpe reste acceptée ; la forme change plus que le taux d’ouverture.',
            '11-privacy-fronds.svg', 'checked_in_supported_scope'),
        _entry(
            'tight', 'Feuillage serré',
            'Même famille de feuilles, écarts ramenés juste au-dessus de 8 mm.',
            'La règle provisoire accepte encore la pièce. C’est le cas où la flexion devient le sujet.',
            '14-privacy-tight.svg', 'checked_in_supported_scope'),
        _entry(
            'close', 'Sous le seuil',
            'Le même feuillage poussé sous 8 mm. Le générateur de motif refuserait de le créer.',
            'L’import doit signaler des découpes trop proches, sans les réparer.',
            '15-privacy-close.svg', 'review_required'),
        _entry(
            'island', 'Pastille séparée',
            'Une pastille de métal reste au centre d’une feuille.',
            'La pièce n’est plus d’un seul tenant : cette découpe ne donne pas un panneau.',
            '16-privacy-island.svg', 'rejected'),
    ]


def write_sources(dest=EXAMPLES):
    dest = Path(dest)
    drawn = build()
    width, height = 900, 1800
    files = {
        '13-privacy-sparse.svg': drawn['sparse'],
        '14-privacy-tight.svg': drawn['tight'],
        '15-privacy-close.svg': drawn['close'],
        '16-privacy-island.svg': drawn['island'],
    }
    for name, geometry in files.items():
        write_svg(dest / name, geometry, width, height)
    return files


def write_catalog(path=CATALOG_PATH):
    path = Path(path)
    path.write_text(json.dumps(catalog_entries(), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return path


def load_catalog(path=CATALOG_PATH):
    rows = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(rows, list) or not rows:
        raise InputError('Catalogue de brise-vue illisible')
    return rows


def source_for(trial_id, examples=EXAMPLES, catalog=CATALOG_PATH):
    matches = [row for row in load_catalog(catalog) if row.get('id') == trial_id]
    if len(matches) != 1:
        raise InputError('Brise-vue d’essai inconnu')
    trial = matches[0]
    path = Path(examples) / trial['source']
    if not path.is_file() or path.suffix.lower() != '.svg' or path.resolve().parent != Path(examples).resolve():
        raise InputError('Fichier d’essai introuvable')
    return trial, path


def open_trial(folder, trial_id):
    trial, source = source_for(trial_id)
    settings = {
        'panel_width_mm': trial['panelWidthMm'],
        'panel_height_mm': trial['panelHeightMm'],
        'panels': trial['panels'],
        'gap_mm': 30,
        'thickness_mm': 3,
    }
    return new_project(folder, source, settings)
