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


def _project_row(folder):
    try:
        _, project = projects.load(folder)
        origin = project.get('variant_origin')
        origin_name = origin.get('name') if isinstance(origin, dict) else None
        return {'path': str(folder), 'name': project['name'], 'created_utc': project['created_utc'],
                'summary': {'updated_utc': project.get('updated_utc'),
                            'source_name': project['source']['original_name'],
                            'source_sha256': project['source']['sha256'],
                            'origin_name': origin_name if isinstance(origin_name, str) else None,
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
