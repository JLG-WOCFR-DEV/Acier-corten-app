"""Versioned review bindings, without decisions, publication or export authority.

A4.01 defines these read-only contexts. A4.02 must bind decisions to a verified
journal epoch: a matching content hash alone must never revive an old approval.
Call builders under the writer lock when using them in a future mutation.
"""

import json
import math
import re
from dataclasses import asdict

from . import projects
from .mechanical_case import Material, digest, file_digest, strict
from .model import InputError

SCHEMA_VERSION = 1
MATRIX_VERSION = 1
STATUSES = ("checked_in_supported_scope", "review_required")


def _freeze(value):
    """Copy finite JSON only, so callers cannot edit a context through aliases."""
    try:
        return json.loads(json.dumps(value, allow_nan=False, sort_keys=True))
    except (TypeError, ValueError) as exc:
        raise InputError("Contexte de revue non représentable", code="review_context") from exc


def _context(scope, bindings, geometry_eligible, reasons):
    body = _freeze(
        {
            "schema_version": SCHEMA_VERSION,
            "kind": "ReviewContext",
            "scope": scope,
            "matrix_version": MATRIX_VERSION,
            "bindings": bindings,
            "geometry_eligible": geometry_eligible,
            "reasons": reasons,
        }
    )
    return {**body, "context_sha256": digest(body)}


