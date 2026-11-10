"""Parametric motif families: square lattice, diamonds, honeycomb and eight-pointed stars.

Every bound comes from the analysis thresholds (`geometry.analysis_rules`): the workshop profile
measurement, otherwise k × thickness, otherwise the provisional default. A setting outside its
bounds is refused before generation, never clipped or repaired. The same parameters give the
same polygons, hence the same SVG bytes and SHA-256.

`desktop/src/parametricMotifs.ts` mirrors the bounds and the layout for the live preview;
`desktop/tests/parametricMotifs.fixture.py` records this module's results for its tests.
"""
import math

from .model import InputError, Settings

GENERATOR_VERSION = 1
GENERATOR = 'oxypanel.parametric_motifs'
FAMILIES = ('treillis', 'losanges', 'nid-abeille', 'moucharabieh')
# Vertical over horizontal diagonal of a diamond cell.
RHOMBUS_ASPECT = 1.5
# Above each threshold: a bridge exactly at the threshold erodes to nothing in the analysis.
TRACE_MARGIN_MM = 0.5
OPENING_MIN_MM = 20.0
# The analysis reads the cut density in 150 mm windows, which exceed the lattice average.
CUT_DENSITY_SAFETY = 1.25
MAX_OPENINGS = 1500
ARC_STEP_DEG = 15.0
SIZE_MIN_MM = 200.0
THICKNESS_RANGE = (1.0, 12.0)
CELL_MAX_MM = 400.0
KEYS = ('width_mm', 'height_mm', 'border_mm', 'cell_mm', 'bridge_mm')
# Default open area of the whole panel, border included: a privacy screen (study of 26 October 2026).
DEFAULT_OPEN_PERCENT = 35.0
DEFAULT_CELLS = {'treillis': 100.0, 'losanges': 110.0, 'nid-abeille': 90.0, 'moucharabieh': 120.0}
DEFAULT_BORDER_MM = 45.0


def thresholds(rules):
    """Thresholds of `analysis_rules` that bound a parametric motif, in mm and m/m²."""
    from .flatness import DEFAULTS
    density = rules.get('cut_density')
    declared = density is not None and density.get('value') is not None
    sheets = rules['sheet_formats']
    thicknesses = rules.get('thicknesses')
    return {
        'thickness_mm': float(rules['thickness_mm']),
        'bridge_mm': float(rules['bridges']['threshold_mm']),
        'hole_mm': float(rules['holes']['threshold_mm']),
        'border_mm': float(rules['borders']['threshold_mm']),
        'long_bridge_mm': float(rules['long_bridges']['threshold_mm']),
        'long_length_mm': float(rules['long_bridges']['length_mm']),
        'cut_density_m_per_m2': float(density['value'] if declared
                                      else DEFAULTS['cut_density_m_per_m2_per_mm'] * rules['thickness_mm']),
        'max_open_percent': float(DEFAULTS['max_open_percent']),
        'sheets': [[float(f['width_mm']), float(f['height_mm'])] for f in sheets['formats']],
        'sheet_margin_mm': float(sheets['margin_mm']),
        'thicknesses': None if thicknesses is None else [thicknesses['minimum_mm'], thicknesses['maximum_mm']],
    }


def rules_for(thickness_mm, workshop=None):
    from .geometry import analysis_rules
    return thresholds(analysis_rules(Settings(thickness_mm=thickness_mm), workshop=workshop))


def _family(value):
    if value not in FAMILIES:
        raise InputError('Famille paramétrique inconnue : treillis, losanges, nid-abeille ou moucharabieh',
                         code='schema')
    return value


def corner_radius(limits):
    """Opening corners: rounded beyond half the minimum opening, so no tip is narrower."""
    return max(2.0, limits['hole_mm'] / 2 + TRACE_MARGIN_MM)


def _cell_shape(family, cell):
    """Width, height and row step of one cell; staggered rows hold one cell fewer."""
    if family == 'losanges':
        return cell, RHOMBUS_ASPECT * cell, RHOMBUS_ASPECT * cell / 2, True
    if family == 'nid-abeille':
        return cell, 2 * cell / math.sqrt(3), cell * math.sqrt(3) / 2, True
    return cell, cell, cell, False


