"""Verified, versioned workshop dossier checklist; never supplier qualification."""

from copy import deepcopy
from dataclasses import asdict
from . import projects, dossier_choices, dossier_grades, dossier_inputs, cutting_review, review_context, workshop_profile
from .mechanical_case import digest, case_identity, file_digest, strict, Material
from .model import InputError

MATRIX_VERSION = 2


def _item(identifier, kind, label, state, message, action=None, panel=None, blocking=False, required=True):
    return {
        "id": identifier,
        "kind": kind,
        "label": label,
        "state": state,
        "message": message,
        "action": action,
        "panel": panel,
        "blocking": blocking,
        "requires_examination": required,
    }


def _report(root, project, panel, selected):
    if selected is None:
        return None, None
    record = next((r for r in project["history"] if r["id"] == selected), None)
    binding = {
        "panel": panel,
        "run_id": selected,
        "record_sha256": digest(record),
        "input_sha256": None,
        "result_manifest_sha256": None,
        "data_sha256": None,
    }

    def item(state, message):
        return _item(
            f"report:{panel}",
            "mechanics",
            f"Rapport — panneau {panel}",
            state,
            message,
            "mechanics",
            panel,
            blocking=state != "warning",
        ), binding

    if record is None or record["panel"] != panel:
        return item("missing", "Choisissez un rapport de ce panneau ou retirez la sélection.")
    configuration = digest({"settings": project["settings"], "mechanical": project["mechanical"]})
    shown = projects._present_run(root, project, record, configuration)
    if not shown["current"]:
        return item("stale", "Rapport ancien : choisir un résultat courant ou le retirer.")
    if shown["read_error"] or shown["data"] is None:
        return item("invalid", "Rapport incomplet ou modifié : choisir un autre résultat ou le retirer.")
    data = shown["data"]
    if data.get("execution_status") != "completed" or shown["results"] is None:
        return item("missing", "Calcul non terminé : choisir un résultat complet ou le retirer.")
    if record.get("input_sha256") is None or record.get("result_manifest_sha256") is None:
        return item("invalid", "Rapport sans liaison vérifiable : choisir un nouveau résultat ou le retirer.")
    if digest(case_identity(data["case"])) != digest(case_identity(asdict(projects.build_case(root, panel)["case"]))):
        return item("stale", "Les hypothèses ont changé : choisir un résultat courant ou le retirer.")
    directory = projects.local_file(root, record["directory"])
    binding.update(
        input_sha256=file_digest(directory / "input-case.json"),
        result_manifest_sha256=file_digest(directory / "result/manifest.json"),
        data_sha256=digest(data),
    )
    return item("warning", "Rapport informatif ; résistance et fabrication non qualifiées.")


