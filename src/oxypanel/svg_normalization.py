"""Explicit SVG normalization; physical declarations required, never a guessed DPI."""
import math
from pathlib import Path
import re

from defusedxml import ElementTree as ET

from .mechanical_case import file_digest
from .model import InputError
from .svg import NUMBER, numbers, parse_document, read_svg, write_svg

SVG = 'http://www.w3.org/2000/svg'
EDITORS = {'http://www.inkscape.org/namespaces/inkscape', 'http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd'}
UNITS = {'mm': 1, 'cm': 10, 'in': 25.4, 'pt': 25.4 / 72, 'pc': 25.4 / 6}


def physical_size(root):
    result = []
    for key in ('width', 'height'):
        match = re.fullmatch(rf'\s*({NUMBER})(mm|cm|in|pt|pc)\s*', root.get(key, ''))
        if match is None:
            raise InputError('Dimensions physiques du SVG inconnues. Renseignez une largeur et une hauteur en mm dans le fichier.',
                             code='svg_normalization_units')
        value = float(match[1]) * UNITS[match[2]]
        if not math.isfinite(value) or value <= 0:
            raise InputError('Dimensions physiques du SVG invalides.', code='svg_normalization_units')
        result.append(value)
    return result


STROKE_MODES = ('refuse', 'metal', 'ignore')


