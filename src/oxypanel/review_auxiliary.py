"""Journalled auxiliary JSON; physical project bindings remain unchanged."""

from copy import deepcopy
from pathlib import Path
from hashlib import sha256
import re
import uuid

from . import review_journal as journal
from .mechanical_case import digest


def _path(name):
    return isinstance(name, str) and bool(
        re.fullmatch(
            r"editing-drafts/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\.json|variant-studies/variant-study-[a-f0-9]{12}/(?:identity|study)\.json",
            name,
        )
    )


def _manifest(root, event):
    data = event["data"]
    identifier = journal._id(data["transaction_id"], "tx")
    folder = journal._safe(root, journal.FOLDER + "/transactions/" + identifier)
    value = journal._read(journal._safe(folder, "manifest.json"))
    journal._schema(value, "AuxiliaryPublication")
    if (
        (set(value) - {"origin"})
        != {
            "schema_version",
            "kind",
            "transaction_id",
            "request_id",
            "request_sha256",
            "expected_context",
            "expected_auxiliary_context",
            "epochs",
            "files",
        }
        or not isinstance(value.get("files"), dict)
        or not 1 <= len(value["files"]) <= 9
        or any(not _path(name) for name in value["files"])
    ):
        journal._error("Publication auxiliaire incompatible")
    journal._request_id(value["request_id"])
    journal._epochs(value["epochs"])
    if "origin" in value:
        from .worker_execution import validate_origin

        validate_origin(value["origin"], value["request_id"])
    for key in ("request_sha256", "expected_context", "expected_auxiliary_context"):
        if not isinstance(value[key], str) or not re.fullmatch("[a-f0-9]{64}", value[key]):
            journal._error("Contexte auxiliaire incompatible")
    for row in value["files"].values():
        if (
            not isinstance(row, dict)
            or set(row) != {"before_sha256", "after_sha256", "before_file", "after_file"}
            or not isinstance(row["after_sha256"], str)
            or not re.fullmatch("[a-f0-9]{64}", row["after_sha256"])
            or not isinstance(row["after_file"], str)
            or not re.fullmatch(r"after-[0-8]\.json", row["after_file"])
            or (row["before_sha256"] is None) != (row["before_file"] is None)
            or row["before_sha256"] is not None
            and (
                not isinstance(row["before_sha256"], str)
                or not re.fullmatch("[a-f0-9]{64}", row["before_sha256"])
                or not isinstance(row["before_file"], str)
                or not re.fullmatch(r"before-[0-8]\.json", row["before_file"])
            )
        ):
            journal._error("Copie auxiliaire incompatible")
    if len({row["after_file"] for row in value["files"].values()}) != len(value["files"]):
        journal._error("Copies auxiliaires dupliquées")
    if (
        digest(value) != data.get("manifest_sha256")
        or identifier != value["transaction_id"]
        or data.get("request_id") != value["request_id"]
        or data.get("request_sha256") != value["request_sha256"]
    ):
        journal._error("Préparation auxiliaire modifiée")
    return value, folder


def history_event(root, event, pending, pending_command, commands, epochs, requests, registry):
    data = event["data"]
    if event["action"] == "aux_intent":
        if (
            set(data) != {"transaction_id", "request_id", "request_sha256", "manifest_sha256"}
            or pending is not None
            or not isinstance(data.get("request_id"), str)
            or data["request_id"] in requests
        ):
            journal._error("Intentions auxiliaires incohérentes")
        manifest, _ = _manifest(root, event)
        if manifest["epochs"] != epochs:
            journal._error("Compteurs de publication auxiliaire incompatibles")
        if pending_command:
            command = commands[pending_command["data"]["request_id"]]["intent"]
            origin = manifest.get("origin", {})
            if (
                origin.get("request_id") != command["request_id"]
                or origin.get("request_sha256") != command["request_sha256"]
            ):
                journal._error("Publication auxiliaire étrangère à la commande")
        requests[data["request_id"]] = {"intent": event, "terminal": None}
        return event
    if (
        pending is None
        or pending["action"] != "aux_intent"
        or set(data) != {"transaction_id", "intent_sha256"}
        or data.get("transaction_id") != pending["data"]["transaction_id"]
        or data.get("intent_sha256") != pending["sha256"]
    ):
        journal._error("Fin auxiliaire sans intention correspondante")
    manifest, _ = _manifest(root, pending)
    if event["action"] == "aux_commit":
        registry.update({name: row["after_sha256"] for name, row in manifest["files"].items()})
    elif event["action"] != "aux_abort":
        journal._error("État auxiliaire inconnu")
    requests[pending["data"]["request_id"]]["terminal"] = event
    return None


