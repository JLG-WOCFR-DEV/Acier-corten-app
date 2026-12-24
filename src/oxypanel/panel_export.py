"""Export a verified, applied panel revision without overwriting existing files."""
from pathlib import Path
import os
import shutil
import tempfile

from shapely import wkt
from . import projects
from .dxf import compare
from .dxf_check import proof
from .mechanical_case import file_digest, strict
from .model import InputError, Settings
from .svg import read_svg


def export_dxf(root, panel, destination, expected_revision):
    return _export(root, panel, destination, expected_revision, 'dxf')


def export_svg(root, panel, destination, expected_revision):
    return _export(root, panel, destination, expected_revision, 'svg')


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
                with (folder/f'panel-{panel:02d}.{format}').open('rb') as source:
                    shutil.copyfileobj(source, stream)
                stream.flush()
                os.fsync(stream.fileno())
            roundtrip = (proof(temporary, geometry, settings, f'Panneau {panel}', result['dxf_roundtrip']) if format=='dxf'
                         else compare(geometry, read_svg(temporary, settings.panel_width_mm, settings.panel_height_mm,
                                                         settings.tolerance_mm), settings.tolerance_mm))
            if not roundtrip['passed']:
                raise InputError(f'Le {label} relu ne correspond pas à la géométrie appliquée ; export interrompu.')
            sha256 = file_digest(temporary)
            # Exclusive publication also protects against a destination created during verification.
            os.link(temporary, target)
            return {'file': str(target), 'sha256': sha256, 'revision': revision['id'],
                    'panel': panel, 'format': format, f'{format}_roundtrip': roundtrip,
                    'geometry_status': result['geometry_status'],
                    'findings': result['findings'], 'manufacturing_status': result['manufacturing_status']}
        except OSError as error:
            raise InputError(f'Export {label} interrompu : {error}. Aucun fichier existant remplacé.') from error
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
