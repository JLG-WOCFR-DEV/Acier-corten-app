"""Preserve a damaged parent receipt; recover an independent, revoked copy."""

from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
from pathlib import Path
import re
import uuid

from . import project_creation as creations, projects, review_journal as journal
from .mechanical_case import digest
from .model import FutureSchema, InputError

FOLDER = ".creation-repairs"
PENDING = "creation-repair.pending.json"
QUARANTINE = "quarantine.json"
_active = ContextVar("active_creation_receipt_recovery", default=None)


def _receipt(value):
    path = Path(value).absolute()
    for part in (path, *path.parents):
        if journal.untrusted_link(part):
            journal._error("Lien de préparation refusé")
    if path.parent.name != creations.FOLDER or not re.fullmatch("[a-f0-9]{64}", path.name):
        journal._error("Emplacement de préparation incompatible")
    return path.resolve()


def _hash(path, maximum=creations.MAX_FILE_BYTES):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        journal._error("Fichier de récupération incompatible")
    result = sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            result.update(block)
    return result.hexdigest()


def _inventory(path, sync=False):
    if path.is_symlink():
        journal._error("Préparation liée conservée")
    result, total = {}, 0
    for item in sorted(path.rglob("*")) if path.exists() else []:
        journal._safe(path, str(item.relative_to(path)))
        if item.is_dir() or item.name in (".writer.lock", ".running.lock"):
            continue
        total += item.stat().st_size
        if len(result) >= creations.MAX_FILES or total > creations.MAX_BYTES:
            journal._error("Préparation trop volumineuse pour cette récupération")
        result[str(item.relative_to(path))] = {"bytes": item.stat().st_size, "sha256": _hash(item)}
        if sync:
            with item.open("rb") as stream:
                import os

                os.fsync(stream.fileno())
    if sync:
        folders = [path] + [item for item in path.rglob("*") if item.is_dir()]
        for folder in sorted(folders, key=lambda folder: len(folder.parts), reverse=True):
            journal._sync(folder)
    return result


def _future(receipt):
    paths = [receipt / name for name in ("intent.json", "prepared.json", "result.json")]
    events = journal._safe(receipt, "events")
    paths += list(events.iterdir()) if events.exists() else []
    for path in paths:
        if not path.exists():
            continue
        try:
            value = journal._read(path)
        except InputError:
            continue
        if isinstance(value, dict) and type(value.get("schema_version")) is int and value["schema_version"] > 1:
            raise FutureSchema("Reçu futur conservé : récupération indisponible")


def _known(receipt):
    try:
        value = journal._read(journal._safe(receipt, "intent.json"))
        identifier = value.get("request_id")
        from .worker_execution import request_id

        request_id(identifier)
        return identifier
    except (InputError, OSError, ValueError, TypeError, AttributeError):
        pass
    for source in _sources(receipt).values():
        history = journal._history(source)
        for record in reversed(list(history["requests"].values())):
            if record["intent"]["action"] == "aux_intent":
                from .review_auxiliary import _manifest
            else:
                _manifest = journal._manifest
            manifest, _ = _manifest(source, record["intent"])
            origin = manifest.get("origin", {})
            if origin.get("operation") in creations.OPERATIONS:
                return origin["request_id"]
    return None


def _sources(receipt):
    choices = {"prepared": journal._safe(receipt, "project")}
    children = list(receipt.parent.parent.iterdir())
    if len(children) > creations.MAX_RECORDS:
        journal._error("Trop de dossiers pour retrouver cette préparation")
    for child in children:
        if child.is_dir() and not child.is_symlink() and digest(str(child.resolve())) == receipt.name:
            choices["published"] = child.resolve()
    try:
        value = journal._read(journal._safe(receipt, "intent.json"))
        destination = creations._destination({"operation": "new_project", "path": value.get("destination")})
        if destination.parent == receipt.parent.parent and digest(str(destination)) == receipt.name:
            choices["published"] = destination
    except (InputError, OSError, ValueError, TypeError, AttributeError):
        pass
    valid = {}
    for key, path in choices.items():
        try:
            _, project = projects.load(path)
            journal._validate_project(path, project)
            if journal.inspect(path)["state"] != "current":
                continue
            _inventory(path)
            valid[key] = path
        except (InputError, OSError, ValueError, KeyError, TypeError):
            pass
    return valid