def _validate(root, name, value, prepared=None):
    journal._safe(root, name)
    expected = (
        "SettingsDraft"
        if name.startswith("editing-drafts/")
        else "VariantIdentity"
        if name.endswith("/identity.json")
        else "VariantStudy"
    )
    journal._schema(value, expected)
    if expected == "SettingsDraft":
        from . import settings_drafts, projects

        _, project = projects.load(root)
        if value.get("id") != Path(name).stem or type(value.get("sequence")) is not int or value["sequence"] < 1:
            journal._error("Copie de saisie incompatible")
        if value.get("state") not in ("editing", "dismissed") or not isinstance(value.get("saved_utc"), str):
            journal._error("État de saisie incompatible")
        if not isinstance(value.get("base_sha256"), str) or not re.fullmatch("[a-f0-9]{64}", value["base_sha256"]):
            journal._error("Base de saisie incompatible")
        settings_drafts._shape(value.get("values"), settings_drafts.values(project))
    elif expected == "VariantIdentity":
        from . import variant_study, variant_identity

        study = (prepared or {}).get(str(Path(name).parent / "study.json"))
        if study is None:
            study = variant_study._load_stored(journal._safe(root, str(Path(name).parent)))
        variant_identity.validate(value, study)
    else:
        from . import variant_study

        variant_study.validate_stored(value, Path(name).parent.name)
        variant_study.validate_evidence(journal._safe(root,str(Path(name).parent)),value)


def _guard_resume(root, event, manifest):
    history = journal._history(root)
    if history["pending"] != event or history["epochs"] != manifest["epochs"]:
        journal._error("Publication auxiliaire non active", "review_journal_conflict")
    if journal.inspect(root)["state_sha256"] != manifest["expected_context"]:
        journal._error("Le projet a changé : reprise refusée", "review_journal_conflict")
    # The pending intention changes the auxiliary head. Reconstruct the committed
    # context, checking unrelated files and normalizing this publication's copies.
    actual = {name: journal._file_hash(journal._safe(root, name)) for name in history["auxiliary_registry"]}
    for name, row in manifest["files"].items():
        if name in actual:
            actual[name] = row["before_sha256"]
    head = next(
        (
            prior["sha256"]
            for prior in reversed(history["events"][: event["sequence"] - 1])
            if prior["action"].startswith("aux_")
        ),
        journal.ZERO,
    )
    if digest({"head_sha256": head, "files": actual}) != manifest["expected_auxiliary_context"]:
        journal._error("Une autre copie a changé : reprise refusée", "review_journal_conflict")


def _publish(root, event):
    manifest, folder = _manifest(root, event)
    _guard_resume(root, event, manifest)
    prepared = {}
    for name, row in manifest["files"].items():
        target = journal._safe(root, name)
        if journal._file_hash(target) not in (row["before_sha256"], row["after_sha256"]):
            journal._error("Le fichier auxiliaire a changé", "review_journal_conflict")
        staged = journal._safe(folder, row["after_file"])
        if journal._file_hash(staged) != row["after_sha256"]:
            journal._error("Copie auxiliaire préparée modifiée")
        prepared[name] = journal._read(staged)
        if (
            row["before_file"] is not None
            and journal._file_hash(journal._safe(folder, row["before_file"])) != row["before_sha256"]
        ):
            journal._error("Copie auxiliaire précédente modifiée")
    for name, value in prepared.items():
        _validate(root, name, value, prepared)
    for name, row in sorted(manifest["files"].items(), key=lambda item: (item[0].endswith("/identity.json"), item[0])):
        target = journal._safe(root, name)
        if journal._file_hash(target) == row["after_sha256"]:
            continue
        missing = []
        parent = target.parent
        while not parent.exists():
            missing.append(parent)
            parent = parent.parent
        for parent in reversed(missing):
            parent.mkdir()
            journal._sync(parent.parent)
        pending = journal._safe(root, name + ".pending")
        from .mechanical_case import copy_atomic

        copy_atomic(journal._safe(folder, row["after_file"]), pending)
        with pending.open("rb") as stream:
            import os

            os.fsync(stream.fileno())
        pending.replace(target)
        journal._sync(target.parent)
        journal._checkpoint("aux_published:" + name)
    journal._checkpoint("aux_published")
    history = journal._history(root)
    journal._append(
        root, history, "aux_commit", {"transaction_id": manifest["transaction_id"], "intent_sha256": event["sha256"]}
    )
    journal._checkpoint("aux_committed")
    return {name: journal._read(journal._safe(root, name)) for name in manifest["files"]}