def build(root, expected_project=None):
    from .cutting_workflow import load_project_brief

    cutting, root, project, report = review_context._cutting(root)
    if expected_project is not None and project != expected_project:
        raise InputError("Le dossier a changé. Rouvrez sa revue.", code="review_context_conflict")
    declarations = dossier_inputs.describe(root, project)
    choices = dossier_choices.describe(project)
    profile = workshop_profile.load(root)
    reviewed = cutting_review.describe(root, project)
    rows = []
    rows.append(
        _item(
            "cutting",
            "cutting",
            "Découpe",
            "complete" if reviewed["status"] == "accepted" else "missing",
            "Découpe revue." if reviewed["status"] == "accepted" else "Revoir la découpe de tous les panneaux.",
            "cutting",
            blocking=reviewed["status"] != "accepted",
        )
    )
    q = declarations["inputs"]["quantities"]
    settings = project["settings"]
    pieces = []
    for panel in report["panels"]:
        index = panel["index"]
        quantity = q["values"][index - 1] if declarations["quantity_state"] == "current" else None
        geometry = not any(reason.startswith(f"panel:{index}:") for reason in cutting["reasons"])
        state = "complete" if geometry and quantity is not None else "missing" if geometry else "invalid"
        action = "quantities" if quantity is None and geometry else "cutting" if not geometry else None
        rows.append(
            _item(
                f"piece:{index}",
                "piece",
                f"Panneau {index}",
                state,
                f"{quantity} pièce(s) · {settings['panel_width_mm']:g} × {settings['panel_height_mm']:g} mm · {settings['thickness_mm']:g} mm"
                if state == "complete"
                else "Enregistrer les quantités."
                if geometry
                else "Corriger et relire ce panneau.",
                action,
                index,
                blocking=state != "complete",
            )
        )
        pieces.append(
            {
                "panel": index,
                "quantity": quantity,
                "width_mm": settings["panel_width_mm"],
                "height_mm": settings["panel_height_mm"],
                "thickness_mm": settings["thickness_mm"],
                "wkt_sha256": cutting["bindings"]["panels"][index - 1]["wkt_sha256"],
            }
        )
    material = profile["profile"]["rules"]["material"]
    has_material = bool(material["value"].strip())
    sourced = bool(material["source"].strip() and material["date"])
    rows.append(
        _item(
            "material",
            "material",
            "Matière déclarée",
            "missing" if not has_material else "complete" if sourced else "warning",
            "Renseigner la matière du dossier."
            if not has_material
            else material["value"]
            if sourced
            else "Matière déclarée ; source à confirmer.",
            "material",
            blocking=not has_material,
        )
    )
    has_workshop = bool(profile["profile"]["name"].strip())
    scope = next((p["rules"]["scope"] for p in report["panels"] if "scope" in p.get("rules", {})), None)
    rules_status = workshop_profile.describe(workshop_profile.scoped(profile["profile"], scope))["status"] if scope else profile["status"]
    rows.append(
        _item(
            "workshop",
            "workshop",
            "Atelier",
            "missing" if not has_workshop else "complete" if rules_status == "confirmed" else "warning",
            "Renseigner le nom de l’atelier."
            if not has_workshop
            else profile["profile"]["name"]
            + (" · règles déclarées confirmées" if rules_status == "confirmed" else " · règles à confirmer"),
            "workshop",
            blocking=not has_workshop,
        )
    )
    rows.append(
        _item(
            "choices",
            "choices",
            "Contenu du dossier",
            "complete" if choices["state"] == "current" else "missing",
            "Plis et rapports choisis pour tous les panneaux."
            if choices["state"] == "current"
            else "Enregistrer les plis et les rapports à joindre.",
            "choices",
            blocking=choices["state"] != "current",
        )
    )
    selected = {p["panel"]: p for p in choices["choices"]["pieces"]}
    bends = []
    reports = []
    for piece in pieces:
        index = piece["panel"]
        choice = selected.get(index, {})
        if choice.get("bending_required"):
            old = [b for b in declarations["inputs"]["bending"] if b["panel"] == index]
            bend = next(
                (
                    b
                    for b in old
                    if b["revision_id"] == cutting["bindings"]["revision_id"]
                    and b["geometry_sha256"] == piece["wkt_sha256"]
                    and b["dimensions"]
                    == {
                        "width_mm": piece["width_mm"],
                        "height_mm": piece["height_mm"],
                        "thickness_mm": piece["thickness_mm"],
                        "unit": "mm",
                    }
                ),
                None,
            )
            bends.append({"panel": index, "input": deepcopy(bend)})
            state = "warning" if bend else "stale" if old else "missing"
            rows.append(
                _item(
                    f"bending:{index}",
                    "bending",
                    f"Pliage — panneau {index}",
                    state,
                    "Fiche préparée ; pliage à confirmer avec l’atelier."
                    if bend
                    else "Fiche ancienne : préparer le pliage courant."
                    if old
                    else "Préparer une fiche pour le pli déclaré.",
                    "bending",
                    index,
                    blocking=bend is None,
                )
            )
        item, binding = _report(root, project, index, choice.get("selected_report_id"))
        if item is not None:
            rows.append(item)
            reports.append(binding)
    if not reports:
        rows.append(
            _item(
                "mechanics:optional",
                "mechanics",
                "Mécanique facultative",
                "not_required",
                "Aucun rapport sélectionné.",
                "choices",
                required=False,
            )
        )
    body = {
        "schema_version": 1,
        "kind": "ReviewContext",
        "scope": "dossier",
        "matrix_version": MATRIX_VERSION,
        "geometry_eligible": cutting["geometry_eligible"],
        "reasons": cutting["reasons"],
        "bindings": {
            "cutting_context_sha256": cutting["context_sha256"],
            "pieces": pieces,
            "pieces_sha256": digest(pieces),
            "material_sha256": digest(asdict(strict(Material, project["mechanical"]["material"]))),
            "workshop_profile_sha256": profile["etag"],
            "choices_sha256": digest(choices),
            "bending_sha256": digest(bends),
            "reports_sha256": digest(reports),
            "checklist_sha256": digest(rows),
            "cutting_review_sha256": digest(
                {k: reviewed[k] for k in ("status", "context", "journal_id", "epoch", "decision")}
            ),
        },
    }
    context = {**body, "context_sha256": digest(body)}
    # Told to the reviewer but left out of the digest above: every name compared is already bound to the
    # context, and a dossier reviewed before this notice existed stays reviewed.
    notice = dossier_grades.grade_notice(
        report,
        {"workshop": profile, "mechanical": project["mechanical"], "dossier": declarations},
        load_project_brief(root),
    )
    if notice:
        rows = [{**row, "state": "warning", "message": notice} if row["id"] == "material" else row for row in rows]
    return {
        "context": context,
        "items": rows,
        "choices": choices,
        "ready": not any(row["blocking"] for row in rows),
        "reports": reports,
        "bending": bends,
        "qualification_status": "not_evaluated",
        "authorizes_export": False,
    }, project
