"""Deterministic in-plane perforation. Thickness is not an input.

The border and the minimum gap reuse the project's provisional workshop
threshold. That threshold is not a confirmed supplier rule. A higher open
area does not imply a smaller wind load.
"""
import math
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, Polygon, box
from .geometry import analyze, polygons
from .mechanical_case import number
from .model import InputError, Settings


GENERATOR_VERSION = 1
MAX_OPENINGS = 48
FOLIAGE_MAX = 240
QUAD_SEGS = 32
WIND_STATEMENT = (
    'Un ajourage plus grand n’est pas une charge de vent plus faible. '
    'Aucune sollicitation n’est déduite du taux d’ouverture.'
)
REFERENCE_NOTE = (
    'Géométrie originale d’écran d’intimité. Les écrans commerciaux à feuilles et lianes '
    'annoncent souvent environ 35 % d’ouverture sur un mètre carré sans bordure, et les écrans '
    'à feuilles de bambou environ 40 %. Ce tracé n’est pas un fichier de fournisseur.'
)


def _whole(value, name, low, high):
    number(value, name, low, high)
    if isinstance(value, bool) or int(value) != value:
        raise InputError(f'{name}: entier requis')
    return int(value)


def normalize(parameters, settings):
    if not isinstance(parameters, dict):
        raise InputError('Paramètres de motif illisibles')
    kind = parameters.get('kind')
    if kind not in ('rounds', 'slots', 'foliage'):
        raise InputError('Motif pris en charge : trous ronds (rounds), fentes arrondies (slots) ou feuillage (foliage)')
    span = min(settings.panel_width_mm, settings.panel_height_mm)
    if span <= 2 * settings.ligament_alert_mm + settings.hole_alert_mm:
        raise InputError('Panneau trop petit pour la bordure provisoire et une ouverture')
    margin = number(parameters.get('margin_mm'), 'bordure', settings.ligament_alert_mm, span / 2)
    limit = FOLIAGE_MAX if kind == 'foliage' else MAX_OPENINGS
    column_limit = 40 if kind == 'foliage' else 16
    columns = _whole(parameters.get('columns'), 'colonnes', 1, column_limit)
    rows = _whole(parameters.get('rows'), 'rangées', 1, column_limit)
    if columns * rows > limit:
        raise InputError(f'Limite de ressources : {columns * rows} ouvertures demandées, maximum {limit}')
    gradient = parameters.get('gradient') or {}
    if not isinstance(gradient, dict):
        raise InputError('Gradient illisible')
    enabled = bool(gradient.get('enabled'))
    axis = gradient.get('axis')
    if enabled and axis not in ('x', 'y'):
        raise InputError('Direction de gradient : x ou y')
    if kind == 'foliage':
        motif = parameters.get('motif')
        if motif not in ('leaves', 'fronds'):
            raise InputError('Feuillage pris en charge : feuilles (leaves) ou frondes (fronds)')
        leaf_length = number(parameters.get('leaf_length_mm'), 'longueur de feuille', settings.hole_alert_mm, span / 2)
        leaf_width = number(parameters.get('leaf_width_mm'), 'largeur de feuille', settings.hole_alert_mm, span / 3)
        row_pitch = number(parameters.get('row_pitch_mm'), 'pas vertical', settings.ligament_alert_mm, span)
        if enabled:
            if axis is None:
                axis = 'y'
            scale_min = number(gradient.get('scale_min'), 'échelle minimale', 0.4, 1.5)
            scale_max = number(gradient.get('scale_max'), 'échelle maximale', scale_min, 1.5)
        else:
            axis = None
            scale_min = scale_max = 1.0
        radius_min = radius_max = leaf_width / 2
        length = leaf_length
    else:
        motif = None
        row_pitch = None
        scale_min = scale_max = 1.0
        if not enabled:
            radius = number(parameters.get('radius_mm'), 'rayon', settings.hole_alert_mm / 2, span / 4)
            radius_min = radius_max = radius
            axis = None
        else:
            radius_min = number(gradient.get('radius_min_mm'), 'rayon minimal', settings.hole_alert_mm / 2, span / 4)
            radius_max = number(gradient.get('radius_max_mm'), 'rayon maximal', radius_min, span / 4)
        length = number(parameters.get('slot_length_mm'), 'longueur de fente', 0, span) if kind == 'slots' else 0.0
    pitch = number(parameters.get('pitch_mm'), 'pas', settings.ligament_alert_mm, span)
    orientation = number(parameters.get('orientation_deg'), 'orientation', 0, 180)
    stagger = bool(parameters.get('stagger')) if kind == 'foliage' else False
    return {
        'kind': kind, 'motif': motif, 'margin_mm': margin, 'pitch_mm': pitch, 'row_pitch_mm': row_pitch,
        'orientation_deg': orientation, 'columns': columns, 'rows': rows, 'slot_length_mm': length,
        'leaf_length_mm': length if kind == 'foliage' else None, 'leaf_width_mm': radius_min * 2 if kind == 'foliage' else None,
        'stagger': stagger,
        'gradient': {'enabled': enabled, 'axis': axis, 'radius_min_mm': radius_min, 'radius_max_mm': radius_max,
                     'scale_min': scale_min, 'scale_max': scale_max},
        'generator_version': GENERATOR_VERSION,
        'rule': 'provisional_workshop',
    }


