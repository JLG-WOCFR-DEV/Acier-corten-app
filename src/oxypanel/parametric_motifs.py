"""Parametric motif families: diamond lattice, honeycomb and moucharabieh stars.

Every bound comes from the analysis thresholds (`geometry.analysis_rules`) that a new project
applies: the workshop profile measurement, otherwise k × thickness, otherwise the provisional
default. A setting outside its bounds is refused before generation, never clipped or repaired.
Only whole cells are cut, centred inside the border: no cell is clipped by the margin, so the
edge never holds a tip or a thin slit. The same parameters give the same polygons, hence the
same SVG bytes and SHA-256.
"""
import math

from .model import InputError, Settings

GENERATOR_VERSION = 1
GENERATOR = 'oxypanel.parametric_motifs'
FAMILIES = ('treillis', 'nid-abeille', 'moucharabieh')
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
# Parameters that only make sense for one family.
EXTRA_KEYS = {'treillis': ('aspect',), 'nid-abeille': ('orientation',), 'moucharabieh': ()}
ASPECT_RANGE = (1.0, 2.5)
ORIENTATIONS = ('pointe', 'plat')
# Default open area of the whole panel, border included: a privacy screen (study of 26 October 2026).
DEFAULT_OPEN_PERCENT = 35.0
DEFAULT_CELLS = {'treillis': 110.0, 'nid-abeille': 90.0, 'moucharabieh': 120.0}
DEFAULT_EXTRAS = {'treillis': {'aspect': 1.5}, 'nid-abeille': {'orientation': 'pointe'}, 'moucharabieh': {}}
DEFAULT_BORDER_MM = 45.0
DEFAULT_DENSITY = 7850
# Defaults search: open area first lowered, then border widened, until the indicators hold.
DEFAULT_TARGETS = (35.0, 30.0, 25.0, 20.0)
DEFAULT_BORDERS = (45, 60, 75, 90, 105, 120)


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
    """Thresholds at this thickness. Without `workshop`, the profile a new project starts with."""
    from .geometry import analysis_rules
    if workshop is None:
        from .workshop_profile import default_profile, describe
        workshop = describe(default_profile())['profile']
    if isinstance(thickness_mm, bool) or not isinstance(thickness_mm, (int, float)) or not math.isfinite(thickness_mm) \
            or thickness_mm <= 0:
        raise InputError('Épaisseur : nombre positif requis', code='schema')
    return thresholds(analysis_rules(Settings(thickness_mm=thickness_mm), workshop=workshop))


def _family(value):
    if value not in FAMILIES:
        raise InputError('Famille paramétrique inconnue : treillis, nid-abeille ou moucharabieh', code='schema')
    return value


def corner_radius(limits):
    """Opening corners: rounded beyond half the minimum opening, so no tip is narrower."""
    return max(2.0, limits['hole_mm'] / 2 + TRACE_MARGIN_MM)


def _aspect(values):
    return float(values.get('aspect', 1.5))


def _transposed(family, values):
    """A flat-topped honeycomb is the pointed one turned a quarter: same cells, axes swapped."""
    return family == 'nid-abeille' and values.get('orientation') == 'plat'


def _cell_shape(family, values, cell=None):
    """Width, height and row step of one cell; staggered rows hold one cell fewer."""
    cell = values['cell_mm'] if cell is None else cell
    if family == 'treillis':
        aspect = _aspect(values)
        return cell, aspect * cell, aspect * cell / 2, True
    if family == 'nid-abeille':
        return cell, 2 * cell / math.sqrt(3), cell * math.sqrt(3) / 2, True
    return cell, cell, cell, False


def _frame(family, values):
    """Width and height in the generator's frame (pointed honeycomb), before any transposition."""
    width, height = values['width_mm'], values['height_mm']
    return (height, width) if _transposed(family, values) else (width, height)


def centers(family, values, cell=None):
    """Opening centres: whole cells inside the border, centred. The bridge never changes them."""
    cw, ch, dy, staggered = _cell_shape(family, values, cell)
    width, height = _frame(family, values)
    border = values['border_mm']
    fw, fh = width - 2 * border, height - 2 * border
    columns = math.floor(fw / cw + 1e-9)
    rows = math.floor((fh - ch) / dy + 1e-9) + 1 if fh >= ch - 1e-9 else 0
    if columns < 1 or rows < 1 or (staggered and columns < 2 and rows > 1):
        return []
    x0 = (width - columns * cw) / 2 + cw / 2
    y0 = (height - ((rows - 1) * dy + ch)) / 2 + ch / 2
    found = []
    for j in range(rows):
        odd = staggered and j % 2 == 1
        for i in range(columns - 1 if odd else columns):
            found.append((x0 + (cw / 2 if odd else 0) + i * cw, y0 + j * dy))
    if _transposed(family, values):
        found = sorted((y, x) for x, y in found)
    return found


