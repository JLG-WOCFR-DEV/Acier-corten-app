"""Export a verified, applied panel revision without overwriting existing files."""
from pathlib import Path
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

from shapely import wkt
from . import projects
from .dxf import compare
from .dxf_check import proof
from .mechanical_case import file_digest, strict
from .model import InputError, Settings
from .svg import read_svg

# A dense motif without arcs (10 564 sides) takes about 50 s on the Mac mini; this leaves a loaded machine room.
STEP_TIMEOUT_SECONDS = 300


def export_dxf(root, panel, destination, expected_revision):
    return _export(root, panel, destination, expected_revision, 'dxf')


def export_svg(root, panel, destination, expected_revision):
    return _export(root, panel, destination, expected_revision, 'svg')


def export_step(root, panel, destination, expected_revision):
    """Flat panel extruded to its thickness, for an assembly model. The DXF stays the cutting file."""
    return _export(root, panel, destination, expected_revision, 'step')


def _write_step(source, target, settings, panel):
    """Build the solid from the checked DXF in its own process; return its reread section and measures."""
    with tempfile.TemporaryDirectory(prefix='acier-step-') as work:
        try:
            done = subprocess.run([sys.executable, '-m', 'oxypanel.step_worker', str(source), str(target), work,
                '--thickness', str(settings.thickness_mm), '--height', str(settings.panel_height_mm),
                '--tolerance', str(settings.tolerance_mm), '--name', f'Panneau-{panel:02d}'],
                capture_output=True, text=True, timeout=STEP_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired as error:
            raise InputError(f'Export STEP interrompu après {STEP_TIMEOUT_SECONDS} s : motif trop dense. '
                             'Les exports DXF et SVG restent disponibles.') from error
        if done.returncode:
            lines = (done.stderr.strip() or 'arrêt sans message').splitlines()
            if 'Gmsh indisponible' in done.stderr:
                raise InputError('Export STEP indisponible : Gmsh n’est pas installé. '
                                 'Les exports DXF et SVG restent disponibles.')
            raise InputError(f'Export STEP impossible : {lines[-1]}. Les exports DXF et SVG restent disponibles.')
        return wkt.loads((Path(work)/'section.wkt').read_text()), json.loads((Path(work)/'measures.json').read_text())


def _solid_matches(measures, geometry, settings):
    regions = len(getattr(geometry, 'geoms', [geometry]))
    return (measures['solids'] == measures['back_faces'] == regions and not measures['loose_shapes']
            and math.isclose(measures['thickness_mm'], settings.thickness_mm, abs_tol=1e-3)
            and math.isclose(measures['volume_mm3'], measures['section_area_mm2']*settings.thickness_mm, rel_tol=1e-6))


def _export(root, panel, destination, expected_revision, format):
    label=format.upper()
    with projects.project_writer(root):
        root, project = projects.load(root)
        revision, folder, report = projects.active(root, project)
        if expected_revision != revision['id']:
            raise InputError('La révision a changé : relancez l’export du panneau courant.')
        if type(panel) is not int or not 1 <= panel <= len(report['panels']):
            raise InputError('Panneau inconnu')
        result = report['panels'][panel-1]
        if (result['geometry_status'] == 'rejected'
                or not result.get('dxf_roundtrip', {}).get('passed')):
            raise InputError(f'{label} indisponible : appliquez les corrections puis réanalysez le panneau.')
        if not isinstance(destination, str) or not destination.strip():
            raise InputError(f'Destination {label} requise.')
        target = Path(destination).expanduser().resolve()
        if target.suffix.lower() != '.'+format:
            raise InputError(f'Le fichier de destination doit porter l’extension .{format}.')
        if target.is_relative_to(root.resolve()):
            raise InputError(f'Exportez le {label} hors du dossier du projet pour conserver ses sources et révisions.')
        if target.exists():
            raise InputError('Destination déjà présente ; aucun fichier remplacé.')
        if not target.parent.is_dir():
            raise InputError('Le dossier de destination doit exister.')
        settings = strict(Settings, project['settings'])
        geometry = wkt.loads((folder/f'panel-{panel:02d}.wkt').read_text())
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(prefix=f'.acier-{format}-', suffix='.'+format, dir=target.parent, delete=False) as stream:
                temporary = Path(stream.name)
                if format != 'step':
                    with (folder/f'panel-{panel:02d}.{format}').open('rb') as source:
                        shutil.copyfileobj(source, stream)
                    stream.flush()
                    os.fsync(stream.fileno())
            extra = {}
            if format == 'step':
                reread, solid = _write_step(folder/f'panel-{panel:02d}.dxf', temporary, settings, panel)
                with temporary.open('rb') as written:
                    os.fsync(written.fileno())
                extra = {'solid': solid, 'purpose': 'assembly_reference_not_for_cutting'}
            elif format == 'svg':
                reread = read_svg(temporary, settings.panel_width_mm, settings.panel_height_mm, settings.tolerance_mm)
            roundtrip = (proof(temporary, geometry, settings, f'Panneau {panel}', result['dxf_roundtrip']) if format == 'dxf'
                         else compare(geometry, reread, settings.tolerance_mm))
            if not roundtrip['passed'] or (format == 'step' and not _solid_matches(solid, geometry, settings)):
                raise InputError(f'Le {label} relu ne correspond pas à la géométrie appliquée ; export interrompu.')
            sha256 = file_digest(temporary)
            # Exclusive publication also protects against a destination created during verification.
            os.link(temporary, target)
            return {'file': str(target), 'sha256': sha256, 'revision': revision['id'],
                    'panel': panel, 'format': format, f'{format}_roundtrip': roundtrip,
                    'geometry_status': result['geometry_status'],
                    'findings': result['findings'], 'manufacturing_status': result['manufacturing_status'], **extra}
        except OSError as error:
            raise InputError(f'Export {label} interrompu : {error}. Aucun fichier existant remplacé.') from error
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
