"""Independent project copies, using the verified full-backup contract.

With `adaptation`, the copy holds the drawing carried to another format instead: a new project, whose history
starts there, since the revisions and calculations of the original describe another panel."""
from pathlib import Path
import tempfile

from . import projects
from .drafts import library_root
from .mechanical_case import file_digest
from .model import InputError
from .project_backup import backup_project, restore_project


def duplicate_project(source, expected_updated_utc, *, name=None, root=None, adaptation=None):
    if not isinstance(expected_updated_utc, str) or not expected_updated_utc:
        raise InputError('Version du projet requise avant duplication', code='schema')
    if name is not None and (not isinstance(name, str) or not name.strip() or len(name.strip()) > 120):
        raise InputError('Nom de variante requis, limité à 120 caractères', code='schema')
    library = Path(root) if root is not None else library_root()
    with projects.project_writer(source) as source:
        _, original = projects.load(source)
        if original['updated_utc'] != expected_updated_utc:
            raise InputError('Le projet a changé. Rouvrez-le avant de créer une variante.', code='variant_conflict')
        if library.resolve().is_relative_to(source):
            raise InputError('La bibliothèque de variantes doit être hors du projet source')
        library.mkdir(parents=True, exist_ok=True)
        from .project_creation import prepared_target
        managed = prepared_target('duplicate_project')
        staging = managed.parent if managed is not None else Path(tempfile.mkdtemp(prefix='.creating-variant-', dir=library))
        archive = staging/'source.acier.zip'
        copy = staging/'project'
        try:
            if adaptation is not None:
                from .format_adaptation import build_copy
                project = build_copy(source, adaptation, copy)
                checked = None
            else:
                checked = backup_project(source, archive)
                restore_project(archive, copy)
                _, project = projects.load(copy)
            origin = {'schema_version': 1, 'name': original['name'],
                      'project_sha256': file_digest(source/'project.json'),
                      'source_sha256': original['source']['sha256'],
                      'active_revision': original['active_revision'],
                      **({'backup_sha256': checked['sha256']} if checked else {}), 'created_utc': projects.stamp()}
            project['name'] = name.strip() if name is not None else original['name'][:108]+' — variante'
            project['created_utc'] = origin['created_utc']
            project['variant_origin'] = origin
            from . import workshop_profile
            profile = workshop_profile.load(copy)["profile"]
            sidecars = {}
            if adaptation is None and any(row["availability"] == "confirmed" for row in profile.get("stock", [])):
                from .cutting_workflow import load_project_brief
                new_profile = {**workshop_profile.new_order(profile), "revision": profile["revision"]+1}
                sidecars[workshop_profile.FILENAME] = new_profile
                brief = load_project_brief(copy)
                if brief and brief.get("workshop_sha256") == workshop_profile.digest(profile):
                    sidecars["cutting-brief.json"] = {**brief, "workshop_sha256": workshop_profile.brief_signature(profile)}
                project.update(dirty=True, stock_geometry={})
            projects.save(copy, project, sidecars=sidecars)
            if adaptation is not None:
                projects.analyze_project(copy)
            if managed is not None:
                return projects.snapshot(copy)
            # Publish into an exclusively reserved directory. project.json is the
            # last file moved, so an interrupted publication is never a ready copy.
            destination = Path(tempfile.mkdtemp(prefix='variante-', dir=library))
            for path in copy.iterdir():
                if path.name != 'project.json':
                    path.rename(destination/path.name)
            (copy/'project.json').rename(destination/'project.json')
            result = projects.snapshot(destination)
            archive.unlink(missing_ok=True)
            copy.rmdir()
            staging.rmdir()
            return result
        except Exception as exc:
            location = locals().get('destination', staging)
            raise InputError(f'Création de variante interrompue : {exc}. Préparation conservée : {location} ; {staging}',
                             code='variant_creation') from exc