def _count(family, values, cell=None):
    cw, ch, dy, staggered = _cell_shape(family, values, cell)
    width, height = _frame(family, values)
    border = values['border_mm']
    fw, fh = width - 2 * border, height - 2 * border
    columns = math.floor(fw / cw + 1e-9)
    rows = math.floor((fh - ch) / dy + 1e-9) + 1 if fh >= ch - 1e-9 else 0
    if columns < 1 or rows < 1 or (staggered and columns < 2 and rows > 1):
        return 0
    return columns * rows - (rows // 2 if staggered else 0)


def _rhombus_inradius(cell, aspect):
    return aspect * cell / (2 * math.sqrt(1 + aspect ** 2))


def opening_size(family, values, bridge, cell=None):
    """Narrowest width of an opening, between opposite sides or tips."""
    cell = values['cell_mm'] if cell is None else cell
    if family == 'treillis':
        return 2 * _rhombus_inradius(cell, _aspect(values)) - bridge
    return cell - bridge


def edge_length(family, values, bridge, cell=None):
    """Length of the bridge between two neighbouring openings, before rounding."""
    size = opening_size(family, values, bridge, cell)
    if family == 'treillis':
        aspect = _aspect(values)
        return size / 2 * math.sqrt(1 + aspect ** 2) / aspect
    if family == 'nid-abeille':
        return size / math.sqrt(3)
    return 0.0  # stars face each other tip to tip


def _corners(family, values, bridge, cell=None):
    """Sharp outline of one opening centred at the origin (counter-clockwise) and its rounded vertices."""
    cell = values['cell_mm'] if cell is None else cell
    size = opening_size(family, values, bridge, cell)
    if family == 'treillis':
        aspect = _aspect(values)
        scale = size / (2 * _rhombus_inradius(cell, aspect))
        a, b = scale * cell / 2, scale * aspect * cell / 2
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


def opening(family, values, bridge, radius, cell=None):
    """One opening centred at the origin, counter-clockwise, its convex corners rounded by `radius`."""
    points, convex = _corners(family, values, bridge, cell)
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
    if _transposed(family, values):
        out = [(y, x) for x, y in reversed(out)]
    return out


def polygon_area(points):
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]))) / 2


def polygon_perimeter(points):
    return sum(math.hypot(x1 - x0, y1 - y0) for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]))


def _cell_area(family, values, cell=None):
    cell = values['cell_mm'] if cell is None else cell
    if family == 'treillis':
        return _aspect(values) * cell * cell / 2
    if family == 'nid-abeille':
        return math.sqrt(3) / 2 * cell * cell
    return cell * cell


def open_percent(family, values, bridge, limits, cell=None):
    count = _count(family, values, cell)
    if count == 0 or opening_size(family, values, bridge, cell) <= 0:
        return 0.0
    area = polygon_area(opening(family, values, bridge, corner_radius(limits), cell))
    return 100 * count * area / (values['width_mm'] * values['height_mm'])


def cut_density(family, values, bridge, limits, cell=None):
    """Cut length per area of the lattice, m/m², from one cell."""
    if opening_size(family, values, bridge, cell) <= 0:
        return 0.0
    perimeter = polygon_perimeter(opening(family, values, bridge, corner_radius(limits), cell))
    return 1000 * perimeter / _cell_area(family, values, cell)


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
    return max(fits) if fits else 0.0


def _opening_min(limits):
    # Five radii: a star's tip edge is a fifth of its width, and it must hold its rounding.
    return max(OPENING_MIN_MM, 3 * limits['hole_mm'], 5 * corner_radius(limits))


def _bridge_high(family, values, limits, cell=None):
    return opening_size(family, values, 0, cell) - _opening_min(limits)