def write(root, files, *, request_id=None, expected_context=None):
    from . import projects
    from .journal_recovery import guard as guard_repair
    from .worker_commands import guard
    from .worker_execution import publication

    if not isinstance(files, dict) or not 1 <= len(files) <= 9 or any(not _path(name) for name in files):
        journal._error("Fichiers auxiliaires incompatibles")
    with projects.project_writer(root) as root:
        guard_repair(root)
        guard(root)
        for name, value in files.items():
            _validate(root, name, value, files)
            journal._json(value)  # Reject oversized values before staging anything.
        identifier, origin = publication(root, request_id)
        identifier = journal._request_id(identifier or "aux-" + uuid.uuid4().hex)
        request_sha = digest({"files": files, "expected_context": expected_context, "origin": origin})
        state = journal.inspect(root)
        journal._identity(root, True)
        history = journal._history(root)
        seen = history["requests"].get(identifier)
        if seen is not None:
            if seen["intent"]["action"] != "aux_intent" or seen["intent"]["data"]["request_sha256"] != request_sha:
                journal._error("Identifiant auxiliaire déjà utilisé pour un autre contenu", "review_request_conflict")
            if seen["terminal"] is None or seen["terminal"]["action"] != "aux_commit":
                journal._error("Publication auxiliaire interrompue", "review_journal_pending")
            manifest, _ = _manifest(root, seen["intent"])
            if state["state_sha256"] != manifest["expected_context"] or any(
                journal._file_hash(journal._safe(root, name)) != row["after_sha256"]
                for name, row in manifest["files"].items()
            ):
                journal._error("Le projet ou ses copies ont changé", "review_request_conflict")
            return deepcopy(files)
        if history["pending"]:
            journal._error("Une publication attend une reprise explicite", "review_journal_pending")
        if (
            state["state"] == "inconsistent"
            or expected_context is not None
            and expected_context != state["state_sha256"]
        ):
            journal._error("Le projet ou ses copies ont changé", "review_journal_conflict")
        if len(history["events"]) + 2 > journal.MAX_EVENTS:
            journal._error("Journal trop volumineux pour une publication auxiliaire")
        tx = "tx-" + uuid.uuid4().hex
        base = journal._safe(root, journal.FOLDER + "/transactions")
        if not base.exists():
            base.mkdir()
            journal._sync(base.parent)
        folder = base / tx
        folder.mkdir()
        journal._sync(base)
        rows = {}
        for index, (name, value) in enumerate(sorted(files.items())):
            before = journal._file_hash(journal._safe(root, name))
            if before is not None:
                journal._exclusive(folder / f"before-{index}.json", journal._safe(root, name).read_bytes())
            encoded = journal._json(value)
            journal._exclusive(folder / f"after-{index}.json", encoded)
            rows[name] = {
                "before_sha256": before,
                "after_sha256": sha256(encoded).hexdigest(),
                "before_file": f"before-{index}.json" if before is not None else None,
                "after_file": f"after-{index}.json",
            }
        manifest = {
            "schema_version": 1,
            "kind": "AuxiliaryPublication",
            "transaction_id": tx,
            "request_id": identifier,
            "request_sha256": request_sha,
            "expected_context": state["state_sha256"],
            "expected_auxiliary_context": state["auxiliary_state_sha256"],
            "epochs": history["epochs"],
            "files": rows,
        }
        if origin is not None:
            manifest["origin"] = origin
        journal._exclusive(folder / "manifest.json", journal._json(manifest))
        journal._checkpoint("aux_staged")
        fresh = journal.inspect(root)
        if (
            fresh["state_sha256"] != state["state_sha256"]
            or fresh["auxiliary_state_sha256"] != state["auxiliary_state_sha256"]
        ):
            journal._error("Le projet a changé pendant la préparation auxiliaire", "review_journal_conflict")
        event = journal._append(
            root,
            history,
            "aux_intent",
            {
                "transaction_id": tx,
                "request_id": identifier,
                "request_sha256": request_sha,
                "manifest_sha256": digest(manifest),
            },
        )
        journal._checkpoint("aux_intent")
        return _publish(root, event)


def resume(root, event, abort=False):
    manifest, _ = _manifest(root, event)
    _guard_resume(root, event, manifest)
    if abort:
        if any(
            journal._file_hash(journal._safe(root, name)) != row["before_sha256"]
            for name, row in manifest["files"].items()
        ):
            journal._error("Publication auxiliaire commencée : terminez-la", "review_journal_conflict")
        journal._append(
            root,
            journal._history(root),
            "aux_abort",
            {"transaction_id": manifest["transaction_id"], "intent_sha256": event["sha256"]},
        )
        return None
    return _publish(root, event)
