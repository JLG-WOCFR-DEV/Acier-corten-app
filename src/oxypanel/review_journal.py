"""Durable, append-only project publications and monotonically revoked contexts.

Events are immutable files published exclusively, not a rewritable JSON array.
This is a local consistency protocol, not a trusted signature or approval.
"""

from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import uuid

from .mechanical_case import digest
from .model import FutureSchema, InputError

SCHEMA = 1
ZERO = "0" * 64
MAX_JSON_BYTES = 8 * 1024 * 1024
MAX_EVENT_BYTES = 65536
MAX_EVENTS = 100000
FOLDER = "review-journal"


def _error(message, code="review_journal"):
    raise InputError(message, code=code)


def untrusted_link(path):
    """A link the user or another program could have planted. Root-owned links are system layout,
    such as macOS `/var -> private/var` where temporary folders live, or `/bin -> usr/bin`; only root
    can change them, so they redirect nothing a write here could not already reach."""
    return path.is_symlink() and path.lstat().st_uid != 0


def _json(value):
    try:
        result = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    except (TypeError, ValueError) as exc:
        raise InputError("Données du journal incompatibles", code="review_journal") from exc
    if len(result) > MAX_JSON_BYTES:
        _error("Données du journal trop volumineuses")
    return result


def _read(path, maximum=MAX_JSON_BYTES):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        _error("Fichier du journal absent, lié ou trop volumineux")
    data = path.read_bytes()
    if len(data) > maximum:
        _error("Fichier du journal trop volumineux")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                _error("Clé dupliquée dans le journal")
            result[key] = value
        return result

    try:
        return json.loads(
            data, object_pairs_hook=unique, parse_constant=lambda _value: _error("Nombre non fini dans le journal")
        )
    except (UnicodeError, ValueError) as exc:
        raise InputError("Journal illisible, copie conservée", code="review_journal") from exc


def _safe(root, relative):
    relative = Path(relative)
    if relative.is_absolute() or not relative.parts or any(p in (".", "..") for p in relative.parts):
        _error("Chemin du journal refusé")
    path = Path(root)
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            _error("Lien du journal refusé")
    return path