def _bridge_low(family, values, limits, cell=None):
    """Narrowest bridge allowed for this cell, with the rule that governs it; past the
    widest bridge when no bridge respects every rule."""
    base = limits['bridge_mm'] + TRACE_MARGIN_MM
    high = _bridge_high(family, values, limits, cell)
    found = [(base, 'bridge')]
    # A bridge longer than the long-bridge length needs the long-bridge width.
    long_low = limits['long_bridge_mm'] + TRACE_MARGIN_MM
    shorter = _least(lambda w: edge_length(family, values, w, cell) <= limits['long_length_mm'],
                     base, max(base, long_low))
    found.append((long_low if shorter is None else shorter, 'long_bridge'))
    density = limits['cut_density_m_per_m2'] / CUT_DENSITY_SAFETY
    for rule, holds in (('cut_density', lambda w: cut_density(family, values, w, limits, cell) <= density),
                        ('open_area', lambda w: open_percent(family, values, w, limits, cell)
                         <= limits['max_open_percent'])):
        if high < base:
            break
        least = _least(holds, base, high)
        found.append((high + 1 if least is None else least, rule))
    return max(found, key=lambda item: item[0])


def _cell_high(family, values):
    cw, ch, _, _ = _cell_shape(family, values, 1.0)
    width, height = _frame(family, values)
    room = min((width - 2 * values['border_mm']) / cw, (height - 2 * values['border_mm']) / ch)
    return min(CELL_MAX_MM, room / 2)


def bounds(family, values, limits):
    """Interval of each numeric parameter with the others fixed, and the rule that sets each end.

    `values` holds every key of the family. An interval may be empty (min > max): no value of
    that parameter respects the rules with the others."""
    family = _family(family)
    width, height = values['width_mm'], values['height_mm']
    out = {
        'width_mm': [SIZE_MIN_MM, _size_max(limits, height, 0), 'size', 'sheet_format'],
        'height_mm': [SIZE_MIN_MM, _size_max(limits, width, 1), 'size', 'sheet_format'],
        'border_mm': [limits['border_mm'] + TRACE_MARGIN_MM, min(width, height) / 4, 'border', 'size'],
    }
    low, rule = _bridge_low(family, values, limits)
    out['bridge_mm'] = [low, _bridge_high(family, values, limits), rule, 'opening']

    def feasible(cell):
        return (_bridge_low(family, values, limits, cell)[0] <= _bridge_high(family, values, limits, cell)
                and _count(family, values, cell) <= MAX_OPENINGS)

    high = _cell_high(family, values)
    cell_low = _least(feasible, 1.0, high) if high > 1 else None
    cell_low = high + 1 if cell_low is None else cell_low
    out['cell_mm'] = [cell_low, high, 'cell', 'panel']
    if family == 'treillis':
        out['aspect'] = [ASPECT_RANGE[0], ASPECT_RANGE[1], 'aspect', 'aspect']
    return {key: {'min': row[0], 'max': row[1], 'min_rule': row[2], 'max_rule': row[3]} for key, row in out.items()}


MESSAGES = {
    'bridge': 'pont minimal de découpe', 'long_bridge': 'pont long, à élargir',
    'cut_density': 'densité de coupe', 'open_area': 'ajour maximal de 50 %', 'opening': 'ouverture minimale',
    'border': 'bord minimal de découpe', 'size': 'dimension minimale', 'sheet_format': 'format de tôle',
    'cell': 'maille trop petite pour le pont et l’ouverture', 'panel': 'deux mailles au moins dans le panneau',
    'thickness': 'épaisseurs du profil', 'aspect': 'élancement des losanges',
}
LABELS = {'width_mm': 'largeur', 'height_mm': 'hauteur', 'border_mm': 'marge de bord', 'cell_mm': 'taille de maille',
          'bridge_mm': 'largeur de pont', 'aspect': 'élancement'}


def _decimal(value):
    return f'{value:.1f}'.replace('.', ',')


def violations(family, values, limits):
    """Rules a setting breaks, before any geometry is built; empty when it can be generated."""
    found = []
    thickness = limits['thickness_mm']
    allowed = limits['thicknesses'] or THICKNESS_RANGE
    if not allowed[0] <= thickness <= allowed[1]:
        found.append({'parameter': 'thickness_mm', 'rule': 'thickness', 'limit': list(allowed),
                      'message': f'Épaisseur hors de {allowed[0]:g} à {allowed[1]:g} mm'})
    for key, row in bounds(family, values, limits).items():
        value = values[key]
        unit = '' if key == 'aspect' else ' mm'
        if row['min'] > row['max'] + 1e-9:
            found.append({'parameter': key, 'rule': row['min_rule'], 'limit': row['min'],
                          'message': f'{LABELS[key].capitalize()} : aucune valeur possible avec les autres '
                                     f'réglages ({MESSAGES[row["min_rule"]]})'})
            continue
        for end, outside in (('min', value < row['min'] - 1e-9), ('max', value > row['max'] + 1e-9)):
            if outside:
                rule = row[end + '_rule']
                found.append({'parameter': key, 'rule': rule, 'limit': row[end],
                              'message': f'{LABELS[key].capitalize()} {"au moins" if end == "min" else "au plus"} '
                                         f'{_decimal(row[end])}{unit} ({MESSAGES[rule]})'})
    return found


