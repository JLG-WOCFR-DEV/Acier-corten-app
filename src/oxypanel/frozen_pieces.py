"""Exact, re-read workshop pieces bound to two current local review decisions."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tempfile
from uuid import uuid4

from shapely import wkt
from . import projects, cutting_review, dossier_review, review_journal as journal
from . import dossier_inputs, dossier_choices, workshop_profile
from .cutting_package import encoded
from .mechanical_case import digest, strict, Material
from .model import InputError, FutureSchema, Settings
from .dxf import compare
from .dxf_check import proof
from .svg import read_svg

PURPOSE = "preindustrial_validated_by_user"
KIND = "FrozenWorkshopPieces"
MAX_BYTES = 100_000_000
MAX_FILE_BYTES = 20_000_000
MAX_PACKAGES = 16


def validate_refs(project):
    refs = project.get("frozen_pieces", [])
    if not isinstance(refs, list) or len(refs) > MAX_PACKAGES:
        raise InputError("Historique de pièces approuvées incompatible", code="review_context")
    ids = set()
    for ref in refs:
        if isinstance(ref, dict) and type(ref.get("schema_version")) is int and ref["schema_version"] > 1:
            raise FutureSchema("Pièces approuvées futures conservées")
        if (
            not isinstance(ref, dict)
            or set(ref)
            != {
                "schema_version",
                "kind",
                "purpose",
                "id",
                "directory",
                "manifest_sha256",
                "approval_sha256",
                "revision",
                "created_utc",
                "authorizes_export",
            }
            or type(ref["schema_version"]) is not int
            or ref["schema_version"] != 1
            or ref["kind"] != "FrozenWorkshopPiecesReference"
            or ref["purpose"] != PURPOSE
            or not isinstance(ref["id"], str)
            or not re.fullmatch("frozen-[a-f0-9]{32}", ref["id"])
            or ref["id"] in ids
            or ref["directory"] != "frozen-pieces/" + ref["id"]
            or any(
                not isinstance(ref[k], str) or not re.fullmatch("[a-f0-9]{64}", ref[k])
                for k in ["manifest_sha256", "approval_sha256"]
            )
            or not isinstance(ref["revision"], str)
            or not ref["revision"]
            or not isinstance(ref["created_utc"], str)
            or not ref["created_utc"]
            or ref["authorizes_export"] is not False
        ):
            raise InputError("Référence de pièces approuvées incompatible", code="review_context")
        ids.add(ref["id"])
    return refs


def approvals(cutting, dossier):
    if cutting["status"] != "accepted" or dossier["status"] != "accepted":
        raise InputError("Revoir la découpe et le dossier avant d’enregistrer cette version.", code="review_incomplete")
    return {
        scope: deepcopy(
            {
                key: review[key]
                for key in ["context", "epoch", "journal_id", "decision", "author", "second_review", "record_sha256"]
            }
        )
        for scope, review in [("cutting", cutting), ("dossier", dossier)]
    }


def preparation(root):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        result = {
            "schema_version": 1,
            "kind": "WorkshopPreparation",
            "purpose": PURPOSE,
            "state": "blocked",
            "revision": project["active_revision"],
            "approval_sha256": None,
            "reason": "Revoir la découpe et le dossier avant d’enregistrer cette version.",
            "authorizes_export": False,
        }
        try:
            binding = approvals(cutting_review.describe(root, project), dossier_review.describe(root, project))
            result.update(state="ready", approval_sha256=digest(binding), reason=None)
        except InputError:
            pass
        return result


def _path(root, name):
    if (
        not isinstance(name, str)
        or not name
        or name != str(PurePosixPath(name))
        or PurePosixPath(name).is_absolute()
        or ".." in PurePosixPath(name).parts
        or "\\" in name
    ):
        raise InputError("Chemin de pièces approuvées refusé", code="review_context")
    path = Path(root) / name
    current = Path(root)
    if current.is_symlink():
        raise InputError("Lien de pièces approuvées refusé", code="review_context")
    for part in PurePosixPath(name).parts:
        current = current / part
        if current.is_symlink():
            raise InputError("Lien de pièces approuvées refusé", code="review_context")
    if not path.is_file():
        raise InputError("Pièce approuvée absente", code="review_context")
    return path


def _read(path):
    if path.stat().st_size > MAX_FILE_BYTES:
        raise InputError("Pièce approuvée trop volumineuse", code="review_context")
    with path.open("rb") as stream:
        value = stream.read(MAX_FILE_BYTES + 1)
    if len(value) > MAX_FILE_BYTES:
        raise InputError("Pièce approuvée trop volumineuse", code="review_context")
    return value


def bending_bindings(inputs, pieces, revision):
    """Select only the bending declarations bound to these approved flat pieces."""
    dossier_inputs.validate(inputs["dossier"]["inputs"])
    from .dossier_choices import validate

    choices = validate(inputs["choices"]["choices"])
    if choices["panel_count"] != len(pieces):
        raise InputError("Choix de pliage différents des pièces.", code="review_context")
    result = []
    for piece, choice in zip(pieces, choices["pieces"], strict=True):
        if not choice["bending_required"]:
            continue
        dimensions = {k: piece[k] for k in ("width_mm", "height_mm", "thickness_mm")}
        dimensions["unit"] = "mm"
        bend = next(
            (
                b
                for b in inputs["dossier"]["inputs"]["bending"]
                if b["panel"] == piece["panel"]
                and b["revision_id"] == revision
                and b["geometry_sha256"] == piece["wkt_sha256"]
                and b["dimensions"] == dimensions
            ),
            None,
        )
        if bend is None:
            raise InputError("Fiche de pliage absente ou différente des pièces.", code="review_context")
        result.append({"panel": piece["panel"], "input": bend})
    return result


def report_files(root, project, bindings):
    result = {}
    for binding in bindings:
        identifier = binding["run_id"]
        if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,159}", identifier):
            raise InputError("Identité de rapport incompatible.", code="review_context")
        record = next(r for r in project["history"] if r["id"] == identifier)
        directory = journal._safe(root, record["directory"])
        prefix = "reports/" + identifier + "/"
        result[prefix + "record.json"] = encoded(record)
        result[prefix + "input-case.json"] = _read(journal._safe(directory, "input-case.json"))
        result[prefix + "result/manifest.json"] = _read(journal._safe(directory, "result/manifest.json"))
        inventory = json.loads(result[prefix + "result/manifest.json"])
        if not isinstance(inventory.get("files"), dict) or len(inventory["files"]) > 100:
            raise InputError("Inventaire de rapport trop volumineux.", code="review_context")
        for name, expected in inventory["files"].items():
            value = _read(journal._safe(directory / "result", name))
            if hashlib.sha256(value).hexdigest() != expected:
                raise InputError("Rapport remplacé pendant l’enregistrement de la version.", code="review_context_conflict")
            result[prefix + "result/" + name] = value
    return result


def reread(files, settings, panels):
    """Read precisely the frozen bytes, not regenerated output or the live files."""
    result = []
    with tempfile.TemporaryDirectory(prefix="acier-frozen-reread-") as directory:
        for panel in panels:
            index = panel["index"]
            prefix = f"geometry/panel-{index:02d}"
            geometry = wkt.loads(files[prefix + ".wkt"].decode())
            proofs = {}
            for suffix in ["svg", "dxf"]:
                path = Path(directory) / f"panel-{index:02d}.{suffix}"
                path.write_bytes(files[prefix + "." + suffix])
                if suffix == "svg":
                    region = read_svg(path, settings.panel_width_mm, settings.panel_height_mm, settings.tolerance_mm)
                    value = compare(geometry, region, settings.tolerance_mm)
                else:
                    value = proof(path, geometry, settings, f"Panneau {index}", panel.get("dxf_roundtrip"))
                if not value["passed"]:
                    raise InputError("Les pièces approuvées relues ne correspondent pas au dessin.", code="review_context")
                proofs[suffix] = {**value, "sha256": hashlib.sha256(files[prefix + "." + suffix]).hexdigest()}
            result.append({"panel": index, "wkt_sha256": hashlib.sha256(files[prefix + ".wkt"]).hexdigest(), **proofs})
    return result


def freeze(root, expected_revision, expected_approval):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        refs = validate_refs(project)
        if len(refs) >= MAX_PACKAGES:
            raise InputError("Historique de pièces approuvées plein ; copies conservées.", code="review_context")
        cutting = cutting_review.describe(root, project)
        dossier = dossier_review.describe(root, project)
        binding = approvals(cutting, dossier)
        if project["active_revision"] != expected_revision or digest(binding) != expected_approval:
            raise InputError(
                "Les revues ont changé. Actualisez avant d’enregistrer cette version.", code="review_context_conflict"
            )
        revision, folder, report = projects.active(root, project)
        files = {}
        for name, expected in report["artifacts"].items():
            value = _read(journal._safe(folder, name))
            if hashlib.sha256(value).hexdigest() != expected:
                raise InputError("Fichier remplacé pendant l’enregistrement de la version.", code="review_context_conflict")
            files["geometry/" + name] = value
        value = _read(folder / "report.json")
        if hashlib.sha256(value).hexdigest() != revision["report_sha256"]:
            raise InputError("Rapport remplacé pendant l’enregistrement de la version.", code="review_context_conflict")
        files["geometry/report.json"] = value
        payload = {
            "settings": project["settings"],
            "raster": project["raster"],
            "mechanical": project["mechanical"],
            "dossier": dossier_inputs.describe(root, project),
            "choices": dossier_choices.describe(project),
            "workshop": workshop_profile.load(root),
        }
        from .import_framing import active as framing

        payload.update(
            framing=framing(project),
            source_sha256=project["source"]["sha256"],
            brief_sha256=report.get("cutting_brief", {}).get("sha256"),
        )
        from .dossier_checklist import build as checklist

        payload["reports"] = checklist(root, project)[0]["reports"]
        files.update(report_files(root, project, payload["reports"]))
        if payload["brief_sha256"]:
            files["cutting-brief.json"] = _read(journal._safe(root, "cutting-brief.json"))
            if hashlib.sha256(files["cutting-brief.json"]).hexdigest() != payload["brief_sha256"]:
                raise InputError("Brief remplacé pendant l’enregistrement de la version.", code="review_context_conflict")
        files["inputs.json"] = encoded(payload)
        files["reviews.json"] = encoded(
            {
                "approval": binding,
                "records": {"cutting": project[cutting_review.FIELD][-1], "dossier": project[dossier_review.FIELD][-1]},
                "publication_verified_at_freeze": True,
                "authorizes_export": False,
            }
        )
        proofs = reread(files, strict(Settings, project["settings"]), report["panels"])
        if (
            len(files) > 100
            or sum(len(v) for v in files.values()) > MAX_BYTES
            or any(len(v) > MAX_FILE_BYTES for v in files.values())
        ):
            raise InputError("Pièces approuvées trop volumineuses", code="review_context")
        manifest = {
            "schema_version": 1,
            "kind": KIND,
            "purpose": PURPOSE,
            "revision": expected_revision,
            "created_utc": projects.stamp(),
            "approval_sha256": expected_approval,
            "rereads": proofs,
            "files": {
                name: {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}
                for name, value in sorted(files.items())
            },
            "authorizes_export": False,
        }
        # Verify the live approvals again after reading all bytes, before staging.
        if preparation(root)["approval_sha256"] != expected_approval:
            raise InputError("Le projet a changé pendant l’enregistrement de la version.", code="review_context_conflict")
        identifier = "frozen-" + uuid4().hex
        directory = "frozen-pieces/" + identifier
        destination = journal._safe(root, directory)
        destination.mkdir(parents=True, exist_ok=False)
        for name, value in {**files, "manifest.json": encoded(manifest)}.items():
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            journal._exclusive(target, value)
        journal._checkpoint("frozen_pieces_staged")
        verified = inspect(destination)
        ref = {
            "schema_version": 1,
            "kind": "FrozenWorkshopPiecesReference",
            "purpose": PURPOSE,
            "id": identifier,
            "directory": directory,
            "manifest_sha256": verified["manifest_sha256"],
            "approval_sha256": expected_approval,
            "revision": expected_revision,
            "created_utc": manifest["created_utc"],
            "authorizes_export": False,
        }
        project.setdefault("frozen_pieces", []).append(ref)
        projects.save(root, project)
        return projects.snapshot(root)


def inspect(directory, expected_manifest=None):
    try:
        result = _inspect(Path(directory))
        if expected_manifest is not None and result["manifest_sha256"] != expected_manifest:
            raise InputError("La version enregistrée ne correspond plus à son empreinte.", code="review_context_conflict")
        return result
    except InputError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise InputError("Pièces approuvées absentes, modifiées ou incompatibles.", code="review_context") from error


def _inspect(directory):
    raw = _read(_path(directory, "manifest.json"))
    manifest = json.loads(raw)
    if type(manifest.get("schema_version")) is int and manifest["schema_version"] > 1:
        raise FutureSchema("Version future de pièces approuvées conservée")
    if (
        set(manifest)
        != {
            "schema_version",
            "kind",
            "purpose",
            "revision",
            "created_utc",
            "approval_sha256",
            "rereads",
            "files",
            "authorizes_export",
        }
        or type(manifest["schema_version"]) is not int
        or manifest["schema_version"] != 1
        or manifest["kind"] != KIND
        or manifest["purpose"] != PURPOSE
        or manifest["authorizes_export"] is not False
    ):
        raise InputError("Objet de pièces approuvées non pris en charge.", code="review_context")
    inventory = manifest["files"]
    if (
        not isinstance(inventory, dict)
        or not 1 <= len(inventory) <= 100
        or set(inventory) <= {"manifest.json"}
        or "manifest.json" in inventory
    ):
        raise InputError("Inventaire de pièces approuvées incompatible.", code="review_context")
    actual = set()
    for index, path in enumerate(directory.rglob("*")):
        if index > 200:
            raise InputError("Inventaire de pièces approuvées trop volumineux.", code="review_context")
        if path.is_symlink():
            raise InputError("Lien de pièces approuvées refusé.", code="review_context")
        if path.is_file():
            actual.add(str(path.relative_to(directory)))
    if actual != set(inventory) | {"manifest.json"}:
        raise InputError("Inventaire de pièces approuvées incomplet.", code="review_context")
    files = {}
    total = 0
    for name, expected in inventory.items():
        if (
            not isinstance(expected, dict)
            or set(expected) != {"bytes", "sha256"}
            or type(expected["bytes"]) is not int
            or not 0 <= expected["bytes"] <= MAX_FILE_BYTES
            or not isinstance(expected["sha256"], str)
            or not re.fullmatch("[a-f0-9]{64}", expected["sha256"])
        ):
            raise InputError("Empreinte de pièce approuvée incompatible.", code="review_context")
        total += expected["bytes"]
        if total > MAX_BYTES:
            raise InputError("Pièces approuvées trop volumineuses.", code="review_context")
        value = _read(_path(directory, name))
        if len(value) != expected["bytes"] or hashlib.sha256(value).hexdigest() != expected["sha256"]:
            raise InputError("Pièce approuvée modifiée.", code="review_context")
        files[name] = value
    inputs = json.loads(files["inputs.json"])
    proof = json.loads(files["reviews.json"])
    report = json.loads(files["geometry/report.json"])
    binding = proof["approval"]
    if set(inputs) != {
        "settings",
        "raster",
        "mechanical",
        "dossier",
        "choices",
        "workshop",
        "framing",
        "source_sha256",
        "brief_sha256",
        "reports",
    } or set(proof) != {
        "approval",
        "records",
        "publication_verified_at_freeze",
        "authorizes_export",
    }:
        raise InputError("Déclarations de la version incompatibles.", code="review_context")
    required_files = {"geometry/" + name for name in report["artifacts"]} | {
        "geometry/report.json",
        "inputs.json",
        "reviews.json",
    }
    if inputs["brief_sha256"]:
        required_files.add("cutting-brief.json")
        if hashlib.sha256(files["cutting-brief.json"]).hexdigest() != inputs["brief_sha256"]:
            raise InputError("Brief différent de la revue.", code="review_context")
    from .mechanical_case import case_identity

    if (
        not isinstance(inputs["reports"], list)
        or len(inputs["reports"]) > 3
        or len({r["run_id"] for r in inputs["reports"]}) != len(inputs["reports"])
    ):
        raise InputError("Rapports de la version incompatibles.", code="review_context")
    for saved in inputs["reports"]:
        prefix = "reports/" + saved["run_id"] + "/"
        record = json.loads(files[prefix + "record.json"])
        case = json.loads(files[prefix + "input-case.json"])
        raw_manifest = files[prefix + "result/manifest.json"]
        inventory = json.loads(raw_manifest)
        if not isinstance(inventory.get("files"), dict) or not 1 <= len(inventory["files"]) <= 100:
            raise InputError("Inventaire de rapport incompatible.", code="review_context")
        required_files.update({prefix + "record.json", prefix + "input-case.json", prefix + "result/manifest.json"})
        for name, sha in inventory["files"].items():
            required_files.add(prefix + "result/" + name)
            if hashlib.sha256(files[prefix + "result/" + name]).hexdigest() != sha:
                raise InputError("Fichier de rapport de la version modifié.", code="review_context")
        data = json.loads(files[prefix + "result/" + ("study.json" if record["study"] else "run.json")])
        if (
            digest(record) != saved["record_sha256"]
            or hashlib.sha256(files[prefix + "input-case.json"]).hexdigest() != saved["input_sha256"]
            or hashlib.sha256(raw_manifest).hexdigest() != saved["result_manifest_sha256"]
            or digest(data) != saved["data_sha256"]
            or record["id"] != saved["run_id"]
            or record["panel"] != saved["panel"]
            or data["execution_status"] != "completed"
            or digest(case_identity(case)) != digest(case_identity(data["case"]))
            or record["configuration_sha256"]
            != digest({"settings": inputs["settings"], "mechanical": inputs["mechanical"]})
        ):
            raise InputError("Rapport différent du dossier approuvé.", code="review_context")
    if set(files) != required_files:
        raise InputError("Fichier étranger aux pièces approuvées.", code="review_context")
    for name, expected in report["artifacts"].items():
        if hashlib.sha256(files["geometry/" + name]).hexdigest() != expected:
            raise InputError("Fichier différent du rapport approuvé.", code="review_context")
    if (
        proof["authorizes_export"] is not False
        or proof["publication_verified_at_freeze"] is not True
        or digest(binding) != manifest["approval_sha256"]
    ):
        raise InputError("Contexte des pièces approuvées incompatible.", code="review_context")
    if (
        set(proof["records"]) != {"cutting", "dossier"}
        or set(binding) != {"cutting", "dossier"}
        or binding["dossier"]["context"]["bindings"]["cutting_context_sha256"]
        != binding["cutting"]["context"]["context_sha256"]
    ):
        raise InputError("Revues de pièces différentes.", code="review_context")
    for scope, matrix, kind in [("cutting", 1, "CuttingReview"), ("dossier", 2, "DossierReview")]:
        context = binding[scope]["context"]
        record = proof["records"][scope]
        cutting_review.validate_history({cutting_review.FIELD: [record]}, matrix=matrix, kind=kind)
        if (
            type(context["schema_version"]) is not int
            or context["schema_version"] != 1
            or context["kind"] != "ReviewContext"
            or type(context["matrix_version"]) is not int
            or context["scope"] != scope
            or context["matrix_version"] != matrix
            or context["context_sha256"] != digest({k: v for k, v in context.items() if k != "context_sha256"})
            or context["geometry_eligible"] is not True
            or context["reasons"]
        ):
            raise InputError("Contexte approuvé incompatible.", code="review_context")
        if (
            record["context_sha256"] != context["context_sha256"]
            or record["epoch"] != binding[scope]["epoch"]
            or record["journal_id"] != binding[scope]["journal_id"]
            or record["decision"] != binding[scope]["decision"]
            or digest(record) != binding[scope]["record_sha256"]
            or record["decision"] is None
        ):
            raise InputError("Décision de pièces différentes.", code="review_context")
        from .review_actions import validate as validate_actions

        author = binding[scope]["author"]
        second = binding[scope]["second_review"]
        validate_actions({"review_actions": [author] + ([second] if second else [])})
        if (
            author["action"] != "author"
            or author["scope"] != scope
            or author["record_sha256"] != digest(record)
            or author["actor_id"] != record["decision"]["actor_id"]
            or author["publication_sequence"] != record["publication_sequence"]
        ):
            raise InputError("Auteur de pièces différentes.", code="review_context")
        if second and (
            second["action"] != "second_review"
            or second["scope"] != scope
            or second["record_sha256"] != digest(record)
            or second["identity_id"] == author["identity_id"]
        ):
            raise InputError("Relecteur incompatible.", code="review_context")
        if scope == "dossier" and author["require_second_reviewer"] and not second:
            raise InputError("Seconde relecture absente.", code="review_context")
    cutting = binding["cutting"]["context"]["bindings"]
    if cutting["parameters_sha256"] != digest(
        {k: inputs[k] for k in ["settings", "raster", "framing", "brief_sha256"]}
    ) or cutting["source_sha256"] != digest({"input": inputs["source_sha256"], "contract": report["source_import"]}):
        raise InputError("Paramètres différents de la revue.", code="review_context")
    pieces = binding["dossier"]["context"]["bindings"]["pieces"]
    from dataclasses import asdict

    dossier_bindings = binding["dossier"]["context"]["bindings"]
    if (
        dossier_bindings["pieces_sha256"] != digest(pieces)
        or dossier_bindings["material_sha256"] != digest(asdict(strict(Material, inputs["mechanical"]["material"])))
        or dossier_bindings["workshop_profile_sha256"] != inputs["workshop"]["etag"]
        or dossier_bindings["choices_sha256"] != digest(inputs["choices"])
        or dossier_bindings["reports_sha256"] != digest(inputs["reports"])
    ):
        raise InputError("Déclarations différentes du dossier approuvé.", code="review_context")
    if workshop_profile.describe(inputs["workshop"]["profile"])["etag"] != inputs["workshop"]["etag"]:
        raise InputError("Profil atelier de la version modifié.", code="review_context")
    if (
        cutting["revision_id"] != manifest["revision"]
        or cutting["report_sha256"] != hashlib.sha256(files["geometry/report.json"]).hexdigest()
        or report["settings"] != inputs["settings"]
    ):
        raise InputError("Rapport des pièces différent.", code="review_context")
    settings = strict(Settings, inputs["settings"])
    if (
        len(pieces) != settings.panels
        or len(report["panels"]) != settings.panels
        or [p["panel"] for p in pieces] != list(range(1, settings.panels + 1))
    ):
        raise InputError("Composition de pièces incompatible.", code="review_context")
    for i, piece in enumerate(pieces):
        prefix = f"geometry/panel-{i + 1:02d}"
        for suffix in ["wkt", "svg", "dxf"]:
            if hashlib.sha256(files[prefix + "." + suffix]).hexdigest() != cutting["panels"][i][suffix + "_sha256"]:
                raise InputError("Contours différents de la revue.", code="review_context")
        if (
            piece["wkt_sha256"] != cutting["panels"][i]["wkt_sha256"]
            or piece["quantity"] != inputs["dossier"]["inputs"]["quantities"]["values"][i]
        ):
            raise InputError("Pièce différente du dossier.", code="review_context")
        for field, key in [
            ("width_mm", "panel_width_mm"),
            ("height_mm", "panel_height_mm"),
            ("thickness_mm", "thickness_mm"),
        ]:
            if piece[field] != inputs["settings"][key]:
                raise InputError("Dimensions différentes du dossier.", code="review_context")
    if digest(bending_bindings(inputs, pieces, manifest["revision"])) != dossier_bindings["bending_sha256"]:
        raise InputError("Pliage différent du dossier approuvé.", code="review_context")
    if manifest["rereads"] != json.loads(encoded(reread(files, settings, report["panels"]))):
        raise InputError("Relectures de pièces incompatibles.", code="review_context")
    return {
        "schema_version": 1,
        "kind": KIND,
        "purpose": PURPOSE,
        "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "approval_sha256": manifest["approval_sha256"],
        "revision": manifest["revision"],
        "panels": len(pieces),
        "files": len(inventory),
        "authorizes_export": False,
    }