def _sync(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _exclusive(path, data):
    """Do not expose a partial event, and never overwrite an existing one."""
    temporary = path.parent / (".staging-" + uuid.uuid4().hex)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        _sync(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


def _file_hash(path, maximum=MAX_JSON_BYTES):
    if path.is_symlink():
        _error("Lien de publication refusé")
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > maximum:
        _error("Métadonnées de publication illisibles ou trop volumineuses")
    return sha256(path.read_bytes()).hexdigest()


def _schema(value, kind):
    if isinstance(value, dict) and type(value.get("schema_version")) is int and value["schema_version"] > SCHEMA:
        raise FutureSchema("Version du journal plus récente, copie conservée")
    if (
        not isinstance(value, dict)
        or type(value.get("schema_version")) is not int
        or value["schema_version"] != SCHEMA
        or value.get("kind") != kind
    ):
        _error("Structure du journal incompatible")


def _id(value, prefix):
    if not isinstance(value, str) or not re.fullmatch(prefix + r"-[a-f0-9]{32}", value):
        _error("Identité du journal incompatible")
    return value


def _request_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
        _error("Identifiant de requête invalide", "review_request_conflict")
    return value


def _epochs(value):
    if (
        not isinstance(value, dict)
        or set(value) != {"cutting", "dossier"}
        or any(type(v) is not int or not 0 <= v <= 2**53 - 1 for v in value.values())
    ):
        _error("Compteurs de revue incompatibles")
    return value


def validate_marker(marker):
    _schema(marker, "ReviewJournalBinding")
    if set(marker) != {"schema_version", "kind", "journal_id", "transaction_id", "intent_sequence", "epochs"}:
        _error("Liaison du journal incompatible")
    _id(marker["journal_id"], "journal")
    _id(marker["transaction_id"], "tx")
    if type(marker["intent_sequence"]) is not int or not 1 <= marker["intent_sequence"] <= MAX_EVENTS:
        _error("Séquence du journal incompatible")
    _epochs(marker["epochs"])
    return marker


def _identity(root, create=False):
    folder = _safe(root, FOLDER)
    if not folder.exists():
        if not create:
            return None
        folder.mkdir()
        _sync(Path(root))
    path = _safe(root, FOLDER + "/identity.json")
    if not path.exists() and create:
        _exclusive(
            path,
            _json(
                {
                    "schema_version": SCHEMA,
                    "kind": "ReviewJournalIdentity",
                    "journal_id": "journal-" + uuid.uuid4().hex,
                    "actor_id": "actor-" + uuid.uuid4().hex,
                    "actor_declared": False,
                }
            ),
        )
    if not path.exists():
        _error("Identité du journal absente")
    identity = _read(path)
    _schema(identity, "ReviewJournalIdentity")
    if (set(identity) - {"recovery"}) != {
        "schema_version",
        "kind",
        "journal_id",
        "actor_id",
        "actor_declared",
    } or identity["actor_declared"] is not False:
        _error("Identité du journal incompatible")
    _id(identity["journal_id"], "journal")
    _id(identity["actor_id"], "actor")
    if "recovery" in identity:
        recovery = identity["recovery"]
        _schema(recovery, "JournalRecoverySeed")
        if (
            set(recovery) != {"schema_version", "kind", "repair_id", "previous_journal_sha256", "epochs"}
            or not isinstance(recovery["repair_id"], str)
            or not re.fullmatch("repair-[a-f0-9]{32}", recovery["repair_id"])
            or not isinstance(recovery["previous_journal_sha256"], str)
            or not re.fullmatch("[a-f0-9]{64}", recovery["previous_journal_sha256"])
        ):
            _error("Origine de récupération incompatible")
        _epochs(recovery["epochs"])
    return identity


def _publication_path(name):
    return isinstance(name, str) and (
        name in ("project.json", "workshop-profile.json", "dossier.json", "cutting-brief.json")
        or re.fullmatch(r"recipes/recipe-[A-Za-z0-9]+/recipe(?:\.previous)?\.json", name) is not None
    )


def validate_recovery_targets(root, names):
    """A targeted recovery cannot silently accept unrelated external changes."""
    root = Path(root).resolve()
    history = _history(root)
    if history["pending"]:
        _error("Une publication attend une reprise explicite", "review_journal_pending")
    for name, expected in {**history["registry"], **history["auxiliary_registry"]}.items():
        if name not in names and _file_hash(_safe(root, name)) != expected:
            _error("Un autre fichier du projet a changé : reprise refusée", "review_journal_conflict")


def _manifest(root, event):
    data = event["data"]
    identifier = _id(data["transaction_id"], "tx")
    path = _safe(root, FOLDER + "/transactions/" + identifier + "/manifest.json")
    manifest = _read(path)
    _schema(manifest, "ProjectPublication")
    if (
        (set(manifest) - {"origin"})
        != {
            "schema_version",
            "kind",
            "transaction_id",
            "request_id",
            "request_sha256",
            "before_epochs",
            "after_epochs",
            "expected_context",
            "files",
        }
        or not isinstance(manifest.get("files"), dict)
        or not 1 <= len(manifest["files"]) <= 9
        or "project.json" not in manifest["files"]
        or any(not _publication_path(name) for name in manifest["files"])
    ):
        _error("Plan de publication incompatible")
    _request_id(manifest["request_id"])
    if "origin" in manifest:
        from .worker_execution import validate_origin

        validate_origin(manifest["origin"], manifest["request_id"])
    _epochs(manifest["before_epochs"])
    _epochs(manifest["after_epochs"])
    for key in ("request_sha256", "expected_context"):
        if not isinstance(manifest[key], str) or not re.fullmatch(r"[a-f0-9]{64}", manifest[key]):
            _error("Empreinte de publication incompatible")
    for row in manifest["files"].values():
        if (
            not isinstance(row, dict)
            or set(row) != {"before_sha256", "after_sha256", "before_file", "after_file"}
            or not isinstance(row["after_sha256"], str)
            or not re.fullmatch(r"[a-f0-9]{64}", row["after_sha256"])
            or not isinstance(row["after_file"], str)
            or not re.fullmatch(r"after-[0-8]\.json", row["after_file"])
            or ((row["before_file"] is None) != (row["before_sha256"] is None))
            or (
                row["before_file"] is not None
                and (
                    not isinstance(row["before_file"], str)
                    or not re.fullmatch(r"before-[0-8]\.json", row["before_file"])
                    or not isinstance(row["before_sha256"], str)
                    or not re.fullmatch(r"[a-f0-9]{64}", row["before_sha256"])
                )
            )
        ):
            _error("Copie de publication incompatible")
    if len({row["after_file"] for row in manifest["files"].values()}) != len(manifest["files"]):
        _error("Copies de publication dupliquées")
    if (
        digest(manifest) != data["manifest_sha256"]
        or manifest.get("transaction_id") != identifier
        or manifest.get("request_id") != data["request_id"]
        or manifest.get("request_sha256") != data["request_sha256"]
    ):
        _error("Préparation du journal modifiée")
    return manifest, path.parent


def _events(root, identity):
    folder = _safe(root, FOLDER + "/events")
    if not folder.exists():
        return []
    events, previous = [], ZERO
    names = sorted(p.name for p in folder.iterdir() if not p.name.startswith(".staging-"))
    if len(names) > MAX_EVENTS:
        _error("Journal trop volumineux")
    for sequence, name in enumerate(names, 1):
        match = re.fullmatch(r"(\d{12})-([a-f0-9]{64})\.json", name)
        if not match or int(match[1]) != sequence:
            _error("Séquence du journal interrompue")
        event = _read(_safe(root, FOLDER + "/events/" + name), MAX_EVENT_BYTES)
        _schema(event, "ReviewJournalEvent")
        if (
            set(event)
            != {"schema_version", "kind", "sequence", "previous_sha256", "sha256", "utc", "actor_id", "action", "data"}
            or type(event["sequence"]) is not int
            or event["sequence"] != sequence
            or event["previous_sha256"] != previous
            or event["sha256"] != match[2]
            or digest({k: v for k, v in event.items() if k != "sha256"}) != event["sha256"]
            or event["actor_id"] != identity["actor_id"]
            or not isinstance(event["utc"], str)
            or event["action"]
            not in (
                "intent",
                "commit",
                "abort",
                "command_begin",
                "command_finish",
                "command_failed",
                "command_abandon",
                "aux_intent",
                "aux_commit",
                "aux_abort",
            )
            or not isinstance(event["data"], dict)
        ):
            _error("Chaîne du journal incohérente")
        events.append(event)
        previous = event["sha256"]
    return events


def _history(root, create=False):
    identity = _identity(root, create)
    events = _events(root, identity) if identity else []
    pending, committed, registry, epochs, requests = None, None, {}, {"cutting": 0, "dossier": 0}, {}
    if identity and "recovery" in identity:
        epochs = deepcopy(identity["recovery"]["epochs"])
    pending_command, commands = None, {}
    auxiliary_registry = {}
    for event in events:
        data = event["data"]
        if event["action"].startswith("command_"):
            from .worker_commands import history_event

            pending_command = history_event(root, event, pending_command, commands, pending)
            continue
        if event["action"].startswith("aux_"):
            from .review_auxiliary import history_event

            pending = history_event(
                root, event, pending, pending_command, commands, epochs, requests, auxiliary_registry
            )
            continue
        if event["action"] == "intent":
            if (
                set(data) != {"transaction_id", "request_id", "request_sha256", "manifest_sha256"}
                or not isinstance(data.get("request_id"), str)
                or pending is not None
                or data.get("request_id") in requests
            ):
                _error("Intentions du journal incohérentes")
            manifest, _folder = _manifest(root, event)
            if pending_command:
                command = commands[pending_command["data"]["request_id"]]["intent"]
                origin = manifest.get("origin", {})
                if (
                    origin.get("request_id") != command["request_id"]
                    or origin.get("request_sha256") != command["request_sha256"]
                ):
                    _error("Publication étrangère à la commande en cours")
            if manifest.get("before_epochs") != epochs:
                _error("Compteurs du journal non continus")
            _epochs(manifest.get("after_epochs"))
            if any(manifest["after_epochs"][key] < epochs[key] for key in epochs):
                _error("Compteur de révocation diminué")
            pending = event
            requests[data["request_id"]] = {"intent": event, "terminal": None}
        else:
            if (
                pending is None
                or set(data) != {"transaction_id", "intent_sha256"}
                or data["transaction_id"] != pending["data"]["transaction_id"]
                or data["intent_sha256"] != pending["sha256"]
            ):
                _error("Publication sans intention correspondante")
            manifest, _folder = _manifest(root, pending)
            if event["action"] == "commit":
                registry.update({name: entry["after_sha256"] for name, entry in manifest["files"].items()})
                epochs = manifest["after_epochs"]
                committed = pending
            requests[pending["data"]["request_id"]]["terminal"] = event
            pending = None
    command_folder = _safe(root, FOLDER + "/commands")
    if command_folder.exists():
        expected = {digest(identifier) for identifier in commands}
        actual = {path.name for path in command_folder.iterdir() if not path.name.startswith(".staging-")}
        if actual != expected:
            _error("Préparation de commande non reliée aux événements ; copie conservée")
        for name in actual:
            if not _safe(root, FOLDER + "/commands/" + name).is_dir():
                _error("Dossier de commande incompatible")
    return {
        "identity": identity,
        "events": events,
        "pending": pending,
        "committed": committed,
        "registry": registry,
        "epochs": epochs,
        "requests": requests,
        "commands": commands,
        "pending_command": pending_command,
        "auxiliary_registry": auxiliary_registry,
    }


def inspect(root):
    """Inspection never repairs, trims, appends or grants review authority."""
    root = Path(root).resolve()
    history = _history(root)
    actual = {name: _file_hash(_safe(root, name)) for name in history["registry"]}
    actual.setdefault("project.json", _file_hash(root / "project.json"))
    auxiliary_actual = {name: _file_hash(_safe(root, name)) for name in history["auxiliary_registry"]}
    auxiliary_head = next(
        (event["sha256"] for event in reversed(history["events"]) if event["action"].startswith("aux_")), ZERO
    )
    head = history["events"][-1]["sha256"] if history["events"] else ZERO
    publication = next(
        (event for event in reversed(history["events"]) if event["action"] in ("intent", "commit", "abort")),
        None,
    )
    publication_head = publication["sha256"] if publication else ZERO
    state = "pending" if history["pending"] else "current" if history["committed"] else "legacy"
    if state == "legacy" and (root / "project.json").is_file():
        try:
            project = _read(_safe(root, "project.json"))
        except InputError:
            project = None
        if isinstance(project, dict) and "review_journal" in project:
            _error("Le projet référence un journal absent ou incomplet")
    if state == "current" and actual != history["registry"]:
        state = "inconsistent"
    if state in ("current", "legacy") and auxiliary_actual != history["auxiliary_registry"]:
        state = "inconsistent"
    if history["pending_command"] and state in ("current", "legacy"):
        state = "command_pending"
    from .worker_commands import pending_summary

    return {
        "state": state,
        "journal_id": history["identity"]["journal_id"] if history["identity"] else None,
        "sequence": len(history["events"]),
        "head_sha256": head,
        "publication_sha256": publication_head,
        "publication_sequence": publication["sequence"] if publication else 0,
        "state_sha256": digest({"head_sha256": publication_head, "files": actual}),
        "auxiliary_state_sha256": digest({"head_sha256": auxiliary_head, "files": auxiliary_actual}),
        "pending_command": pending_summary(root, history["pending_command"], history["pending"] is not None),
        "epochs": deepcopy(history["epochs"]),
        "pending_transaction": history["pending"]["data"]["transaction_id"] if history["pending"] else None,
        "authorizes_export": False,
    }


def _append(root, history, action, data):
    folder = _safe(root, FOLDER + "/events")
    if not folder.exists():
        folder.mkdir()
        _sync(folder.parent)
    sequence = len(history["events"]) + 1
    if sequence > MAX_EVENTS:
        _error("Journal trop volumineux")
    event = {
        "schema_version": SCHEMA,
        "kind": "ReviewJournalEvent",
        "sequence": sequence,
        "previous_sha256": history["events"][-1]["sha256"] if history["events"] else ZERO,
        "utc": datetime.now(timezone.utc).isoformat(),
        "actor_id": history["identity"]["actor_id"],
        "action": action,
        "data": data,
    }
    event["sha256"] = digest(event)
    encoded = _json(event)
    if len(encoded) > MAX_EVENT_BYTES:
        _error("Événement du journal trop volumineux")
    _exclusive(folder / f"{sequence:012d}-{event['sha256']}.json", encoded)
    return event


def _checkpoint(_phase):
    """Test fault boundary; production intentionally does nothing."""


def _relevance(project):
    if project is None:
        return {"cutting": None, "dossier": None}
    cutting = {
        key: project.get(key)
        for key in (
            "source",
            "settings",
            "raster",
            "import_origin",
            "import_framing",
            "source_cursor",
            "active_revision",
            "dirty",
        )
    }
    current = next((r for r in project.get("revisions", []) if r.get("id") == project.get("active_revision")), None)
    revocations = [row for row in project.get("review_actions", []) if row["action"] == "revoke"]
    cutting["review_revocations"] = [row for row in revocations if row["scope"] == "cutting"]
    cutting["active_report_sha256"] = current.get("report_sha256") if current else None
    choices = project.get("dossier_review_choices")
    selected = (
        [row["selected_report_id"] for row in choices["pieces"] if row["selected_report_id"] is not None]
        if choices
        else []
    )
    return {
        "cutting": digest(cutting),
        "dossier": digest(
            {
                "cutting": cutting,
                "material": project.get("mechanical", {}).get("material"),
                "dossier": project.get("dossier"),
                "dossier_choices": project.get("dossier_review_choices"),
                "selected_reports": [
                    next((run for run in project.get("history", []) if run["id"] == identifier), None)
                    for identifier in selected
                ],
                "selected_report_configuration": project.get("mechanical") if selected else None,
                "review_revocations": revocations,
                "require_second_reviewer": project.get("review_people", {}).get("require_second_reviewer", False),
            }
        ),
    }


def _validate_project(root, project):
    from . import projects

    projects._validate_project(root, project)
    if project.get("active_revision") and not project["dirty"]:
        _revision, folder, report = projects.active(root, project)
        if "source_import" in report:
            from .source_import import validate_contract

            validate_contract(root, folder, report["source_import"])


def _publish(root, intent):
    manifest, folder = _manifest(root, intent)
    for name in sorted(manifest["files"], key=lambda name: (name == "project.json", name)):
        entry = manifest["files"][name]
        target = _safe(root, name)
        current = _file_hash(target)
        if current not in (entry["before_sha256"], entry["after_sha256"]):
            _error("La préparation ne correspond plus aux fichiers présents", "review_journal_conflict")
        staged = _safe(folder, entry["after_file"])
        if _file_hash(staged) != entry["after_sha256"]:
            _error("Copie préparée modifiée")
    project = _read(_safe(folder, manifest["files"]["project.json"]["after_file"]))
    _validate_project(root, project)
    from .project_artifacts import validate as validate_artifacts

    sidecars = {
        name: _read(_safe(folder, row["after_file"]))
        for name, row in manifest["files"].items()
        if name != "project.json"
    }
    validate_artifacts(root, project, sidecars, sync=True)
    # Keep the valid prior project even if the pointer was already replaced.
    before = manifest["files"]["project.json"]
    if before["before_file"] is not None:
        old = _safe(folder, before["before_file"])
        if _file_hash(old) != before["before_sha256"]:
            _error("Copie précédente du journal modifiée")
        try:
            _validate_project(root, _read(old))
        except (InputError, OSError, ValueError, KeyError, TypeError):
            pass
        else:
            from .mechanical_case import copy_atomic

            copy_atomic(old, _safe(root, "project.previous.json"))
    for name in sorted(manifest["files"], key=lambda name: (name == "project.json", name)):
        entry = manifest["files"][name]
        target = _safe(root, name)
        if _file_hash(target) == entry["after_sha256"]:
            continue
        pending = _safe(root, "project.pending.json" if name == "project.json" else name + ".pending")
        pending.parent.mkdir(parents=True, exist_ok=True)
        from .mechanical_case import copy_atomic

        copy_atomic(_safe(folder, entry["after_file"]), pending)
        with pending.open("rb") as stream:
            os.fsync(stream.fileno())
        pending.replace(target)
        _sync(target.parent)
        _checkpoint("published:" + name)
    _checkpoint("published")
    history = _history(root)
    _append(root, history, "commit", {"transaction_id": manifest["transaction_id"], "intent_sha256": intent["sha256"]})
    _checkpoint("committed")
    return project


def write_project(
    root,
    project,
    *,
    request_id=None,
    expected_context=None,
    force_revoke=False,
    recovery=False,
    sidecars=None,
    origin=None,
):
    """Publish under the project lock; duplicate IDs never repeat publication.

    sidecars are validated domain JSON supplied by a caller, and share the same
    intent. The current caller integration is extended per mutation, explicitly.
    """
    from . import projects

    with projects.project_writer(root) as root:
        from .journal_recovery import guard as guard_repair

        guard_repair(root)
        if type(force_revoke) is not bool or type(recovery) is not bool:
            _error("Choix de reprise incompatibles")
        if expected_context is not None and (
            not isinstance(expected_context, str) or not re.fullmatch(r"[a-f0-9]{64}", expected_context)
        ):
            _error("Contexte attendu incompatible", "review_journal_conflict")
        identifier = _request_id(request_id if request_id is not None else "save-" + uuid.uuid4().hex)
        if origin is not None:
            from .worker_execution import validate_origin

            validate_origin(origin, identifier)
        current = inspect(root)
        from .worker_commands import guard

        guard(root)
        if current["state"] == "pending":
            _error("Une publication attend une reprise explicite", "review_journal_pending")
        if current["state"] == "inconsistent" and not recovery:
            _error("Le projet et son journal diffèrent", "review_journal_conflict")
        identity = _identity(root, True)
        history = _history(root)
        if len(history["events"]) + 2 > MAX_EVENTS:
            _error("Journal trop volumineux pour une nouvelle publication")
        value = deepcopy(project)
        value.pop("review_journal", None)
        value.pop("updated_utc", None)
        sidecars = deepcopy(sidecars or {})
        if (
            not isinstance(sidecars, dict)
            or len(sidecars) > 8
            or any(name == "project.json" or not _publication_path(name) for name in sidecars)
        ):
            _error("Métadonnées de publication non prises en charge")
        request_sha = digest(
            {
                "project": value,
                "sidecars": sidecars,
                "expected_context": expected_context,
                "force_revoke": force_revoke,
                "recovery": recovery,
                **({"origin": origin} if origin is not None else {}),
            }
        )
        seen = history["requests"].get(identifier)
        if seen:
            if seen["intent"]["data"]["request_sha256"] != request_sha:
                _error("Identifiant déjà utilisé pour une autre demande", "review_request_conflict")
            if seen["terminal"]["action"] != "commit":
                _error("Demande précédente interrompue, nouveau choix requis", "review_request_conflict")
            manifest, folder = _manifest(root, seen["intent"])
            if any(_file_hash(_safe(root, name)) != row["after_sha256"] for name, row in manifest["files"].items()):
                _error("Le projet a changé depuis cette demande", "review_request_conflict")
            return _read(_safe(folder, manifest["files"]["project.json"]["after_file"]))
        if expected_context is not None and expected_context != current["state_sha256"]:
            _error("Le contexte attendu a changé", "review_journal_conflict")
        before_project = None
        before_state, before_payload = projects._read_state(root, root / "project.json")
        if before_state == "future":
            raise FutureSchema("Version de projet future conservée")
        if before_state == "ok":
            before_project = before_payload
        elif before_state != "missing" and not recovery:
            _error("État précédent illisible : reprise explicite requise", "review_journal_conflict")
        before, after = _relevance(before_project), _relevance(value)
        epochs = {
            key: history["epochs"][key] + int(force_revoke or recovery or before[key] != after[key]) for key in before
        }
        if sidecars:
            epochs["dossier"] = max(epochs["dossier"], history["epochs"]["dossier"] + 1)
            if "cutting-brief.json" in sidecars:
                epochs["cutting"] = max(epochs["cutting"], history["epochs"]["cutting"] + 1)
        _epochs(epochs)
        tx = "tx-" + uuid.uuid4().hex
        value["updated_utc"] = projects.stamp()
        value["review_journal"] = {
            "schema_version": SCHEMA,
            "kind": "ReviewJournalBinding",
            "journal_id": identity["journal_id"],
            "transaction_id": tx,
            "intent_sequence": len(history["events"]) + 1,
            "epochs": epochs,
        }
        _validate_project(root, value)
        from .project_artifacts import validate as validate_artifacts

        validate_artifacts(root, value, sidecars, sync=True)
        parent = _safe(root, FOLDER + "/transactions")
        if not parent.exists():
            parent.mkdir()
            _sync(parent.parent)
        folder = parent / tx
        folder.mkdir()
        files = {}
        for index, (name, data) in enumerate({**sidecars, "project.json": value}.items()):
            target = _safe(root, name)
            prior = _file_hash(target)
            before_file = f"before-{index}.json" if prior else None
            if before_file:
                _exclusive(folder / before_file, target.read_bytes())
            encoded = _json(data)
            after_file = f"after-{index}.json"
            _exclusive(folder / after_file, encoded)
            files[name] = {
                "before_sha256": prior,
                "after_sha256": sha256(encoded).hexdigest(),
                "before_file": before_file,
                "after_file": after_file,
            }
        manifest = {
            "schema_version": SCHEMA,
            "kind": "ProjectPublication",
            "transaction_id": tx,
            "request_id": identifier,
            "request_sha256": request_sha,
            "before_epochs": history["epochs"],
            "after_epochs": epochs,
            "expected_context": current["state_sha256"],
            "files": files,
        }
        if origin is not None:
            manifest["origin"] = deepcopy(origin)
        _exclusive(folder / "manifest.json", _json(manifest))
        _sync(parent)
        _checkpoint("staged")
        intent = _append(
            root,
            history,
            "intent",
            {
                "transaction_id": tx,
                "request_id": identifier,
                "request_sha256": request_sha,
                "manifest_sha256": digest(manifest),
            },
        )
        _checkpoint("intent")
        return _publish(root, intent)


def resume(root, *, abort=False):
    """Explicitly finish verified staging, or abandon only unchanged pointers."""
    from . import projects

    with projects.project_writer(root) as root:
        history = _history(root)
        intent = history["pending"]
        if intent is None:
            _error("Aucune publication du journal à reprendre", "review_journal_pending")
        if intent["action"] == "aux_intent":
            from .review_auxiliary import resume as resume_auxiliary

            return resume_auxiliary(root, intent, abort)
        manifest, _folder = _manifest(root, intent)
        if abort:
            if any(_file_hash(_safe(root, name)) != row["before_sha256"] for name, row in manifest["files"].items()):
                _error("Une publication commencée doit être terminée, pas abandonnée", "review_journal_conflict")
            _append(
                root,
                history,
                "abort",
                {"transaction_id": manifest["transaction_id"], "intent_sha256": intent["sha256"]},
            )
            return None
        return _publish(root, intent)