def _cutting(root):
    root, project = projects.load(root)
    revision, folder, report = projects.active(root, project)
    if type(report.get("schema_version")) is not int or report["schema_version"] != 1:
        raise InputError("Version du contrôle géométrique non prise en charge", code="review_context")
    # Even a syntactically valid project.json edited outside the UI must not pair
    # a historical revision with new source/settings and dirty=false.
    if (
        revision.get("source_sha256") != project["source"]["sha256"]
        or revision.get("settings") != project["settings"]
        or revision.get("raster") != project["raster"]
    ):
        raise InputError("La révision ne correspond plus aux paramètres enregistrés", code="review_context")
    from .import_framing import active as framing, context as import_parameters
    from .source_import import validate_contract

    contract = report.get("source_import")
    if contract is None:
        raise InputError("Contrat d’import absent : recontrôler le projet", code="review_context")
    validate_contract(root, folder, contract)
    if contract["input"]["sha256"] != project["source"]["sha256"] or contract["context_sha256"] != digest(
        import_parameters(project["settings"], project["raster"], framing(project))
    ):
        raise InputError("Le contrat d’import n’est plus courant", code="review_context")
    from .cutting_workflow import load_project_brief

    brief = load_project_brief(root)
    brief_sha = file_digest(root / "cutting-brief.json") if brief is not None else None
    saved_brief = report.get("cutting_brief")
    if (saved_brief.get("sha256") if isinstance(saved_brief, dict) else None) != brief_sha:
        raise InputError("Le brief de découpe a changé : recontrôler le projet", code="review_context")
    panels = report.get("panels")
    if (
        not isinstance(panels, list)
        or len(panels) != project["settings"]["panels"]
        or [p.get("index") for p in panels if isinstance(p, dict)] != list(range(1, len(panels) + 1))
    ):
        raise InputError("Panneaux de revue incomplets", code="review_context")
    geometry, controls, observations, reasons = [], [], [], []
    for panel in panels:
        index = panel["index"]
        base = f"panel-{index:02d}"
        geometry.append(
            {
                "panel": index,
                "wkt_sha256": file_digest(folder / (base + ".wkt")),
                "svg_sha256": file_digest(folder / (base + ".svg")),
                "dxf_sha256": panel.get("dxf_sha256"),
            }
        )
        findings = panel.get("findings")
        if not isinstance(findings, list) or any(
            not isinstance(f, dict)
            or not isinstance(f.get("code"), str)
            or not f["code"]
            or not isinstance(f.get("message"), str)
            or not f["message"]
            or f.get("severity") not in ("error", "warning", "info")
            for f in findings
        ):
            raise InputError("Observations de revue illisibles", code="review_context")
        status = panel.get("geometry_status")
        if status not in STATUSES:
            reasons.append(f"panel:{index}:geometry_not_supported")
        if any(f["severity"] == "error" for f in findings):
            reasons.append(f"panel:{index}:geometry_error")
        roundtrip = panel.get("dxf_roundtrip")
        if not isinstance(roundtrip, dict) or roundtrip.get("passed") is not True:
            reasons.append(f"panel:{index}:dxf_not_verified")
        dxf = panel.get("dxf_file")
        if (
            not isinstance(dxf, str)
            or dxf != base + ".dxf"
            or not isinstance(panel.get("dxf_sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", panel["dxf_sha256"])
        ):
            reasons.append(f"panel:{index}:dxf_binding_missing")
        elif file_digest(folder / dxf) != panel["dxf_sha256"]:
            raise InputError("DXF de revue modifié", code="review_context")
        controls.append(
            {
                "panel": index,
                "geometry_status": status,
                "dxf_roundtrip": roundtrip,
                "metrics": panel.get("metrics"),
                "limitations": panel.get("limitations"),
            }
        )
        observations.append({"panel": index, "findings": findings})
    bindings = {
        "revision_id": revision["id"],
        "report_sha256": revision["report_sha256"],
        "source_sha256": digest({"input": project["source"]["sha256"], "contract": contract}),
        "parameters_sha256": digest(
            {
                "settings": project["settings"],
                "raster": project["raster"],
                "framing": framing(project),
                "brief_sha256": brief_sha,
            }
        ),
        "geometry_sha256": digest(geometry),
        "controls_sha256": digest(
            {"worker_version": report.get("worker_version"), "versions": report.get("versions"), "panels": controls}
        ),
        "observations_sha256": digest(observations),
        "panels": geometry,
    }
    return _context("cutting", bindings, not reasons, reasons), root, project, report


def cutting_context(root):
    """Read and verify the saved source, revision, all panels and artifacts."""
    return _cutting(root)[0]


def dossier_context(root, quantities):
    """Quantities are explicit per-panel saved-input candidates, never inferred.

    Persistence/migration and the full checklist belong to A4.04/A4.05. This
    function does not save a local quantity or declare a profile confirmed.
    """
    cutting, root, project, report = _cutting(root)
    count = len(report["panels"])
    if (
        not isinstance(quantities, dict)
        or set(quantities) != set(range(1, count + 1))
        or any(type(key) is not int for key in quantities)
        or any(type(value) is not int or not 1 <= value <= 10000 for value in quantities.values())
    ):
        raise InputError("Quantités entières de 1 à 10 000 requises pour chaque panneau", code="review_context")
    from .workshop_profile import load as workshop

    material = asdict(strict(Material, project["mechanical"]["material"]))
    profile = workshop(root)
    pieces = [
        {
            "panel": panel["index"],
            "quantity": quantities[panel["index"]],
            "width_mm": project["settings"]["panel_width_mm"],
            "height_mm": project["settings"]["panel_height_mm"],
            "thickness_mm": project["settings"]["thickness_mm"],
            "wkt_sha256": cutting["bindings"]["panels"][panel["index"] - 1]["wkt_sha256"],
        }
        for panel in report["panels"]
    ]
    return _context(
        "dossier",
        {
            "cutting_context_sha256": cutting["context_sha256"],
            "pieces": pieces,
            "pieces_sha256": digest(pieces),
            "material_sha256": digest(material),
            "workshop_profile_sha256": profile["etag"],
        },
        cutting["geometry_eligible"],
        cutting["reasons"],
    )


def match_decision(context, decision):
    """A content match is necessary, never sufficient for any export permission.

    No journal, author or revocation is verified by this pure function. The
    future journal must verify sequence/epoch and prevent restored approvals.
    """

    def result(state):
        return {"state": state, "context_matches": state == "matched", "authorizes_export": False}

    if (
        not isinstance(context, dict)
        or set(context)
        != {
            "schema_version",
            "kind",
            "scope",
            "matrix_version",
            "bindings",
            "geometry_eligible",
            "reasons",
            "context_sha256",
        }
        or context.get("schema_version") != SCHEMA_VERSION
        or type(context["schema_version"]) is not int
        or context.get("kind") != "ReviewContext"
        or context.get("matrix_version") != MATRIX_VERSION
        or type(context["matrix_version"]) is not int
        or context.get("scope") not in ("cutting", "dossier")
    ):
        return result("invalid")
    if (
        type(context.get("geometry_eligible")) is not bool
        or not isinstance(context.get("reasons"), list)
        or any(not isinstance(reason, str) or not reason for reason in context["reasons"])
        or context["geometry_eligible"] != (not context["reasons"])
        or not isinstance(context.get("bindings"), dict)
    ):
        return result("invalid")
    bindings = context["bindings"]
    hash_fields = (
        {
            "report_sha256",
            "source_sha256",
            "parameters_sha256",
            "geometry_sha256",
            "controls_sha256",
            "observations_sha256",
        }
        if context["scope"] == "cutting"
        else {"cutting_context_sha256", "pieces_sha256", "material_sha256", "workshop_profile_sha256"}
    )
    other_fields = {"revision_id", "panels"} if context["scope"] == "cutting" else {"pieces"}
    if set(bindings) != hash_fields | other_fields or any(
        not isinstance(bindings[key], str) or not re.fullmatch(r"[0-9a-f]{64}", bindings[key]) for key in hash_fields
    ):
        return result("invalid")
    try:
        rows = bindings.get("panels" if context["scope"] == "cutting" else "pieces")
        if (
            not isinstance(rows, list)
            or not 1 <= len(rows) <= 3
            or any(not isinstance(row, dict) for row in rows)
            or [row.get("panel") for row in rows] != list(range(1, len(rows) + 1))
            or any(type(row.get("panel")) is not int for row in rows)
        ):
            return result("invalid")
        for row in rows:
            if context["scope"] == "cutting":
                if (
                    set(row) != {"panel", "wkt_sha256", "svg_sha256", "dxf_sha256"}
                    or any(
                        not isinstance(row.get(key), str) or not re.fullmatch(r"[0-9a-f]{64}", row[key])
                        for key in ("wkt_sha256", "svg_sha256")
                    )
                    or (
                        row["dxf_sha256"] is not None
                        and (
                            not isinstance(row["dxf_sha256"], str)
                            or not re.fullmatch(r"[0-9a-f]{64}", row["dxf_sha256"])
                        )
                    )
                ):
                    return result("invalid")
                if context["geometry_eligible"] and row["dxf_sha256"] is None:
                    return result("invalid")
            elif (
                set(row) != {"panel", "quantity", "width_mm", "height_mm", "thickness_mm", "wkt_sha256"}
                or type(row.get("quantity")) is not int
                or not 1 <= row["quantity"] <= 10000
                or any(
                    type(row.get(key)) not in (int, float) or not math.isfinite(row[key]) or row[key] <= 0
                    for key in ("width_mm", "height_mm", "thickness_mm")
                )
                or not isinstance(row.get("wkt_sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", row["wkt_sha256"])
            ):
                return result("invalid")
        if context["scope"] == "cutting":
            if (
                not isinstance(bindings["revision_id"], str)
                or not bindings["revision_id"]
                or digest(rows) != bindings["geometry_sha256"]
            ):
                return result("invalid")
        elif digest(rows) != bindings["pieces_sha256"]:
            return result("invalid")
        if digest({k: v for k, v in context.items() if k != "context_sha256"}) != context.get("context_sha256"):
            return result("invalid")
    except (TypeError, ValueError):
        return result("invalid")
    if context.get("geometry_eligible") is not True:
        return result("blocked")
    if decision is None:
        return result("missing")
    if not isinstance(decision, dict) or type(decision.get("schema_version")) is not int:
        return result("invalid")
    if decision["schema_version"] > SCHEMA_VERSION:
        return result("future")
    if (
        set(decision) != {"schema_version", "kind", "scope", "matrix_version", "status", "context_sha256"}
        or decision["schema_version"] != SCHEMA_VERSION
        or decision.get("kind") != "ReviewDecisionBinding"
        or decision.get("scope") != context["scope"]
        or type(decision.get("matrix_version")) is not int
        or decision["matrix_version"] != MATRIX_VERSION
        or not isinstance(decision.get("context_sha256"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", decision["context_sha256"])
    ):
        return result("invalid")
    if decision["status"] == "rejected":
        return result("rejected")
    if decision["status"] not in ("accepted", "revoked"):
        return result("invalid")
    if decision["status"] == "revoked":
        return result("revoked")
    return result("matched" if decision["context_sha256"] == context["context_sha256"] else "stale")