def centers(family, width, height, border, cell):
    """Opening centres: whole cells inside the border, centred. The bridge never changes them."""
    cw, ch, dy, staggered = _cell_shape(family, cell)
    fw, fh = width - 2 * border, height - 2 * border
    columns = math.floor(fw / cw + 1e-9)
    rows = math.floor((fh - ch) / dy + 1e-9) + 1 if fh >= ch - 1e-9 else 0
    if columns < 1 or rows < 1:
        return []
    x0 = (width - columns * cw) / 2 + cw / 2
    y0 = (height - ((rows - 1) * dy + ch)) / 2 + ch / 2
    found = []
    for j in range(rows):
        odd = staggered and j % 2 == 1
        for i in range(columns - 1 if odd else columns):
            found.append((x0 + (cw / 2 if odd else 0) + i * cw, y0 + j * dy))
    return found


def _rhombus_inradius(cell):
    return RHOMBUS_ASPECT * cell / (2 * math.sqrt(1 + RHOMBUS_ASPECT ** 2))


def opening_size(family, cell, bridge):
    """Narrowest width of an opening, between opposite sides or tips."""
    if family == 'losanges':
        return 2 * _rhombus_inradius(cell) - bridge
    return cell - bridge


def edge_length(family, cell, bridge):
    """Length of the bridge between two neighbouring openings, before rounding."""
    size = opening_size(family, cell, bridge)
    if family == 'treillis':
        return size
    if family == 'losanges':
        return size / 2 * math.sqrt(1 + RHOMBUS_ASPECT ** 2) / RHOMBUS_ASPECT
    if family == 'nid-abeille':
        return size / math.sqrt(3)
    return 0.0  # stars face each other tip to tip


def _corners(family, cell, bridge):
    """Sharp outline of one opening centred at the origin (counter-clockwise) and its rounded vertices."""
    size = opening_size(family, cell, bridge)
    if family == 'treillis':
        s = size / 2
        return [(-s, -s), (s, -s), (s, s), (-s, s)], [True] * 4
    if family == 'losanges':
        scale = size / (2 * _rhombus_inradius(cell))
        a, b = scale * cell / 2, scale * RHOMBUS_ASPECT * cell / 2
        return [(0.0, -b), (a, 0.0), (0.0, b), (-a, 0.0)], [True] * 4
    if family == 'nid-abeille':
        radius = size / math.sqrt(3)
        return [(radius * math.cos(math.radians(-90 + 60 * i)), radius * math.sin(math.radians(-90 + 60 * i)))
                for i in range(6)], [True] * 6
    # Two squares of side a, one turned by 45°: eight tips at a/√2, eight notches between them.
    a = size / math.sqrt(2)
    tip, notch = a / math.sqrt(2), a / (2 * math.cos(math.pi / 8))
    points = [((tip if i % 2 == 0 else notch) * math.cos(math.radians(22.5 * i)),
               (tip if i % 2 == 0 else notch) * math.sin(math.radians(22.5 * i))) for i in range(16)]
    return points, [i % 2 == 0 for i in range(16)]


def opening(family, cell, bridge, radius):
    """One opening centred at the origin, its convex corners rounded by `radius`."""
    points, convex = _corners(family, cell, bridge)
    out = []
    count = len(points)
    for index, (vx, vy) in enumerate(points):
        if not convex[index]:
            out.append((vx, vy))
            continue
        px, py = points[index - 1]
        nx, ny = points[(index + 1) % count]
        ux, uy = px - vx, py - vy
        wx, wy = nx - vx, ny - vy
        lu, lw = math.hypot(ux, uy), math.hypot(wx, wy)
        ux, uy, wx, wy = ux / lu, uy / lu, wx / lw, wy / lw
        angle = math.acos(max(-1.0, min(1.0, ux * wx + uy * wy)))
        tangent = radius / math.tan(angle / 2)
        bx, by = ux + wx, uy + wy
        lb = math.hypot(bx, by)
        distance = radius / math.sin(angle / 2)
        cx, cy = vx + bx / lb * distance, vy + by / lb * distance
        start = math.atan2(vy + ux * tangent - cy, vx + ux * tangent - cx)
        sweep = math.pi - angle
        steps = max(1, math.ceil(math.degrees(sweep) / ARC_STEP_DEG - 1e-9))
        for step in range(steps + 1):
            phi = start + sweep * step / steps
            out.append((cx + radius * math.cos(phi), cy + radius * math.sin(phi)))
    return out


