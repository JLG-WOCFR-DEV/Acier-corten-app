"""Transient source/mask/contour comparison. Never writes a project revision."""
import base64
from contextlib import nullcontext
from dataclasses import asdict
import hashlib
import io
import json
from pathlib import Path
import tempfile
from xml.etree import ElementTree as ET

from PIL import Image

from . import projects
from .import_framing import active as active_framing, context
from .mechanical_case import digest, file_digest, read_json, strict
from .model import InputError, Settings
from .raster_cleanup import validate as validate_raster
from .source_import import validate_contract

MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_LAYER_CHARS = 1024 * 1024


def _identity(project, updated, source, revision):
    if (project['updated_utc'] != updated or project['source']['sha256'] != source
            or project['active_revision'] != revision):
        raise InputError('Le projet a changé. Actualisez la comparaison.', code='import_preview_conflict')


def _bytes(folder, record):
    path = projects.local_file(folder, record['path'])
    if path.stat().st_size > 64 * 1024 * 1024:
        raise InputError('Aperçu trop volumineux.', code='import_preview_limit')
    data = path.read_bytes()
    if len(data) != record['bytes'] or hashlib.sha256(data).hexdigest() != record['sha256']:
        raise InputError('Pièce de comparaison modifiée.', code='import_preview_conflict')
    return data


def _image_svg(data, info, matrix, settings, panel, scale=1):
    with Image.open(io.BytesIO(data)) as image:
        if image.size != (info['width'] * scale, info['height'] * scale):
            raise InputError('Dimensions de comparaison incompatibles.', code='import_preview_conflict')
        image.thumbnail((512, 512))
        image = image.convert('RGB')
        output = io.BytesIO()
        image.save(output, format='PNG')
    x = (panel - 1) * (settings.panel_width_mm + settings.gap_mm)
    a, b, c, d, e, f = matrix
    uri = 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode()
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {settings.panel_width_mm} '
            f'{settings.panel_height_mm}" overflow="hidden"><rect width="100%" height="100%" fill="white"/>'
            f'<image x="0" y="0" width="{info["width"]}" height="{info["height"]}" '
            f'transform="matrix({a} {b} {c} {d} {e-x} {f})" preserveAspectRatio="none" href="{uri}"/></svg>')


def preview(root, updated, source_sha256, revision, settings, raster, panel):
    root, project = projects.load(root)
    _identity(project, updated, source_sha256, revision)
    settings = strict(Settings, settings)
    raster = validate_raster(raster)
    if type(panel) is not int or not 1 <= panel <= settings.panels:
        raise InputError('Panneau de comparaison inconnu.', code='schema')
    framing = active_framing(project)
    wanted = digest(context(asdict(settings), raster, framing))
    folder, report = None, None
    if revision is not None:
        entry = next(r for r in project['revisions'] if r['id'] == revision)
        candidate = projects.local_file(root, entry['directory'])
        if file_digest(candidate / 'report.json') != entry['report_sha256']:
            raise InputError('Rapport de comparaison modifié.', code='import_preview_conflict')
        saved = read_json(candidate / 'report.json')
        contract = saved.get('source_import')
        if contract and contract['input']['sha256'] == source_sha256 and contract['context_sha256'] == wanted:
            validate_contract(root, candidate, contract)
            folder, report = candidate, saved
    reused = folder is not None
    with nullcontext(str(folder)) if reused else tempfile.TemporaryDirectory(prefix='acier-import-preview-') as temp:
        folder = Path(temp)
        if not reused:
            from .cli import process
            report = process(projects.local_file(root, project['source']['path']), folder, settings,
                             threshold=raster['threshold'], invert=raster['invert'], raster_options=raster,
                             import_origin=project.get('import_origin'), source_root=root,
                             input_version=project['source'], import_framing=framing,
                             replay_corners=False)
        contract = report['source_import']
        info = contract['input_metadata']
        panel_file = f'panel-{panel:02d}.svg'
        contour_path = projects.local_file(folder, panel_file)
        if contour_path.stat().st_size > MAX_LAYER_CHARS:
            raise InputError('Contours trop denses pour la comparaison.', code='import_preview_limit')
        data = contour_path.read_bytes()
        if hashlib.sha256(data).hexdigest() != report['artifacts'].get(panel_file):
            raise InputError('Contours de comparaison modifiés.', code='import_preview_conflict')
        contours = data.decode('utf-8')
        source_svg, mask_svg = contours, None
        if info['format'] == 'raster':
            matrix = contract['physical_mapping']['matrix']
            source_svg = _image_svg(_bytes(folder, contract['normalized']), info, matrix, settings, panel)
            mask = contract['preprocessing'][2]['artifacts']['mask']
            repair = contract['preprocessing'][2].get('mask_repair', {})
            mask_svg = _image_svg(_bytes(folder, mask), info, matrix, settings, panel, repair.get('scale', 1))
        # Render outlines from the already checked geometry, not a second conversion.
        tree = ET.fromstring(contours)
        for element in tree.iter():
            if element.tag.rsplit('}', 1)[-1] == 'path':
                element.set('fill', 'none')
                element.set('stroke', '#171717')
                element.set('stroke-width', '1.5')
                element.set('vector-effect', 'non-scaling-stroke')
        outlines = ET.tostring(tree, encoding='unicode')
        result = {'schema_version': 1, 'kind': 'ImportPreview', 'purpose': 'transient_import_preview_not_revision',
                  'persisted': False, 'path': str(root), 'updated_utc': updated, 'source_sha256': source_sha256,
                  'base_revision': revision, 'settings': asdict(settings), 'raster': raster,
                  'context_sha256': wanted, 'panel': panel, 'units': 'mm', 'reused_geometry': reused,
                  'layers': {'source_svg': source_svg, 'mask_svg': mask_svg, 'contours_svg': outlines},
                  'limits': {'response_bytes': MAX_RESPONSE_BYTES, 'layer_chars': MAX_LAYER_CHARS},
                  'cleanup': report.get('raster_cleanup')}
        if 'mask_repair' in report.get('raster', {}):
            result.update(mask_repair=report['raster']['mask_repair'], mm_per_pixel=report['raster']['mm_per_pixel'])
        if 'reading_doubt' in report.get('raster', {}):
            result['reading_doubt'] = report['raster']['reading_doubt']
        if 'svg_read' in report:
            result['svg_read'] = report['svg_read']
        if (any(len(v) > MAX_LAYER_CHARS for v in result['layers'].values() if v is not None)
                or len(json.dumps(result, ensure_ascii=False).encode()) > MAX_RESPONSE_BYTES):
            raise InputError('Aperçu trop volumineux.', code='import_preview_limit')
    _, current = projects.load(root)
    _identity(current, updated, source_sha256, revision)
    return result