def _number(value, key):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise InputError(f'{LABELS.get(key, key).capitalize()} : nombre fini requis', code='schema')
    return int(value) if float(value).is_integer() else float(value)


def keys(family):
    return KEYS + EXTRA_KEYS[_family(family)]


def _values(family, parameters):
    """Typed parameters of a family, without any rule check."""
    family = _family(family)
    expected = keys(family)
    if not isinstance(parameters, dict) or set(parameters) != set(expected):
        raise InputError('Paramètres du motif : ' + ', '.join(expected) + ' requis', code='schema')
    values = {key: _number(parameters[key], key) for key in expected if key != 'orientation'}
    if 'orientation' in expected:
        if parameters['orientation'] not in ORIENTATIONS:
            raise InputError('Orientation : pointe ou plat', code='schema')
        values['orientation'] = parameters['orientation']
    for key in KEYS:
        if values[key] <= 0:
            raise InputError(f'{LABELS[key].capitalize()} : valeur positive requise', code='parametric_bounds')
    return values


INDICATOR_ADVICE = {
    'WIND_YIELD': 'élargissez la marge de bord ou le pont, réduisez la maille ou la largeur',
    'OPEN_AREA': 'élargissez le pont',
    'CUT_DENSITY': 'agrandissez la maille ou élargissez le pont',
}


def indicator_violations(family, values, limits, density_kg_m3=DEFAULT_DENSITY):
    """Constats des indicateurs de tenue (vent, planéité, manutention) que l'analyse ferait sur ce
    panneau, avec la matière et la pose d'un nouveau projet : le même calcul, pas une estimation."""
    from .flatness import flatness
    from .projects import default_material
    settings = Settings(thickness_mm=limits['thickness_mm'], panel_width_mm=values['width_mm'],
                        panel_height_mm=values['height_mm'], density_kg_m3=density_kg_m3)
    _, findings = flatness(geometry(family, values, limits), settings, thin_metal_mm=limits['bridge_mm'],
                           material=default_material(limits['thickness_mm'], density_kg_m3))
    return [{'parameter': None, 'rule': row['code'], 'limit': None,
             'message': row['message'].rstrip('.') + (f' : {INDICATOR_ADVICE[row["code"]]}'
                                                      if row['code'] in INDICATOR_ADVICE else '')}
            for row in findings]


def all_violations(family, values, limits, density_kg_m3=DEFAULT_DENSITY):
    """Bounds first; the indicators only run on a setting that holds them."""
    return violations(family, values, limits) or indicator_violations(family, values, limits, density_kg_m3)


def normalize(family, parameters, limits, density_kg_m3=DEFAULT_DENSITY):
    """Validated parameters of a family; refuses a setting that breaks a rule, with every reason."""
    values = _values(family, parameters)
    found = all_violations(family, values, limits, density_kg_m3)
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
    if open_percent(family, values, low, limits) <= target_percent:
        return low
    if open_percent(family, values, high, limits) >= target_percent:
        return high
    return _least(lambda w: open_percent(family, values, w, limits) <= target_percent, low, high)


_DEFAULTS_CACHE = {}


def _first_values(family, limits, width, height, border, target):
    values = {'width_mm': width, 'height_mm': height, 'border_mm': border,
              'cell_mm': DEFAULT_CELLS[family], 'bridge_mm': 0, **DEFAULT_EXTRAS[family]}
    cell = bounds(family, values, limits)['cell_mm']
    values['cell_mm'] = max(values['cell_mm'], math.ceil(cell['min'] * 2) / 2)
    bridge = bridge_for_open(family, values, target, limits)
    values['bridge_mm'] = math.ceil(bridge * 2) / 2
    return {key: (int(v) if isinstance(v, float) and v.is_integer() else v) for key, v in values.items()}


