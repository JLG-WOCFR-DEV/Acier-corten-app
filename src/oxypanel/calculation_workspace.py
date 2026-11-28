"""Private, leased workspaces for interrupted native calculations, outside the project journal."""

from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import shutil
from tempfile import mkdtemp

from .mechanical_case import digest, file_digest, read_json, write_json
from .model import InputError


def _prefix(root):
    return ".calcul-" + digest(str(root))[:24] + "-"


@contextmanager
def workspace(root):
    path = Path(mkdtemp(dir=root.parent, prefix=_prefix(root)))
    with (path / ".lease").open("xb") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX)
        try:
            yield path
        except InputError as exc:
            if exc.code == "project_busy" and (path / ".ready.json").is_file():
                raise InputError(
                    "Calcul terminé. Le projet est occupé. Relancez Calculer pour reprendre la publication.",
                    code="project_busy",
                ) from exc
            shutil.rmtree(path, ignore_errors=True)
            raise
        except BaseException:
            shutil.rmtree(path, ignore_errors=True)
            raise
        else:
            shutil.rmtree(path, ignore_errors=True)


def mark_ready(job, binding, status):
    manifest = job / "result/manifest.json"
    if status["execution_status"] == "completed" and manifest.is_file():
        write_json(job / ".ready.json", {"binding": binding, "status": status, "manifest": file_digest(manifest)})


def resume(root, job, binding, allow=True, accept_result=None):
    """Called under the project writer. The lease distinguishes dead workers from live jobs."""
    for other in root.parent.glob(_prefix(root) + "*"):
        if other == job or other.is_symlink() or not other.is_dir():
            continue
        try:
            fd = os.open(other / ".lease", os.O_RDONLY | os.O_NOFOLLOW)
        except OSError:
            continue
        with os.fdopen(fd, "rb") as lease:
            try:
                fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            try:
                ready = read_json(other / ".ready.json")
                if (
                    allow
                    and ready["binding"] == binding
                    and ready["status"]["execution_status"] == "completed"
                    and ready["manifest"] == file_digest(other / "result/manifest.json")
                ):
                    # The normal publication path verifies every inventoried artifact and its case.
                    if accept_result and not accept_result(other / "result"):
                        continue
                    (other / "result").rename(job / "result")
                    return ready["status"]
            except (OSError, ValueError, TypeError, KeyError):
                pass
            finally:
                shutil.rmtree(other, ignore_errors=True)
    return None