def _pointer(parent, pointer=None):
    if pointer is None:
        pointer = journal._read(journal._safe(parent, PENDING))
    journal._schema(pointer, "CreationReceiptRepairPointer")
    if (
        set(pointer) != {"schema_version", "kind", "directory", "intent_sha256"}
        or not isinstance(pointer["directory"], str)
        or not re.fullmatch(r"\.creation-repairs/repair-[a-f0-9]{32}", pointer["directory"])
    ):
        journal._error("Reprise de préparation incompatible")
    folder = journal._safe(parent, pointer["directory"])
    if _hash(journal._safe(folder, "intent.json")) != pointer["intent_sha256"]:
        journal._error("Intention de récupération modifiée")
    value = journal._read(folder / "intent.json")
    journal._schema(value, "CreationReceiptRepairIntent")
    expected = {
        "schema_version",
        "kind",
        "repair_id",
        "receipt_name",
        "request_id",
        "request_sha256",
        "mode",
        "project_copy",
        "original_files",
        "original_context",
        "known_request_id",
        "archive_sha256",
        "destination",
    }
    if (
        set(value) != expected
        or value["repair_id"] != folder.name
        or not isinstance(value["receipt_name"], str)
        or not re.fullmatch("[a-f0-9]{64}", value["receipt_name"])
        or value["mode"] not in ("recover", "quarantine")
    ):
        journal._error("Plan de récupération incompatible")
    from .worker_execution import request_id

    request_id(value["request_id"])
    for name in ("request_sha256", "original_context"):
        if not isinstance(value[name], str) or not re.fullmatch("[a-f0-9]{64}", value[name]):
            journal._error("Empreinte de récupération incompatible")
    if value["known_request_id"] is not None:
        request_id(value["known_request_id"])
    if not isinstance(value["original_files"], dict):
        journal._error("Inventaire original incompatible")
    for name, row in value["original_files"].items():
        journal._safe(folder, "original/" + name)
        if (
            not isinstance(row, dict)
            or set(row) != {"bytes", "sha256"}
            or type(row["bytes"]) is not int
            or not 0 <= row["bytes"] <= creations.MAX_FILE_BYTES
            or not isinstance(row["sha256"], str)
            or not re.fullmatch("[a-f0-9]{64}", row["sha256"])
        ):
            journal._error("Inventaire original incompatible")
    if (
        len(value["original_files"]) > creations.MAX_FILES
        or sum(row["bytes"] for row in value["original_files"].values()) > creations.MAX_BYTES
    ):
        journal._error("Inventaire original trop volumineux")
    if value["mode"] == "recover":
        destination = creations._destination({"operation": "new_project", "path": value["destination"]})
        if (
            destination != parent / ("recupere-" + digest(value["request_id"])[:32])
            or value["project_copy"] not in ("prepared", "published")
            or not isinstance(value["archive_sha256"], str)
            or not re.fullmatch("[a-f0-9]{64}", value["archive_sha256"])
        ):
            journal._error("Copie de récupération incompatible")
    elif any(value[key] is not None for key in ("project_copy", "archive_sha256", "destination")):
        journal._error("Arrêt de récupération incompatible")
    return value, folder


def quarantine_record(receipt):
    path = journal._safe(receipt, QUARANTINE)
    if not path.exists():
        return None
    for item in receipt.iterdir():
        journal._safe(receipt, item.name)
        if item.name != QUARANTINE and not item.name.startswith(".staging-"):
            journal._error("Fichier inattendu dans le reçu écarté")
    value = journal._read(path)
    journal._schema(value, "CreationReceiptQuarantine")
    if (
        set(value) != {"schema_version", "kind", "directory", "original_sha256", "known_request_id"}
        or not isinstance(value["directory"], str)
        or not re.fullmatch(r"\.creation-repairs/repair-[a-f0-9]{32}/(?:original|incomplete)", value["directory"])
    ):
        journal._error("Reçu écarté incompatible")
    if not isinstance(value["original_sha256"], str) or not re.fullmatch("[a-f0-9]{64}", value["original_sha256"]):
        journal._error("Empreinte du reçu écarté incompatible")
    if value["known_request_id"] is not None:
        from .worker_execution import request_id

        request_id(value["known_request_id"])
    preserved = journal._safe(receipt.parent.parent, value["directory"])
    if digest(_inventory(preserved)) != value["original_sha256"]:
        journal._error("Préparation conservée modifiée")
    return value