def defaults(family, thickness_mm, workshop=None, width_mm=None, height_mm=None, density_kg_m3=DEFAULT_DENSITY):
    """Default parameters at this thickness: the most open panel up to 35 % that the analysis
    would pass without any finding, border widened when the wind asks for it.

    The panel is 900 × 1 800 mm unless another size is given; under 2.5 mm it is 500 × 1 000 mm:
    at 900 mm between posts, an open 1.5 mm sheet would stay bent under the provisional wind.
    Refuses, with the reasons of the last attempt, a size and thickness that no default holds."""
    family = _family(family)
    limits = rules_for(thickness_mm, workshop)
    small = thickness_mm < 2.5
    width = width_mm if width_mm is not None else (500 if small else 900)
    height = height_mm if height_mm is not None else (1000 if small else 1800)
    key = (family, repr(limits), width, height, density_kg_m3)
    if key in _DEFAULTS_CACHE:
        return dict(_DEFAULTS_CACHE[key])
    floor = math.ceil(limits['border_mm'] + TRACE_MARGIN_MM)
    found = []
    for target in DEFAULT_TARGETS:
        for border in sorted({max(floor, b) for b in DEFAULT_BORDERS}):
            values = _first_values(family, limits, width, height, border, target)
            found = all_violations(family, values, limits, density_kg_m3)
            if not found:
                _DEFAULTS_CACHE[key] = values
                return dict(values)
    raise InputError('Aucun réglage par défaut ne tient les règles à ce format : '
                     + ' ; '.join(row['message'] for row in found) + '.', code='parametric_bounds')


def geometry(family, values, limits):
    """Plate with its openings; `values` must come from normalize."""
    from shapely.geometry import Polygon
    width, height = values['width_mm'], values['height_mm']
    shape = opening(family, values, values['bridge_mm'], corner_radius(limits))
    holes = [[(x + px, y + py) for px, py in shape] for x, y in centers(family, values)]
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


def _summary(family, values, limits):
    return {'openings': _count(family, values), 'openPercent': open_percent(family, values, values['bridge_mm'], limits)}


def generate(family, parameters, thickness_mm, workshop=None, density_kg_m3=DEFAULT_DENSITY):
    """Normalized parameters, thresholds used and SVG source of a parametric motif."""
    from hashlib import sha256
    limits = rules_for(thickness_mm, workshop)
    values = normalize(family, parameters, limits, density_kg_m3)
    text = svg_text(family, values, limits)
    return {'family': family, 'generator': GENERATOR, 'generatorVersion': GENERATOR_VERSION,
            'thicknessMm': limits['thickness_mm'], 'parameters': values,
            'thresholds': {key: limits[key] for key in ('bridge_mm', 'hole_mm', 'border_mm', 'long_bridge_mm',
                                                        'long_length_mm', 'cut_density_m_per_m2', 'max_open_percent')},
            **_summary(family, values, limits), 'svg': text, 'sha256': sha256(text.encode()).hexdigest()}


def preview(family, parameters, thickness_mm, workshop=None, density_kg_m3=DEFAULT_DENSITY):
    """What the library shows while the user adjusts a family: bounds, refusals and, when the
    setting holds, its SVG. `parameters` None gives the defaults at this thickness. Writes nothing."""
    family = _family(family)
    limits = rules_for(thickness_mm, workshop)
    values = defaults(family, thickness_mm, workshop, density_kg_m3=density_kg_m3) if parameters is None \
        else _values(family, parameters)
    found = all_violations(family, values, limits, density_kg_m3)
    out = {'family': family, 'thicknessMm': limits['thickness_mm'], 'parameters': values,
           'bounds': bounds(family, values, limits), 'violations': found,
           'thresholds': {key: limits[key] for key in ('bridge_mm', 'hole_mm', 'border_mm', 'long_bridge_mm',
                                                       'long_length_mm', 'cut_density_m_per_m2', 'max_open_percent')},
           'svg': None, 'openings': None, 'openPercent': None}
    if not found:
        out.update(_summary(family, values, limits), svg=svg_text(family, values, limits))
    return out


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


CATALOG_TEXT = {
    'treillis': ('Treillis de losanges',
                 'Losanges en quinconce, comme un treillage. Réglez la maille, le pont, la marge et l’élancement.'),
    'nid-abeille': ('Nid d’abeille',
                    'Hexagones serrés comme les alvéoles d’une ruche. Réglez la maille, le pont, la marge et '
                    'l’orientation.'),
    'moucharabieh': ('Moucharabieh',
                     'Étoiles à huit branches répétées, à la manière des claustras orientaux. Réglez la maille, le '
                     'pont et la marge.'),
}
CATALOG_THICKNESS_MM = 3