def polygon_area(points):
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]))) / 2


def polygon_perimeter(points):
    return sum(math.hypot(x1 - x0, y1 - y0) for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]))


def _cell_area(family, cell):
    if family == 'losanges':
        return RHOMBUS_ASPECT * cell * cell / 2
    if family == 'nid-abeille':
        return math.sqrt(3) / 2 * cell * cell
    return cell * cell


def open_percent(family, width, height, border, cell, bridge, limits):
    count = len(centers(family, width, height, border, cell))
    if count == 0 or opening_size(family, cell, bridge) <= 0:
        return 0.0
    area = polygon_area(opening(family, cell, bridge, corner_radius(limits)))
    return 100 * count * area / (width * height)


def cut_density(family, cell, bridge, limits):
    """Cut length per area of the lattice, m/m², from one cell."""
    if opening_size(family, cell, bridge) <= 0:
        return 0.0
    return 1000 * polygon_perimeter(opening(family, cell, bridge, corner_radius(limits))) / _cell_area(family, cell)


def _least(predicate, low, high, iterations=60):
    """Smallest value of [low, high] where an increasing predicate holds, None if `high` fails."""
    if predicate(low):
        return low
    if not predicate(high):
        return None
    for _ in range(iterations):
        middle = (low + high) / 2
        if predicate(middle):
            high = middle
        else:
            low = middle
    return high


def _sheet_usable(limits):
    margin = 2 * limits['sheet_margin_mm']
    return [(w - margin, h - margin) for w, h in limits['sheets']]


def _size_max(limits, other, index):
    """Largest width (index 0) or height (index 1) that fits a sheet with the other dimension."""
    fits = [pair[index] for sheet in _sheet_usable(limits) for pair in (sheet, sheet[::-1])
            if pair[1 - index] >= other - 1e-9]
    return max(fits) if fits else max(max(sheet) for sheet in _sheet_usable(limits))


def _opening_min(limits):
    # Five radii: a star's tip edge is a fifth of its width, and it must hold its rounding.
    return max(OPENING_MIN_MM, 3 * limits['hole_mm'], 5 * corner_radius(limits))


def _bridge_high(family, cell, limits):
    return opening_size(family, cell, 0) - _opening_min(limits)


def _bridge_low(family, values, limits):
    """Narrowest bridge allowed for this cell, with the rule that governs it; past the
    widest bridge when no bridge respects every rule."""
    cell = values['cell_mm']
    base = limits['bridge_mm'] + TRACE_MARGIN_MM
    high = _bridge_high(family, cell, limits)
    found = [(base, 'bridge')]
    # A bridge longer than the long-bridge length needs the long-bridge width.
    long_low = limits['long_bridge_mm'] + TRACE_MARGIN_MM
    shorter = _least(lambda w: edge_length(family, cell, w) <= limits['long_length_mm'], base, max(base, long_low))
    found.append((long_low if shorter is None else shorter, 'long_bridge'))
    density = limits['cut_density_m_per_m2'] / CUT_DENSITY_SAFETY
    shape = (family, values['width_mm'], values['height_mm'], values['border_mm'], cell)
    for rule, holds in (('cut_density', lambda w: cut_density(family, cell, w, limits) <= density),
                        ('open_area', lambda w: open_percent(*shape, w, limits) <= limits['max_open_percent'])):
        if high < base:
            break
        least = _least(holds, base, high)
        found.append((high + 1 if least is None else least, rule))
    return max(found, key=lambda item: item[0])


def _cell_high(family, values):
    cw, ch, _, _ = _cell_shape(family, 1.0)
    room = min((values['width_mm'] - 2 * values['border_mm']) / cw, (values['height_mm'] - 2 * values['border_mm']) / ch)
    return min(CELL_MAX_MM, room / 2)


