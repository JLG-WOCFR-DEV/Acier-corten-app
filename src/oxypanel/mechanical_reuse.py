"""Reuse only project-owned, inventoried CalculiX or Code_Aster outputs."""

from contextvars import ContextVar
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess

from .mechanical_case import file_digest, read_json
from .model import InputError
from .solver_runner import IMAGES

# Scoped to one native request. A fresh CLI run always recomputes.
previous_result = ContextVar("previous_mechanical_result", default=None)


def checked_previous(out, record):
    previous = previous_result.get()
    if previous is None:
        return None
    folder, expected = previous
    try:
        if file_digest(folder / "manifest.json") != expected:
            return None
        if out.name.startswith("level-"):
            manifest = read_json(folder / "manifest.json")["files"]
            level = folder / out.name
            if file_digest(level / "manifest.json") != manifest[f"{out.name}/manifest.json"]:
                return None
            folder = level
        files = read_json(folder / "manifest.json")["files"]
        from .mechanical_study import verified_json

        prior = verified_json(folder, "run.json")
        if (
            prior["execution_status"] != "completed"
            or prior["numerical_status"] != "satisfactory"
            or not prior.get("engine_files_match_loaded")
            or prior["source_sha256"] != record["source_sha256"]
            or prior["versions"] != record["versions"]
            or prior["engine_sha256"] != record["engine_sha256"]
        ):
            return None
        mesh = Path(prior["artifacts"]["mesh"])
        if mesh.is_absolute() or ".." in mesh.parts or len(mesh.parts) != 2:
            return None
        if (
            prior["case"]["mesh"] != record["case"]["mesh"]
            or prior["case"]["height_mm"] != record["case"]["height_mm"]
            or prior["mesh"]["gmsh_version"] != version("gmsh")
        ):
            return None
        identical = prior["solver"] == record["solver"] and prior["input_sha256"] == record["input_sha256"]
        if identical:
            identical = same_solver_image(record["solver"], prior["solver_execution"].get("image_id"))
        return folder, files, mesh, prior, identical
    except (OSError, ValueError, KeyError, TypeError, PackageNotFoundError, subprocess.SubprocessError):
        return None


def same_solver_image(solver, expected):
    if not expected:
        return False
    try:
        probe = subprocess.run(
            ["docker", "image", "inspect", IMAGES[solver], "--format", "{{.Id}}"],
            timeout=3,
            capture_output=True,
            text=True,
        )
        return probe.returncode == 0 and probe.stdout.strip() == expected
    except (OSError, subprocess.SubprocessError):
        return False


def resumable_image(folder, solver, study):
    try:
        if study:
            levels = read_json(folder / "study.json")["runs"]
            names = [item["directory"] for item in levels]
            if not names or any(Path(name).name != name or name in (".", "..") for name in names):
                return False
            images = {read_json(folder / name / "run.json")["solver_execution"]["image_id"] for name in names}
        else:
            images = {read_json(folder / "run.json")["solver_execution"]["image_id"]}
        return len(images) == 1 and same_solver_image(solver, images.pop())
    except (OSError, ValueError, KeyError, TypeError):
        return False


def copy_verified(folder, files, out, names):
    # Copy to a fresh sibling before exposing any prior artifacts in the new run.
    with TemporaryDirectory(prefix=".reuse-", dir=out.parent) as tmp:
        stage = Path(tmp)
        for name in names:
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise InputError("Chemin du calcul précédent incompatible.")
            source = folder / relative
            if source.resolve() != source.absolute():
                raise InputError("Lien dans les résultats précédents.")
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            if file_digest(target) != files[name]:
                raise InputError("Résultat précédent modifié pendant sa lecture.")
        children = list(stage.iterdir())
        if any((out / p.name).exists() for p in children):
            raise InputError("La destination du cache doit être libre.")
        published = []
        try:
            for item in children:
                item.rename(out / item.name)
                published.append(item)
        except BaseException:
            for item in reversed(published):
                (out / item.name).rename(item)
            raise