def guard(parent, destination):
    if not journal._safe(parent, PENDING).exists():
        return
    plan, _ = _pointer(parent)
    if _active.get() != plan["repair_id"] or str(destination) != plan["destination"]:
        journal._error(
            "Terminez la récupération de la préparation avant une nouvelle création", "project_creation_pending"
        )


def active_receipt(parent):
    if not journal._safe(parent, PENDING).exists():
        return None
    plan, _ = _pointer(parent)
    return journal._safe(parent, creations.FOLDER + "/" + plan["receipt_name"])


def _context(receipt):
    parent = receipt.parent.parent
    sources = _sources(receipt)
    pending = journal._safe(parent, PENDING)
    recovery = None
    if pending.exists():
        plan, folder = _pointer(parent)
        original = journal._safe(folder, "original")
        destination = Path(plan["destination"]) if plan["destination"] else None
        recovery = {
            "original": _inventory(original),
            "archive": _hash(folder / "source.zip", creations.MAX_BYTES) if (folder / "source.zip").exists() else None,
            "created_receipt": _inventory(creations._folder(destination)) if destination else None,
            "destination": _inventory(destination) if destination else None,
            "completed": _hash(folder / "completed.json") if (folder / "completed.json").exists() else None,
        }
    return digest(
        {
            "receipt": _inventory(receipt),
            "sources": {key: _inventory(path) for key, path in sources.items()},
            "pending": _hash(pending) if pending.exists() else None,
            "recovery": recovery,
        }
    )


def describe(path):
    receipt = _receipt(path)
    parent = receipt.parent.parent
    if journal._safe(parent, PENDING).exists():
        plan, folder = _pointer(parent)
        if plan["receipt_name"] != receipt.name:
            return None
        can_resume = True
        if plan["destination"] and not (folder / "completed.json").exists():
            destination = Path(plan["destination"])
            if creations._folder(destination).exists():
                try:
                    offer = creations.inspect(destination)["creation"]
                    can_resume = offer["state"] == "published" or offer["can_finish"]
                except (InputError, OSError, ValueError, KeyError, TypeError):
                    can_resume = False
        return {
            "name": "Récupération interrompue",
            "state": "interrupted",
            "context_sha256": _context(receipt),
            "choices": [],
            "can_recover": False,
            "can_quarantine": False,
            "can_resume": can_resume,
            "can_stop": True,
        }
    if quarantine_record(receipt) is not None:
        return None
    _inventory(receipt)
    _future(receipt)
    sources = _sources(receipt)
    name = projects.load(next(iter(sources.values())))[1]["name"] if sources else "Préparation conservée"
    return {
        "name": str(name)[:120],
        "state": "needed",
        "context_sha256": _context(receipt),
        "choices": list(sources),
        "can_recover": bool(sources),
        "can_quarantine": True,
        "can_resume": False,
        "can_stop": False,
    }


def _quarantine(parent, receipt, folder, name, files, known):
    preserved = journal._safe(folder, name)
    if not preserved.exists():
        if _inventory(receipt) != files:
            journal._error("La préparation a changé", "review_request_conflict")
        receipt.rename(preserved)
        journal._sync(receipt.parent)
        journal._sync(folder)
        journal._checkpoint("receipt_repair_preserved")
    elif _inventory(preserved) != files:
        journal._error("La préparation conservée a changé")
    value = {
        "schema_version": 1,
        "kind": "CreationReceiptQuarantine",
        "directory": str(preserved.relative_to(parent)),
        "original_sha256": digest(files),
        "known_request_id": known,
    }
    if not receipt.exists():
        receipt.mkdir()
        journal._sync(receipt.parent)
    target = journal._safe(receipt, QUARANTINE)
    if target.exists():
        if journal._read(target) != value:
            journal._error("Le reçu écarté a changé")
    else:
        if any(not item.name.startswith(".staging-") for item in receipt.iterdir()):
            journal._error("Le dossier du reçu a changé")
        journal._exclusive(target, journal._json(value))
    journal._checkpoint("receipt_repair_quarantined")


@contextmanager
def _owned(identifier):
    token = _active.set(identifier)
    try:
        yield
    finally:
        _active.reset(token)