def bounds(family, values, limits):
    """Interval of each parameter with the others fixed, and the rule that sets each end.

    `values` holds every key of KEYS. An interval may be empty (low > high): no value of
    that parameter respects the rules with the others."""
    family = _family(family)
    width, height = values['width_mm'], values['height_mm']
    out = {
        'width_mm': [SIZE_MIN_MM, _size_max(limits, height, 0), 'size', 'sheet_format'],
        'height_mm': [SIZE_MIN_MM, _size_max(limits, width, 1), 'size', 'sheet_format'],
        'border_mm': [limits['border_mm'] + TRACE_MARGIN_MM, min(width, height) / 4, 'border', 'size'],
    }
    low, rule = _bridge_low(family, values, limits)
    out['bridge_mm'] = [low, _bridge_high(family, values['cell_mm'], limits), rule, 'opening']

    def feasible(cell):
        trial = {**values, 'cell_mm': cell}
        return (_bridge_low(family, trial, limits)[0] <= _bridge_high(family, cell, limits)
                and len(centers(family, width, height, values['border_mm'], cell)) <= MAX_OPENINGS)

    high = _cell_high(family, values)
    cell_low = _least(feasible, 1.0, high) if high > 1 else None
    cell_low = high + 1 if cell_low is None else cell_low
    # Below the bridge's own minimum, the cell is set by the opening and bridge widths.
    out['cell_mm'] = [cell_low, high, 'cell', 'panel']
    return {key: {'min': row[0], 'max': row[1], 'min_rule': row[2], 'max_rule': row[3]} for key, row in out.items()}


MESSAGES = {
    'bridge': 'pont minimal', 'long_bridge': 'pont long', 'cut_density': 'densité de coupe',
    'open_area': 'ajour maximal', 'opening': 'ouverture minimale', 'border': 'bordure minimale',
    'size': 'dimension minimale', 'sheet_format': 'format de tôle', 'cell': 'pont et ouverture',
    'panel': 'deux cellules au moins', 'thickness': 'épaisseurs du profil',
}
LABELS = {'width_mm': 'largeur', 'height_mm': 'hauteur', 'border_mm': 'bordure', 'cell_mm': 'cellule',
          'bridge_mm': 'pont'}


def violations(family, values, limits):
    """Rules a setting breaks, before any geometry is built; empty when it can be generated."""
    found = []
    thickness = limits['thickness_mm']
    allowed = limits['thicknesses'] or THICKNESS_RANGE
    if not allowed[0] <= thickness <= allowed[1]:
        found.append({'parameter': 'thickness_mm', 'rule': 'thickness', 'limit_mm': allowed,
                      'message': f'Épaisseur hors de {allowed[0]:g} à {allowed[1]:g} mm'})
    for key, row in bounds(family, values, limits).items():
        value = values[key]
        for end, outside in (('min', value < row['min'] - 1e-9), ('max', value > row['max'] + 1e-9)):
            if outside:
                rule = row[end + '_rule']
                found.append({'parameter': key, 'rule': rule, 'limit_mm': row[end],
                              'message': f'{LABELS[key].capitalize()} {"≥" if end == "min" else "≤"} '
                                         f'{row[end]:.1f} mm ({MESSAGES[rule]})'.replace('.', ',')})
    return found


def _number(value, key):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise InputError(f'{key} : nombre fini requis', code='schema')
    return int(value) if float(value).is_integer() else float(value)


def normalize(family, parameters, limits):
    """Validated parameters of a family; refuses a setting that breaks a rule, with every reason."""
    family = _family(family)
    if not isinstance(parameters, dict) or set(parameters) != set(KEYS):
        raise InputError('Paramètres du motif : ' + ', '.join(KEYS) + ' requis', code='schema')
    values = {key: _number(parameters[key], key) for key in KEYS}
    found = violations(family, values, limits)
    if found:
        raise InputError('Réglage hors des règles : ' + ' ; '.join(row['message'] for row in found) + '.',
                         code='parametric_bounds')
    return values


def bridge_for_open(family, values, target_percent, limits):
    """Bridge giving this open area of the whole panel, within the bridge bounds."""
    row = bounds(family, values, limits)['bridge_mm']
    low, high = row['min'], row['max']
    if low > high:
        return low
    shape = (family, values['width_mm'], values['height_mm'], values['border_mm'], values['cell_mm'])
    if open_percent(*shape, low, limits) <= target_percent:
        return low
    if open_percent(*shape, high, limits) >= target_percent:
        return high
    return _least(lambda w: open_percent(*shape, w, limits) <= target_percent, low, high)