def _radius_at(spec, settings, x, y):
    gradient = spec['gradient']
    low, high = gradient['radius_min_mm'], gradient['radius_max_mm']
    if not gradient['enabled']:
        return low
    if gradient['axis'] == 'x':
        start, size = spec['margin_mm'], settings.panel_width_mm - 2 * spec['margin_mm']
        coordinate = x
    else:
        start, size = spec['margin_mm'], settings.panel_height_mm - 2 * spec['margin_mm']
        coordinate = y
    share = 0 if size <= 0 else min(1, max(0, (coordinate - start) / size))
    return low + share * (high - low)


def _leaf(length, width):
    steps = 12
    right = [(width / 2 * math.sin(math.pi * i / steps), length * i / steps) for i in range(steps + 1)]
    left = [(-x, y) for x, y in reversed(right[1:-1])]
    polygon = Polygon(right + left)
    if not polygon.is_valid or polygon.area <= 0:
        raise InputError('Feuille dégénérée')
    return polygon


def _foliage_scale(spec, settings, x, y):
    gradient = spec['gradient']
    if not gradient['enabled']:
        return 1.0
    start = spec['margin_mm']
    if gradient['axis'] == 'x':
        size, coordinate = settings.panel_width_mm - 2 * start, x
    else:
        size, coordinate = settings.panel_height_mm - 2 * start, y
    share = 0 if size <= 0 else min(1, max(0, (coordinate - start) / size))
    return gradient['scale_min'] + share * (gradient['scale_max'] - gradient['scale_min'])


def _foliage_centers(spec, settings):
    pitch_x, pitch_y = spec['pitch_mm'], spec['row_pitch_mm']
    extra = pitch_x / 2 if spec['stagger'] and spec['rows'] > 1 else 0
    span_x = (spec['columns'] - 1) * pitch_x + extra
    span_y = (spec['rows'] - 1) * pitch_y
    origin_x = (settings.panel_width_mm - span_x) / 2
    origin_y = (settings.panel_height_mm - span_y) / 2
    found = []
    for row in range(spec['rows']):
        shift = extra if spec['stagger'] and row % 2 else 0
        for column in range(spec['columns']):
            found.append((column, row, origin_x + shift + column * pitch_x, origin_y + row * pitch_y))
    return found


def _foliage_opening(spec, settings, column, row, x, y):
    scale = _foliage_scale(spec, settings, x, y)
    length = spec['leaf_length_mm'] * scale
    width = spec['leaf_width_mm'] * scale
    tilt = 12 if spec['motif'] == 'leaves' else 7
    angle = spec['orientation_deg'] + (tilt if (row + column) % 2 == 0 else -tilt)
    hole = translate(_leaf(length, width), 0, -length / 2)
    return translate(rotate(hole, angle, origin=(0, 0)), x, y), length, width


def _opening(spec, x, y, radius):
    if spec['kind'] == 'rounds':
        return Point(x, y).buffer(radius, quad_segs=QUAD_SEGS)
    half = spec['slot_length_mm'] / 2
    local = LineString([(-half, 0), (half, 0)]).buffer(radius, cap_style='round', quad_segs=QUAD_SEGS)
    return translate(rotate(local, spec['orientation_deg'], origin=(0, 0)), x, y)


def _centers(spec, settings):
    columns, rows = spec['columns'], spec['rows']
    origin_x, origin_y = settings.panel_width_mm / 2, settings.panel_height_mm / 2
    angle = math.radians(spec['orientation_deg'])
    found = []
    for row in range(rows):
        for column in range(columns):
            local_x = (column - (columns - 1) / 2) * spec['pitch_mm']
            local_y = (row - (rows - 1) / 2) * spec['pitch_mm']
            x = origin_x + local_x * math.cos(angle) - local_y * math.sin(angle)
            y = origin_y + local_x * math.sin(angle) + local_y * math.cos(angle)
            found.append((x, y))
    return found