def _finish(receipt, stop=False):
    parent = receipt.parent.parent
    plan, folder = _pointer(parent)
    if plan["receipt_name"] != receipt.name:
        journal._error("Une autre préparation est en cours de récupération")
    if (
        not stop
        and plan["mode"] == "recover"
        and _hash(folder / "source.zip", creations.MAX_BYTES) != plan["archive_sha256"]
    ):
        journal._error("Archive de récupération modifiée")
    _quarantine(parent, receipt, folder, "original", plan["original_files"], plan["known_request_id"])
    destination = Path(plan["destination"]) if plan["destination"] else None
    completed = journal._safe(folder, "completed.json")
    if completed.exists():
        terminal = journal._read(completed)
    else:
        state = "quarantined"
        with _owned(plan["repair_id"]):
            if destination is not None:
                if not stop and _hash(folder / "source.zip", creations.MAX_BYTES) != plan["archive_sha256"]:
                    journal._error("Archive de récupération modifiée")
                ledger = creations._folder(destination)
                if stop:
                    if ledger.exists():
                        _future(ledger)
                        _quarantine(parent, ledger, folder, "incomplete", _inventory(ledger), plan["request_id"])
                elif ledger.exists():
                    history = creations._read(destination)
                    offer = creations.inspect(destination)["creation"]
                    if offer["state"] == "published":
                        manifest, _ = creations._prepared(history)
                        creations._validate_project(destination, manifest)
                    elif offer["can_finish"]:
                        creations.resolve(str(destination), offer["context_sha256"], "finish")
                    else:
                        journal._error(
                            "Copie incomplète conservée : arrêtez la récupération sans relancer",
                            "project_creation_pending",
                        )
                    state = "recovered"
                else:
                    from .desktop_worker import dispatch

                    creations.run(
                        {
                            "operation": "restore_project",
                            "archive": str(folder / "source.zip"),
                            "destination": str(destination),
                        },
                        plan["request_id"],
                        None,
                        dispatch,
                    )
                    state = "recovered"
        journal._checkpoint("receipt_repair_copy_published")
        terminal = {
            "schema_version": 1,
            "kind": "CreationReceiptRepairCompleted",
            "state": state,
            "destination": str(destination) if state == "recovered" else None,
        }
        journal._exclusive(completed, journal._json(terminal))
        journal._checkpoint("receipt_repair_completed")
    result = _reply(parent, folder, terminal, receipt)
    journal._safe(parent, PENDING).unlink()
    journal._sync(parent)
    journal._checkpoint("receipt_repair_closed")
    return {"path": str(receipt), "state": "quarantined"} if stop else result


def _reply(parent, folder, terminal, receipt):
    journal._schema(terminal, "CreationReceiptRepairCompleted")
    if set(terminal) != {"schema_version", "kind", "state", "destination"} or terminal["state"] not in (
        "recovered",
        "quarantined",
    ):
        journal._error("Fin de récupération incompatible")
    if terminal["state"] == "recovered":
        destination = creations._destination({"operation": "new_project", "path": terminal["destination"]})
        if destination.parent != parent:
            journal._error("Copie récupérée hors du dossier")
        history = creations._read(destination)
        manifest, _ = creations._prepared(history)
        if not history["events"] or history["events"][-1]["action"] != "published":
            journal._error("Copie récupérée non publiée")
        creations._validate_project(destination, manifest)
        return projects.snapshot(destination)
    if terminal["destination"] is not None:
        journal._error("Arrêt de récupération incompatible")
    return {"path": str(receipt), "state": "quarantined"}