def defaults(family, thickness_mm, workshop=None):
    """Default parameters at this thickness: a 35 % open panel, never below the rules.

    Under 2.5 mm the panel is 500 × 1 000 mm: at 900 mm between posts, an open 1.5 mm
    sheet would stay bent under the provisional wind."""
    family = _family(family)
    limits = rules_for(thickness_mm, workshop)
    width, height = (500, 1000) if thickness_mm < 2.5 else (900, 1800)
    values = {'width_mm': width, 'height_mm': height, 'border_mm': DEFAULT_BORDER_MM,
              'cell_mm': DEFAULT_CELLS[family], 'bridge_mm': 0}
    cell = bounds(family, values, limits)['cell_mm']
    values['cell_mm'] = max(values['cell_mm'], math.ceil(cell['min'] * 2) / 2)
    bridge = bridge_for_open(family, values, DEFAULT_OPEN_PERCENT, limits)
    values['bridge_mm'] = math.ceil(bridge * 2) / 2
    return values


def geometry(family, values, limits):
    """Plate with its openings; `values` must come from normalize."""
    from shapely.geometry import Polygon
    width, height = values['width_mm'], values['height_mm']
    shape = opening(family, values['cell_mm'], values['bridge_mm'], corner_radius(limits))
    holes = [[(x + px, y + py) for px, py in shape]
             for x, y in centers(family, width, height, values['border_mm'], values['cell_mm'])]
    plate = Polygon([(0, 0), (0, height), (width, height), (width, 0)], holes=holes)
    if not plate.is_valid:
        raise InputError('Motif paramétrique invalide', code='parametric_bounds')
    return plate


def svg_text(family, values, limits):
    """Source SVG; black is metal. Coordinates to the nanometre, as every catalogue source."""
    import tempfile
    from pathlib import Path
    from .svg import write_svg
    with tempfile.TemporaryDirectory(prefix='acier-parametric-') as folder:
        return write_svg(Path(folder) / 'motif.svg', geometry(family, values, limits),
                         values['width_mm'], values['height_mm'])


def generate(family, parameters, thickness_mm, workshop=None):
    """Normalized parameters, thresholds used and SVG source of a parametric motif."""
    from hashlib import sha256
    limits = rules_for(thickness_mm, workshop)
    values = normalize(family, parameters, limits)
    text = svg_text(family, values, limits)
    shape = (family, values['width_mm'], values['height_mm'], values['border_mm'], values['cell_mm'])
    return {'family': family, 'generator': GENERATOR, 'generatorVersion': GENERATOR_VERSION,
            'thicknessMm': limits['thickness_mm'], 'parameters': values,
            'thresholds': {key: limits[key] for key in ('bridge_mm', 'hole_mm', 'border_mm', 'long_bridge_mm',
                                                        'long_length_mm', 'cut_density_m_per_m2', 'max_open_percent')},
            'openings': len(centers(*shape)), 'openPercent': open_percent(*shape, values['bridge_mm'], limits),
            'svg': text, 'sha256': sha256(text.encode()).hexdigest()}


def origin(entry, generated):
    """Catalogue origin of a project made from a parametric family: enough to regenerate it."""
    return {'id': entry['id'], 'version': entry['version'], 'sourceSha256': generated['sha256'],
            'polarity': 'filled_is_metal',
            'provenance': {'kind': 'parametric_generator',
                           'reference': f'{GENERATOR}:{generated["family"]}@{GENERATOR_VERSION}'},
            'parametric': {key: generated[key] for key in ('family', 'generator', 'generatorVersion', 'thicknessMm',
                                                           'parameters', 'thresholds')}}


def regenerate(parametric, workshop=None):
    """SVG of a recorded parametric origin; refuses another generator version."""
    if not isinstance(parametric, dict) or parametric.get('generator') != GENERATOR:
        raise InputError('Origine paramétrique illisible', code='schema')
    if parametric.get('generatorVersion') != GENERATOR_VERSION:
        raise InputError(f'Générateur version {parametric.get("generatorVersion")} : cette version produit la '
                         f'{GENERATOR_VERSION}', code='schema')
    return generate(parametric['family'], parametric['parameters'], parametric['thicknessMm'], workshop)
