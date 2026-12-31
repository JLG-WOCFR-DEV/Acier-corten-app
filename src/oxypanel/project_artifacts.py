"""Validate and synchronize immutable files before publishing project references."""

from pathlib import Path
import os

from .mechanical_case import digest, file_digest
from .model import InputError

MAX_FILES = 20000
MAX_BYTES = 4 * 1024**3
MAX_FILE_BYTES = 1024**3


def validate(root, project, sidecars=None, *, sync=False):
    from . import review_journal as journal

    root = Path(root)
    files = {}
    total = 0

    def add(relative, expected=None):
        nonlocal total
        path = journal._safe(root, relative)
        if not path.is_file():
            raise InputError("Artefact référencé absent ; publication refusée")
        size = path.stat().st_size
        if str(relative) not in files:
            total += size
            if size > MAX_FILE_BYTES or total > MAX_BYTES or len(files) >= MAX_FILES:
                raise InputError("Artefacts référencés trop volumineux")
            files[str(relative)] = path
        if expected is not None and file_digest(path) != expected:
            raise InputError("Artefact référencé modifié ; publication refusée")
        return path

    def definition_binding(reference):
        if reference.get("recipe_definition"):
            definition = journal._read(add(reference["recipe_definition"]))
            if digest(definition) != Path(reference["recipe_definition"]).stem or digest(
                definition.get("steps")
            ) != reference.get("recipe_sha256"):
                raise InputError("Définition de recette modifiée")

    versions = project.get("source_versions", [project["source"]])
    for version in versions:
        add(version["path"], version["sha256"])
        definition_binding(version)
    for revision in project["revisions"]:
        definition_binding(revision)
        directory = Path(revision["directory"])
        report = journal._read(add(str(directory / "report.json"), revision["report_sha256"]))
        artifacts = report.get("artifacts")
        if not isinstance(artifacts, dict):
            raise InputError("Inventaire géométrique absent")
        for name, expected in artifacts.items():
            add(str(directory / name), expected)
        for index, path in enumerate(journal._safe(root, directory).rglob("*")):
            if index >= MAX_FILES:
                raise InputError("Révision trop volumineuse")
            journal._safe(root, str(path.relative_to(root)))
            if not path.is_dir():
                add(str(path.relative_to(root)))
    for record in project["history"]:
        # Legacy results remain readable/unreadable through their original
        # consumer. Newly created records carry immutable bindings explicitly.
        if record.get("input_sha256") is None:
            continue
        directory = Path(record["directory"])
        add(str(directory / "input-case.json"), record["input_sha256"])
        if record.get("result_manifest_sha256") is not None:
            result = directory / "result"
            inventory = journal._read(add(str(result / "manifest.json"), record["result_manifest_sha256"]))
            if (
                set(inventory) != {"schema_version", "files"}
                or type(inventory.get("schema_version")) is not int
                or inventory["schema_version"] != 1
                or not isinstance(inventory["files"], dict)
            ):
                raise InputError("Inventaire de calcul incompatible")
            filename = "study.json" if record["study"] else "run.json"
            if filename not in inventory["files"]:
                raise InputError("Résumé de calcul absent de son inventaire")
            for name, expected in inventory["files"].items():
                add(str(result / name), expected)
            from . import projects

            projects.bound_result(root, project, record)
    for name, value in (sidecars or {}).items():
        if name.startswith("recipes/") and name.endswith(("/recipe.json", "/recipe.previous.json")):
            source = value.get("source")
            if not isinstance(source, dict):
                raise InputError("Source de recette absente")
            add(str(Path(name).parent / source["path"]), source["sha256"])
    from .frozen_pieces import validate_refs, inspect as inspect_frozen

    for ref in validate_refs(project):
        directory = Path(ref["directory"])
        manifest_path = add(str(directory / "manifest.json"), ref["manifest_sha256"])
        manifest = journal._read(manifest_path)
        inspected = inspect_frozen(journal._safe(root, ref["directory"]))
        if inspected["approval_sha256"] != ref["approval_sha256"] or inspected["revision"] != ref["revision"]:
            raise InputError("Référence de pièces approuvées différente de son contenu")
        for name, expected in manifest["files"].items():
            add(str(directory / name), expected["sha256"])
    from .workshop_exports import validate_records, verified_archive
    for record in validate_records(project):
        journal._safe(root, record['directory'])
        if record['archive_sha256'] is not None and record['state'] != 'cancelled':
            add(record['directory'] + '/package.zip', record['archive_sha256'])
            verified_archive(root, record)
    if sync:
        folders = {root}
        for path in files.values():
            with path.open("rb") as stream:
                os.fsync(stream.fileno())
            folder = path.parent
            while folder != root:
                folders.add(folder)
                folder = folder.parent
        for folder in sorted(folders, key=lambda path: len(path.parts), reverse=True):
            journal._sync(folder)
    return list(files)