def resolve(path, expected_context, mode, project_copy=None):
    from .worker_execution import owned_request_id

    receipt = _receipt(path)
    parent = receipt.parent.parent
    if mode not in ("recover", "quarantine", "resume", "stop"):
        raise InputError("Choix de récupération incompatible", code="schema")
    payload = {
        "path": str(receipt),
        "expected_repair_context": expected_context,
        "mode": mode,
        "project_copy": project_copy,
    }
    identifier = owned_request_id() or "repair-" + uuid.uuid4().hex
    with projects.project_writer(parent):
        old = quarantine_record(receipt)
        if old is not None and not journal._safe(parent, PENDING).exists():
            folder = journal._safe(parent, str(Path(old["directory"]).parent))
            intent = journal._read(folder / "intent.json")
            if intent["request_id"] != identifier or intent["request_sha256"] != digest(payload):
                journal._error("Préparation déjà écartée ; fichiers conservés", "review_request_conflict")
            return _reply(parent, folder, journal._read(folder / "completed.json"), receipt)
        offer = describe(receipt)
        if offer is None or offer["context_sha256"] != expected_context:
            journal._error("La préparation affichée a changé", "review_request_conflict")
        if offer["state"] == "interrupted":
            if mode not in ("resume", "stop") or project_copy is not None:
                journal._error("Reprise explicite nécessaire", "project_creation_pending")
            return _finish(receipt, mode == "stop")
        if (
            mode not in ("recover", "quarantine")
            or (mode == "recover" and project_copy not in offer["choices"])
            or (mode == "quarantine" and project_copy is not None)
        ):
            journal._error("La copie choisie n’est pas récupérable")
        base = journal._safe(parent, FOLDER)
        if not base.exists():
            base.mkdir()
            journal._sync(parent)
        candidates = list(base.iterdir())
        if len(candidates) >= creations.MAX_RECORDS:
            journal._error("Trop de récupérations conservées dans ce dossier")
        for candidate in candidates:
            intent_path = journal._safe(base, candidate.name + "/intent.json")
            if not intent_path.exists():
                continue
            previous = journal._read(intent_path)
            if not isinstance(previous, dict):
                journal._error("Récupération conservée incompatible")
            if previous.get("request_id") != identifier:
                continue
            if previous.get("request_sha256") != digest(payload) or previous.get("receipt_name") != receipt.name:
                journal._error("Identifiant de récupération déjà utilisé", "review_request_conflict")
            pointer = {
                "schema_version": 1,
                "kind": "CreationReceiptRepairPointer",
                "directory": str(candidate.relative_to(parent)),
                "intent_sha256": _hash(intent_path),
            }
            staged, _ = _pointer(parent, pointer)
            if staged["original_context"] != expected_context:
                journal._error("La préparation conservée a changé", "review_request_conflict")
            if (
                staged["mode"] == "recover"
                and _hash(candidate / "source.zip", creations.MAX_BYTES) != staged["archive_sha256"]
            ):
                journal._error("Archive conservée modifiée")
            journal._exclusive(journal._safe(parent, PENDING), journal._json(pointer))
            journal._checkpoint("receipt_repair_intent")
            return _finish(receipt)
        folder = base / ("repair-" + uuid.uuid4().hex)
        folder.mkdir()
        journal._sync(base)
        source = _sources(receipt).get(project_copy)
        archive_sha, destination = None, None
        if source is not None:
            from .project_backup import backup_project

            with projects.project_writer(source):
                if _context(receipt) != expected_context:
                    journal._error("La copie a changé", "review_request_conflict")
                backup_project(source, folder / "source.zip")
                with (folder / "source.zip").open("rb") as stream:
                    import os

                    os.fsync(stream.fileno())
                journal._sync(folder)
                archive_sha = _hash(folder / "source.zip", creations.MAX_BYTES)
            destination = parent / ("recupere-" + digest(identifier)[:32])
            if destination.exists() or creations._folder(destination).exists():
                journal._error("La destination récupérée existe déjà", "review_request_conflict")
        if _context(receipt) != expected_context:
            journal._error("La préparation a changé pendant sa conservation", "review_request_conflict")
        plan = {
            "schema_version": 1,
            "kind": "CreationReceiptRepairIntent",
            "repair_id": folder.name,
            "receipt_name": receipt.name,
            "request_id": identifier,
            "request_sha256": digest(payload),
            "mode": mode,
            "project_copy": project_copy,
            "original_files": _inventory(receipt, sync=True),
            "original_context": expected_context,
            "known_request_id": _known(receipt),
            "archive_sha256": archive_sha,
            "destination": str(destination) if destination else None,
        }
        journal._exclusive(folder / "intent.json", journal._json(plan))
        journal._checkpoint("receipt_repair_staged")
        pointer = {
            "schema_version": 1,
            "kind": "CreationReceiptRepairPointer",
            "directory": str(folder.relative_to(parent)),
            "intent_sha256": _hash(folder / "intent.json"),
        }
        journal._exclusive(journal._safe(parent, PENDING), journal._json(pointer))
        journal._checkpoint("receipt_repair_intent")
        return _finish(receipt)