def catalog_id(family):
    return 'parametrique-' + _family(family)


def family_of(entry):
    """Family of a catalogue entry made by this generator, None for a drawn motif."""
    parametric = entry.get('parametric')
    return parametric['family'] if isinstance(parametric, dict) else None


def catalog_entry(family, folder, version=1):
    """Catalogue entry of a family at its defaults (900 × 1 800 × 3 mm) and its source written in
    `folder`, analysed as every catalogue reference. The library card shows this source; a project
    is always generated again at the thickness and settings chosen."""
    from hashlib import sha256
    from pathlib import Path
    from .cli import process
    folder = Path(folder)
    parameters = defaults(family, CATALOG_THICKNESS_MM)
    generated = generate(family, parameters, CATALOG_THICKNESS_MM)
    identifier = catalog_id(family)
    source = folder / f'{identifier}.svg'
    source.write_text(generated['svg'])
    width, height = parameters['width_mm'], parameters['height_mm']
    settings = Settings(panel_width_mm=width, panel_height_mm=height, thickness_mm=CATALOG_THICKNESS_MM)
    report = process(source, folder / identifier, settings)
    panels = report['panels']
    passed = all(p['geometry_status'] == 'checked_in_supported_scope' and not p['findings']
                 and p.get('dxf_roundtrip', {}).get('passed') for p in panels)
    if not passed:
        raise InputError(f'{identifier} : la référence par défaut porte des constats', code='parametric_bounds')
    area = sum(p['metrics']['metal_area_mm2'] for p in panels)
    checksum = sha256(source.read_bytes()).hexdigest()
    title, summary = CATALOG_TEXT[family]
    return {'id': identifier, 'version': version, 'title': title, 'summary': summary, 'category': 'decorative',
            'collection': 'parametric', 'family': 'geometric', 'parametric': {'family': family},
            'source': source.name, 'thumbnail': source.name, 'sourceSha256': checksum, 'thumbnailSha256': checksum,
            'polarity': 'filled_is_metal',
            'provenance': {'kind': 'parametric_generator', 'reference': f'{GENERATOR}:{family}@{GENERATOR_VERSION}'},
            'expectedGeometry': 'checked_in_supported_scope', 'panels': 1, 'panelWidthMm': width,
            'panelHeightMm': height,
            'reference': {'sourceSha256': checksum, 'panelWidthMm': width, 'panelHeightMm': height, 'panels': 1,
                          'gapMm': 30, 'thicknessMm': CATALOG_THICKNESS_MM, 'densityKgM3': DEFAULT_DENSITY,
                          'metalAreaMm2': area, 'massKg': sum(p['metrics']['mass_kg'] for p in panels),
                          'openAreaPercent': 100 * (1 - area / (width * height)),
                          'geometryStatus': 'checked_in_supported_scope', 'dxfRoundtrip': True}}


def install_catalog(folder):
    """Write the three family entries into the packaged catalogue, versions bumped on a new source.

    `python -c "from oxypanel.parametric_motifs import install_catalog; install_catalog('/tmp/x')"`."""
    import json
    import shutil
    from pathlib import Path
    from .motif_catalog import CATALOG_PATH, SOURCES, validate_catalog
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    path, sources = Path(str(CATALOG_PATH)), Path(str(SOURCES))
    catalog = json.loads(path.read_text(encoding='utf-8'))
    previous = {row['id']: row for row in catalog['entries']}
    entries = []
    for family in FAMILIES:
        row = catalog_entry(family, folder)
        old = previous.get(row['id'])
        if old:
            row['version'] = old['version'] + (old['sourceSha256'] != row['sourceSha256'])
        entries.append(row)
    catalog['entries'] = [row for row in catalog['entries'] if row.get('collection') != 'parametric'] + entries
    validate_catalog(catalog)
    for row in entries:
        shutil.copyfile(folder / row['source'], sources / row['source'])
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return entries


def catalog_preview(identifier, parameters, options):
    """`preview` of a catalogue entry, at the thickness and density the library will create it with."""
    from .motif_catalog import find_entry, motif_options
    family = family_of(find_entry(identifier))
    if family is None:
        raise InputError('Ce motif n’a pas de réglages paramétriques', code='schema')
    properties = motif_options(options)
    return {'motif': identifier, **preview(family, parameters, properties['thickness_mm'],
                                           density_kg_m3=properties['density_kg_m3'])}
