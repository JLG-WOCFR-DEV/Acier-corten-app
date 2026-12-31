"""Roadmap C5: complete screening runs of an interrupted reinforcement search, for its next launch.

Only a finished, numerically satisfactory run is stored, under the digest of everything that decides
its result: case, model contour, mesh, solver image, engine files and library versions. Verification
runs are never reused. The folder disappears with the first search that reaches its end."""

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import os
import shutil
import subprocess
import uuid
import zipfile

import numpy as np

from .mechanical_case import digest, file_digest, read_json, write_json

FOLDER = "reinforcement-search-resume"
MAX_RUNS = 40


def _solver_image(solver):
    from .solver_runner import IMAGES

    try:
        done = subprocess.run(
            ["docker", "image", "inspect", IMAGES[solver], "--format", "{{.Id}}"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return done.stdout.strip() or None if done.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _identity(solver):
    """What decides a result besides the case, or None when it cannot be established."""
    from . import mechanical

    image = _solver_image(solver)
    if image is None or mechanical._engine_identity() != mechanical._ENGINE_AT_IMPORT:
        return None
    try:
        versions = {name: version(name) for name in ("gmsh", "numpy", "shapely", "scipy")}
    except PackageNotFoundError:
        return None
    return {"solver": solver, "image": image, "engine": mechanical._ENGINE_AT_IMPORT, "versions": versions}


class ResumeStore:
    def __init__(self, folder, solver):
        self.folder, self._solver, self._known, self.reused = Path(folder), solver, None, 0

    def key(self, case):
        if self._known is None:
            self._known = (_identity(self._solver),)
        (identity,) = self._known
        # The label of a candidate is in the case name: it does not change the result.
        return None if identity is None else digest({**identity, "case": {**case.to_dict(), "name": ""}})

    def _paths(self, key):
        return [self.folder / f"{key}{suffix}" for suffix in (".npz", ".run.json", ".json")]

    def load(self, key):
        """(result, run.json path), or None unless every file is intact."""
        if key is None:
            return None
        fields, run, entry = self._paths(key)
        try:
            if any(path.is_symlink() for path in (self.folder, fields, run, entry)):
                return None
            data = read_json(entry)
            if (
                data["schema_version"] != 1
                or data["key"] != key
                or file_digest(fields) != data["fields_sha256"]
                or file_digest(run) != data["run_sha256"]
            ):
                return None
            with np.load(fields, allow_pickle=False) as stored:
                nodes, uz = stored["nodes"], stored["uz"]
                sens = None
                if "sens_points" in stored and "sens_energy" in stored:
                    sens_energy = stored["sens_energy"]
                    sens = {
                        "points": stored["sens_points"],
                        "energy": sens_energy,
                        "peak_energy": float(sens_energy.max()) if len(sens_energy) else 0.0,
                        "source": data.get("sensitivity_source"),
                    }
            result = {
                **data["result"],
                "nodes": nodes,
                "uz": uz,
                "timings": {},
                **({"sensitivity": sens} if sens is not None else {}),
            }
        except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile):
            return None
        self.reused += 1
        return result, run

    def save(self, key, result, run):
        """Best effort: a full disk must not lose the run that has just finished."""
        if key is None:
            return
        fields, stored_run, entry = self._paths(key)
        try:
            self.folder.mkdir(exist_ok=True)
            part = self.folder / f".{uuid.uuid4().hex}"
            part.mkdir()
            try:
                arrays = {"nodes": result["nodes"], "uz": result["uz"]}
                sens = result.get("sensitivity")
                if isinstance(sens, dict) and sens.get("points") is not None and sens.get("energy") is not None:
                    arrays["sens_points"] = sens["points"]
                    arrays["sens_energy"] = sens["energy"]
                np.savez_compressed(part / "fields.npz", **arrays)
                shutil.copyfile(run, part / "run.json")
                write_json(
                    part / "entry.json",
                    {
                        "schema_version": 1,
                        "key": key,
                        "fields_sha256": file_digest(part / "fields.npz"),
                        "run_sha256": file_digest(part / "run.json"),
                        "result": {k: result[k] for k in ("max_displacement_mm", "summary")},
                        **({"sensitivity_source": sens.get("source")} if isinstance(sens, dict) else {}),
                    },
                )
                # The entry comes last: without it, the two other files are ignored.
                for name, target in (("fields.npz", fields), ("run.json", stored_run), ("entry.json", entry)):
                    os.replace(part / name, target)
            finally:
                shutil.rmtree(part, ignore_errors=True)
            entries = sorted(self.folder.glob("*.json"), key=lambda path: path.stat().st_mtime)
            for old in [path for path in entries if not path.name.endswith(".run.json")][:-MAX_RUNS]:
                for path in self._paths(old.stem):
                    path.unlink(missing_ok=True)
        except OSError:
            return

    def clear(self):
        shutil.rmtree(self.folder, ignore_errors=True)