def normalize(source, target, settings, strokes='refuse'):
    """`strokes` decides what becomes of strokes wider than the tolerance (svg.read_svg): the
    normalized SVG holds filled surfaces only, so the choice lives in this record, not in settings."""
    if strokes not in STROKE_MODES:
        raise InputError('Choix des traits invalide.', code='schema')
    source, target = Path(source), Path(target)
    if source.stat().st_size > 10 * 1024 * 1024:
        raise InputError('SVG trop volumineux.', code='svg_normalization_limit')
    root = parse_document(source)
    if root.tag not in ('svg', f'{{{SVG}}}svg'):
        raise InputError('Document SVG requis.', code='schema')
    width, height = physical_size(root)
    if not math.isclose(width / height, settings.width_mm / settings.panel_height_mm, rel_tol=1e-9):
        raise InputError('Le format demandé ne garde pas les proportions physiques du SVG.', code='svg_normalization_ratio')
    if root.get('transform') or any(root.get(k, '0') not in ('0', '0.0') for k in ('x', 'y')):
        raise InputError('Aplatissez la transformation de la racine du SVG.', code='svg_normalization_unsupported')
    if root.get('viewBox') is not None:
        separator = r'(?:\s*,\s*|\s+)'
        if not re.fullmatch(rf'\s*{NUMBER}{separator}{NUMBER}{separator}{NUMBER}{separator}{NUMBER}\s*', root.get('viewBox')):
            raise InputError('Dimensions internes du SVG invalides.', code='schema')
        viewport = numbers(root.get('viewBox'))
    else:
        # Without viewBox, SVG user coordinates are CSS px. Physical lengths
        # determine the viewport through the fixed CSS conversion 96 px/in.
        viewport = [0, 0, width * 96 / 25.4, height * 96 / 25.4]
    if len(viewport) != 4 or min(viewport[2:]) <= 0:
        raise InputError('Dimensions internes du SVG invalides.', code='schema')
    x, y, w, h = viewport
    ratio = root.get('preserveAspectRatio', 'xMidYMid meet').split()
    if ratio == ['none']:
        if not math.isclose(width / w, height / h, rel_tol=1e-9):
            raise InputError('Le SVG demanderait un étirement non uniforme.', code='svg_normalization_ratio')
        align = 'xMinYMin'
    elif (len(ratio) in (1, 2) and re.fullmatch(r'x(Min|Mid|Max)Y(Min|Mid|Max)', ratio[0])
          and (len(ratio) == 1 or ratio[1] == 'meet')):
        align = ratio[0]
    else:
        raise InputError('Cadrage SVG non pris en charge : utilisez un ajustement sans découpe.',
                         code='svg_normalization_unsupported')
    scale = min(width / w, height / h)
    fx = {'Min': 0, 'Mid': .5, 'Max': 1}[align[1:4]]
    fy = {'Min': 0, 'Mid': .5, 'Max': 1}[align[5:8]]
    project_scale = settings.width_mm / width
    matrix = [scale * project_scale, 0, 0, scale * project_scale,
              (-x * scale + (width - w * scale) * fx) * project_scale,
              (-y * scale + (height - h * scale) * fy) * project_scale]
    if not all(math.isfinite(v) for v in matrix) or matrix[0] <= 0:
        raise InputError('Échelle SVG non calculable.', code='svg_normalization_ratio')
    removed_defs, removed_editor = 0, 0
    for element in root.iter():
        tag = element.tag.rsplit('}', 1)[-1]
        if tag in ('script', 'animate', 'animateTransform', 'animateMotion', 'set'):
            raise InputError('SVG dynamique à aplatir avant normalisation.', code='svg_normalization_unsupported')
    # Class stylesheets and internal <use> references are interpreted by read_svg,
    # which refuses any selector or reference it cannot reproduce exactly.
    ids = {e.get('id') for e in root.iter() if e.get('id')}
    uses = [e for e in root.iter() if e.tag.rsplit('}', 1)[-1] == 'use']
    rendered = [e for e in root.iter() if e.tag.rsplit('}', 1)[-1] != 'defs']
    def unsupported(element, key, value):
        if 'url(' in value:
            return True
        if key.rsplit('}', 1)[-1] != 'href':
            return False
        return element not in uses or not value.startswith('#') or value[1:] not in ids
    if any(unsupported(e, key, value) for e in rendered for key, value in e.attrib.items()):
        raise InputError('Références SVG à aplatir avant normalisation.', code='svg_normalization_unsupported')
    for parent in list(root.iter()):
        for child in list(parent):
            namespace = child.tag.split('}')[0][1:] if child.tag.startswith('{') else ''
            tag = child.tag.rsplit('}', 1)[-1]
            if tag == 'defs' and namespace in ('', SVG) and not uses:
                parent.remove(child)
                removed_defs += 1
            elif namespace in EDITORS and tag == 'namedview':
                parent.remove(child)
                removed_editor += 1
            elif namespace in ('', SVG) and tag == 'metadata':
                parent.remove(child)
                removed_editor += 1
        for key in list(parent.attrib):
            if key.startswith('{') and key.split('}')[0][1:] in EDITORS:
                del parent.attrib[key]
                removed_editor += 1
    for e in root.iter():
        if e.tag.startswith('{') and e.tag.split('}')[0][1:] != SVG:
            raise InputError('Élément SVG de namespace inconnu.', code='svg_normalization_unsupported')
    attributes = {k: v for k, v in root.attrib.items()
                  if k not in ('width', 'height', 'viewBox', 'preserveAspectRatio', 'x', 'y')}
    canonical = ET.fromstring(f'<svg xmlns="{SVG}"/>')
    canonical.attrib.update(width=f'{settings.width_mm}mm', height=f'{settings.panel_height_mm}mm',
                            viewBox=f'0 0 {settings.width_mm} {settings.panel_height_mm}')
    group = ET.fromstring(f'<g xmlns="{SVG}"/>')
    group.attrib.update(attributes)
    group.set('transform', 'matrix(' + ' '.join(str(v) for v in matrix) + ')')
    group.extend(list(root))
    canonical.append(group)
    temporary = target.with_suffix('.normalizing.svg')
    try:
        temporary.write_bytes(ET.tostring(canonical, encoding='utf-8'))
        geometry, svg_read = read_svg(temporary, settings.width_mm, settings.panel_height_mm, settings.tolerance_mm,
                                      strokes, return_report=True)
        write_svg(target, geometry, settings.width_mm, settings.panel_height_mm)
        reread = read_svg(target, settings.width_mm, settings.panel_height_mm, settings.tolerance_mm)
        difference = geometry.symmetric_difference(reread).area
        from .dxf import compare
        comparison = compare(geometry, reread, settings.tolerance_mm)
        if difference > max(1e-7, geometry.area * 1e-10) or not comparison['passed']:
            raise InputError('La normalisation modifierait les contours.', code='svg_normalization_unsupported')
    finally:
        temporary.unlink(missing_ok=True)
    return {'schema_version': 1, 'kind': 'SvgNormalization', 'original_sha256': file_digest(source),
            'normalized_sha256': file_digest(target), 'physical_size_mm': [width, height],
            'viewport': viewport, 'source_to_project_mm': matrix, 'project_scale': project_scale,
            'preserve_aspect_ratio': align + ' meet', 'css_px_per_inch': 96,
            'removed_unused_defs': removed_defs, 'removed_editor_metadata': removed_editor,
            'area_difference_mm2': difference, 'roundtrip': comparison, 'recovery': 'original',
            'strokes': strokes, 'svg_read': svg_read}