def cut_pattern(geometry, settings, parameters):
    """Remove the requested openings from one panel. Reject instead of clipping them."""
    spec = normalize(parameters, settings)
    plate = box(0, 0, settings.panel_width_mm, settings.panel_height_mm)
    inset = box(spec['margin_mm'], spec['margin_mm'], settings.panel_width_mm - spec['margin_mm'], settings.panel_height_mm - spec['margin_mm'])
    openings = []
    described = []
    cells = _foliage_centers(spec, settings) if spec['kind'] == 'foliage' else [(None, None, x, y) for x, y in _centers(spec, settings)]
    for index, (column, row, x, y) in enumerate(cells, 1):
        if spec['kind'] == 'foliage':
            hole, length, width = _foliage_opening(spec, settings, column, row, x, y)
            described.append({'index': index, 'center_mm': [round(x, 6), round(y, 6)], 'length_mm': round(length, 6), 'width_mm': round(width, 6)})
        else:
            radius = _radius_at(spec, settings, x, y)
            hole = _opening(spec, x, y, radius)
            described.append({'index': index, 'center_mm': [round(x, 6), round(y, 6)], 'radius_mm': round(radius, 6)})
        if not inset.buffer(1e-7).covers(hole):
            raise InputError(f'Ouverture {index} sort de la bordure protégée de {spec["margin_mm"]} mm')
        if not plate.covers(hole) or not geometry.buffer(1e-7).covers(hole):
            raise InputError(f'Ouverture {index} sort du métal, de la plaque ou d’une zone déjà évidée')
        openings.append(hole)
    for index, hole in enumerate(openings):
        for other in openings[index + 1:]:
            if hole.intersection(other).area > 1e-6:
                raise InputError('Deux ouvertures se chevauchent')
    gaps = [hole.boundary.distance(geometry.boundary) for hole in openings]
    for index, hole in enumerate(openings):
        for other in openings[index + 1:]:
            gaps.append(hole.boundary.distance(other.boundary))
    minimum_gap = min(gaps) if gaps else None
    if minimum_gap is not None and minimum_gap < settings.ligament_alert_mm - 1e-6:
        raise InputError(
            f'Écart minimal {minimum_gap:.3f} mm, sous la règle atelier provisoire de {settings.ligament_alert_mm} mm. '
            'Cette règle n’est pas une donnée fournisseur confirmée.')
    changed = geometry.difference(unary_union_openings(openings))
    if not changed.is_valid or changed.is_empty or len(polygons(changed)) != len(polygons(geometry)):
        raise InputError('Le motif détache un îlot ou vide le panneau')
    before, after = analyze(geometry, settings), analyze(changed, settings)
    report = {
        'generator_version': GENERATOR_VERSION,
        'rule': 'provisional_workshop',
        'confirmed_supplier_data': False,
        'rule_statement': (
            f'Bordure et écart minimal : {settings.ligament_alert_mm} mm. '
            'Règle atelier provisoire, distincte d’une donnée fournisseur confirmée.'),
        'protected_margin_mm': spec['margin_mm'],
        'parameters': spec,
        'openings': described,
        'gradient_axis': spec['gradient']['axis'],
        'radius_min_mm': spec['gradient']['radius_min_mm'],
        'radius_max_mm': spec['gradient']['radius_max_mm'],
        'minimum_gap_mm': minimum_gap,
        'metal_area_mm2_before': before['metrics']['metal_area_mm2'],
        'metal_area_mm2_after': after['metrics']['metal_area_mm2'],
        'open_area_percent_before': before['metrics']['open_area_percent'],
        'open_area_percent_after': after['metrics']['open_area_percent'],
        'mass_kg_before': before['metrics']['mass_kg'],
        'mass_kg_after': after['metrics']['mass_kg'],
        'removed_metal_mm2': geometry.difference(changed).area,
        'holes_before': before['metrics']['holes'],
        'holes_after': after['metrics']['holes'],
        'wind_statement': WIND_STATEMENT,
        'motif': spec['motif'],
        'reference_note': REFERENCE_NOTE if spec['kind'] == 'foliage' else None,
    }
    return changed, report


PRIVACY_LEAVES = {
    'kind': 'foliage', 'motif': 'leaves', 'margin_mm': 25, 'pitch_mm': 64, 'row_pitch_mm': 94,
    'orientation_deg': 0, 'leaf_length_mm': 80, 'leaf_width_mm': 50, 'columns': 12, 'rows': 18,
    'stagger': True, 'gradient': {'enabled': False},
}
PRIVACY_FRONDS = {
    'kind': 'foliage', 'motif': 'fronds', 'margin_mm': 25, 'pitch_mm': 42, 'row_pitch_mm': 114,
    'orientation_deg': 0, 'leaf_length_mm': 100, 'leaf_width_mm': 28, 'columns': 16, 'rows': 15,
    'stagger': False, 'gradient': {'enabled': False},
}
PRIVACY_TRIPTYCH = {
    'kind': 'foliage', 'motif': 'leaves', 'margin_mm': 30, 'pitch_mm': 86, 'row_pitch_mm': 136,
    'orientation_deg': 0, 'leaf_length_mm': 110, 'leaf_width_mm': 62, 'columns': 8, 'rows': 12,
    'stagger': True, 'gradient': {'enabled': True, 'axis': 'y', 'scale_min': 0.72, 'scale_max': 1},
}


def privacy_panel(parameters, settings=None):
    """One original foliage screen on the default 900 × 1800 mm plate."""
    settings = settings or Settings()
    geometry, report = cut_pattern(box(0, 0, settings.panel_width_mm, settings.panel_height_mm), settings, parameters)
    return geometry, report


def unary_union_openings(openings):
    from shapely.ops import unary_union
    return unary_union(openings)
