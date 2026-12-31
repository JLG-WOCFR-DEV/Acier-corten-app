"""Managed local copies of catalogue motifs; no source or directory dialog."""
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import tempfile
import unicodedata
import re
from .model import InputError
from . import projects
from .motif_catalog import find_entry, open_motif, motif_options


def library_root():
    if sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    elif sys.platform == 'win32':
        base = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local')
    else:
        configured = os.environ.get('XDG_DATA_HOME', '')
        base = Path(configured) if configured and Path(configured).is_absolute() else Path.home() / '.local' / 'share'
    return base / 'acier-corten-app' / 'projects'


def create_draft(identifier, *, root=None, options=None):
    row = find_entry(identifier)
    properties = motif_options(options)
    root = Path(root) if root is not None else library_root()
    slug = unicodedata.normalize('NFKD', row['title']).encode('ascii', 'ignore').decode().lower()
    slug = re.sub('[^a-z0-9]+', '-', slug).strip('-')[:48] or row['id']
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    staging = None
    try:
        root.mkdir(parents=True, exist_ok=True)
        from .project_creation import prepared_target
        managed = prepared_target('create_motif_draft')
        # mkdir is exclusive even when two processes start at the same time.
        staging = managed or Path(tempfile.mkdtemp(prefix=f'.creating-{slug}-{stamp}-', dir=root))
        open_motif(staging, identifier, options=properties)
        _, project = projects.load(staging)
        project['name'] = row['title']
        projects.save(staging, project)
        if managed is not None:
            return projects.snapshot(staging)
        destination = root / staging.name.removeprefix('.creating-')
        if destination.exists():
            raise InputError('Destination déjà présente ; aucune donnée remplacée.')
        staging.rename(destination)
        staging = destination
        return projects.snapshot(destination)
    except (OSError, InputError) as error:
        location = f' Données conservées : {staging}.' if staging is not None else ''
        raise InputError(f'Création du brouillon interrompue : {error}.{location}', code='draft_creation') from error


def _saved_revision(root, project):
    """The last analysed revision with its verified report, also when settings have changed since; else None."""
    found = [r for r in project['revisions'] if r['id'] == project['active_revision']]
    if len(found) != 1:
        return None
    folder = projects.local_file(root, found[0]['directory'])
    if projects.file_digest(folder/'report.json') != found[0]['report_sha256']:
        raise InputError('Rapport géométrique modifié')
    return found[0], folder, projects.read_json(folder/'report.json')


def _open_area_percent(root, project):
    """Open share of the current drawing, all panels together: read from its analysis, never computed here."""
    if project['dirty']:
        return None
    try:
        saved = _saved_revision(root, project)
        if saved is None:
            return None
        revision, _, report = saved
        settings = revision['settings']
        gross = settings['panel_width_mm']*settings['panel_height_mm']*len(report['panels'])
        metal = sum(panel['metrics']['metal_area_mm2'] for panel in report['panels'])
        value = 100*(1-metal/gross)
        return value if 0 <= value <= 100 else None
    except (InputError, OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
        return None  # The library still lists the project; opening it explains the damage.


def project_drawing(path):
    """Cut drawings of a project's last analysis, for the library. Reads saved files only."""
    root, project = projects.load(path)
    saved = _saved_revision(root, project)
    result = {'path': str(path), 'revision': None, 'current': False, 'panel_width_mm': None, 'panel_height_mm': None,
              'panels': []}
    if saved is None:
        return result
    revision, folder, report = saved
    drawings = []
    for index in range(1, len(report['panels'])+1):
        name = f'panel-{index:02d}.svg'
        source = projects.local_file(folder, name)
        if projects.file_digest(source) != report['artifacts'][name]:
            raise InputError('Artefact géométrique modifié')
        if source.stat().st_size > projects.MAX_SVG_PREVIEW_BYTES:
            raise InputError('Dessin trop lourd pour la bibliothèque')
        drawings.append(source.read_text(encoding='utf-8'))
    return {**result, 'revision': revision['id'], 'current': not project['dirty'],
            'panel_width_mm': revision['settings']['panel_width_mm'],
            'panel_height_mm': revision['settings']['panel_height_mm'], 'panels': drawings}


def _project_row(folder):
    try:
        root, project = projects.load(folder)
        catalog = project['source'].get('catalog')
        origin = project.get('variant_origin')
        origin_name = origin.get('name') if isinstance(origin, dict) else None
        return {'path': str(folder), 'name': project['name'], 'created_utc': project['created_utc'],
                'summary': {'updated_utc': project.get('updated_utc'),
                            'source_name': project['source']['original_name'],
                            'source_sha256': project['source']['sha256'],
                            'origin_name': origin_name if isinstance(origin_name, str) else None,
                            'catalog_id': catalog.get('id') if isinstance(catalog, dict) else None,
                            'open_area_percent': _open_area_percent(root, project),
                            'revision': project['active_revision'], 'dirty': project['dirty'],
                            'settings': project['settings'], 'raster': project['raster'],
                            'material': project['mechanical']['material'],
                            'support': project['mechanical']['support'],
                            'loads': project['mechanical']['loads']},
                'state': 'recoverable' if folder.name.startswith('.creating-') else 'ready'}
    except (InputError, OSError, ValueError) as error:
        return {'path': str(folder), 'name': folder.name, 'state': 'incomplete', 'error': str(error)}


def _projects_folder_entries(folder, library):
    """Projects saved in the user's projects folder: imports land there, not in the managed library.

    The folder is the user's: only subfolders holding a project file are listed, and a missing or unreadable
    folder lists nothing rather than refusing the library."""
    try:
        folder = Path(folder)
        if not folder.is_absolute() or not folder.is_dir() or folder.resolve() == library.resolve():
            return []
        return [p for p in folder.iterdir()
                if p.is_dir() and not p.is_symlink() and not p.name.startswith('.') and (p/'project.json').is_file()]
    except OSError:
        return []


def list_drafts(*, root=None, folders=()):
    root = Path(root) if root is not None else library_root()
    extra = [entry for folder in folders for entry in _projects_folder_entries(folder, root)]
    if not root.exists():
        library = []
    else:
        try:
            library = [p for p in root.iterdir() if p.is_dir() and not p.is_symlink() and p.name not in ('.project-creations','.creation-repairs')]
        except OSError as error:
            raise InputError(f'Bibliothèque locale inaccessible : {root} : {error}', code='draft_access') from error
    seen, entries = set(), []
    for entry in library + extra:
        if str(entry) not in seen:
            seen.add(str(entry))
            entries.append(entry)

    def modified(path):
        try:
            return path.stat().st_mtime
        except OSError:
            return 0

    rows = [_project_row(folder) for folder in sorted(entries, key=modified, reverse=True)]
    if not root.exists():
        return {'directory': str(root), 'drafts': rows}
    from .project_creation import library_preparations
    return {'directory': str(root), 'drafts': rows, **(library_preparations(root) or {})}
