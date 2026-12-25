"""One structured request on stdin; JSON line events on stdout. No HTTP server."""

import json
import os
import sys
import time
import traceback
from . import projects
from .doctor import diagnose
from .model import InputError


def emit(event, data):
    encoded = json.dumps({"event": event, "data": data}, ensure_ascii=False, allow_nan=False)
    print(encoded, flush=True)
    return len(encoded.encode("utf-8"))


def _required_value(request, key):
    if key not in request:
        raise InputError(f"{key} : champ requis", code="schema")
    return request[key]


def _required_text(request, key):
    value = request.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{key} : texte requis", code="schema")
    return value


def _guard_mutation(request):
    from .worker_execution import MUTATIONS

    if request.get("operation") in MUTATIONS and isinstance(request.get("path"), str):
        from .worker_commands import guard
        from .journal_recovery import guard as guard_repair

        guard_repair(request["path"])
        guard(request["path"])


def dispatch(request):
    if not isinstance(request, dict):
        raise InputError("Requête JSON objet requise", code="schema")
    operation = request.get("operation")
    if not isinstance(operation, str) or not operation:
        raise InputError("Opération texte requise", code="schema")
    _guard_mutation(request)
    if operation == "inspect_project_creation_repair":
        from .creation_receipt_recovery import describe

        path = _required_text(request, "path")
        return {"path": path, "repair": describe(path)}
    if operation == "resolve_project_creation_repair":
        from .creation_receipt_recovery import resolve

        return resolve(
            _required_text(request, "path"),
            _required_text(request, "expected_repair_context"),
            _required_text(request, "mode"),
            request.get("project_copy"),
        )
    if operation == "inspect_project_creation":
        from .project_creation import inspect

        return inspect(_required_text(request, "path"))
    if operation == "resolve_project_creation":
        from .project_creation import resolve

        return resolve(
            _required_text(request, "path"),
            _required_text(request, "expected_creation_context"),
            _required_text(request, "mode"),
        )
    if operation == "inspect_journal_recovery":
        from .journal_recovery import describe
        from pathlib import Path

        path = Path(_required_text(request, "path")).resolve()
        return {"path": str(path), "recovery": describe(path)}
    if operation == "repair_journal":
        from .journal_recovery import repair

        return repair(
            _required_text(request, "path"),
            _required_text(request, "expected_repair_context"),
            request.get("project_copy", "current"),
        )
    if operation == "resolve_command":
        from .worker_commands import resolve

        return resolve(
            _required_text(request, "path"), _required_text(request, "command_id"), _required_text(request, "mode")
        )
    emit("progress", {"stage": operation, "message": "Traitement : " + str(operation)})
    if operation == "doctor":
        return diagnose()
    if operation == "generate_local_svg":
        from .local_generation import generate
        return generate(request.get("prompt"), request.get("spec"), request.get("workshop"),
                        request.get("target"), request.get("tolerance"), request.get("mode","parametric"))
    if operation in ("check_generated_svg", "create_generated_svg_draft"):
        from . import cutting_workflow

        if operation == "check_generated_svg":
            return cutting_workflow.check_svg(request.get("svg"), request.get("spec"), request.get("workshop"))
        return cutting_workflow.create_svg_draft(
            request.get("svg"),
            request.get("spec"),
            request.get("prompt"),
            repair_disconnected=request.get("repair_disconnected", False),
            description=request.get("description", ""),
            generation=request.get("generation"),
            workshop=request.get("workshop"),
            arbitration=request.get("arbitration"),
        )
    if operation == "resume_cutting_workflow":
        from .cutting_workflow import resume_workflow

        return resume_workflow(_required_text(request, "path"))
    if operation == "export_project_comparison":
        from .project_comparison_package import export_package

        return export_package(request.get("left"), request.get("right"), request.get("destination"))
    if operation in ("project_result_choices", "compare_project_results", "compare_cuttings"):
        from . import project_comparison

        if operation == "compare_cuttings":
            return project_comparison.compare_cuttings(request.get("left"), request.get("right"))
        if operation == "project_result_choices":
            return project_comparison.choices(request.get("paths"))
        return project_comparison.compare(request.get("left"), request.get("right"), request.get("with_views", True))
    if operation == "duplicate_project":
        from .project_variants import duplicate_project

        return duplicate_project(
            _required_text(request, "path"), _required_text(request, "expected_updated_utc"), name=request.get("name"),
            adaptation=request.get("adaptation"),
        )
    if operation == "propose_privacy_variants":
        from . import privacy_variants

        return privacy_variants.propose(
            _required_text(request, "path"), panel=request.get("panel", 1), preserved_zones=request.get("preserved_zones")
        )
    if operation == "apply_privacy_variant":
        from . import privacy_variants

        return privacy_variants.apply(
            _required_text(request, "path"),
            _required_text(request, "kind"),
            _required_text(request, "expected_revision"),
            panel=request.get("panel", 1),
            preserved_zones=request.get("preserved_zones"),
        )
    if operation == "preview_format":
        from .format_adaptation import preview

        return preview(_required_text(request, "path"), _required_value(request, "adaptation"))
    if operation in ("backup_project", "restore_project"):
        from .project_backup import backup_project, restore_project

        if operation == "backup_project":
            return backup_project(_required_text(request, "path"), _required_text(request, "destination"))
        return restore_project(_required_text(request, "archive"), _required_text(request, "destination"))
    if operation == "list_drafts":
        from .drafts import list_drafts

        folders = request.get("folders", [])
        if not isinstance(folders, list) or len(folders) > 4 or not all(isinstance(f, str) and f.strip() for f in folders):
            raise InputError("folders : liste de chemins attendue", code="schema")
        return list_drafts(folders=folders)
    if operation == "project_drawing":
        from .drafts import project_drawing

        return project_drawing(_required_text(request, "path"))
    if operation == "create_motif_draft":
        from .drafts import create_draft

        return create_draft(_required_text(request, "motif"), options=request.get("options"))
    if operation == "motif_catalog":
        from .motif_catalog import read_catalog

        return read_catalog()
    if operation == "new_project_from_motif":
        from .motif_catalog import open_motif

        return open_motif(_required_text(request, "path"), _required_text(request, "motif"))
    if operation == "new_project":
        if "image_brief" in request:
            from .cutting_workflow import create_mask_project
            if request.get("settings") is not None:
                raise InputError("Les dimensions du projet PNG proviennent du brief image.")
            created = create_mask_project(_required_text(request, "path"), _required_text(request, "source"), request["image_brief"])
            from pathlib import Path
            from .cutting_workflow import load_project_brief
            mask = (load_project_brief(Path(created["path"])) or {}).get("image_mask", {})
            from .conformance import describe_mask_repair, describe_repair, describe_specks
            said = []
            if "mask_repair" in mask.get("vectorization", {}):
                said.append(describe_mask_repair(mask["vectorization"]["mask_repair"], max(mask["placement"]["scale_mm_per_px"])))
            if mask.get("specks_removed"):
                said.append(describe_specks(mask["specks_removed"]))
            if mask.get("repair"):
                said.append(describe_repair(mask["repair"]))
            if said:
                emit("progress", {"stage": operation, "message": " ".join(said)})
            return created
        return projects.new_project(
            _required_text(request, "path"), _required_text(request, "source"), request.get("settings")
        )
    if operation == "new_project_from_trial":
        from .privacy_trials import open_trial

        return open_trial(_required_text(request, "path"), _required_text(request, "trial"))
    if operation == "new_project_from_preset":
        from .motif_presets import open_preset

        return open_preset(_required_text(request, "path"), _required_text(request, "preset"))
    if operation == "open_project":
        return projects.snapshot(_required_text(request, "path"))
    if operation == "inspect_cutting_review":
        from .cutting_review import describe

        return {"review": describe(_required_text(request, "path"))}
    if operation == "inspect_dossier_review":
        from .dossier_review import describe

        return {"review": describe(_required_text(request, "path"))}
    if operation == "update_review_people":
        from .review_people import update

        return update(
            _required_text(request, "path"),
            _required_text(request, "expected_identity_sha256"),
            _required_value(request, "change"),
        )
    if operation == "inspect_review_history":
        from .review_actions import inspect_history

        return inspect_history(_required_text(request, "path"), _required_text(request, "scope"))
    if operation in ("second_review", "revoke_review"):
        from .review_actions import act

        return act(
            _required_text(request, "path"),
            _required_text(request, "scope"),
            "second_review" if operation == "second_review" else "revoke",
            _required_text(request, "review_context_sha256"),
            _required_value(request, "review_epoch"),
            _required_text(request, "journal_id"),
            _required_text(request, "record_sha256"),
            _required_text(request, "expected_identity_sha256"),
        )
    if operation == "save_dossier_choices":
        from .dossier_choices import save

        return save(
            _required_text(request, "path"),
            _required_text(request, "expected_choices_sha256"),
            _required_value(request, "choices"),
        )
    if operation == "examine_dossier_item":
        from .dossier_review import examine

        return examine(
            _required_text(request, "path"),
            _required_text(request, "review_context_sha256"),
            _required_value(request, "review_epoch"),
            _required_text(request, "journal_id"),
            _required_text(request, "item_id"),
            _required_value(request, "examined"),
        )
    if operation == "accept_dossier_review":
        from .dossier_review import accept

        return accept(
            _required_text(request, "path"),
            _required_text(request, "review_context_sha256"),
            _required_value(request, "review_epoch"),
            _required_text(request, "journal_id"),
            request.get("expected_identity_sha256"),
        )
    if operation == "load_dossier_inputs":
        from .dossier_inputs import describe

        return describe(_required_text(request, "path"))
    if operation == "save_dossier_inputs":
        from .dossier_inputs import save

        return save(
            _required_text(request, "path"),
            _required_text(request, "expected_dossier_sha256"),
            _required_value(request, "inputs"),
            request.get("local_copy"),
        )
    if operation == "examine_cutting_item":
        from .cutting_review import examine

        return examine(
            _required_text(request, "path"),
            _required_text(request, "review_context_sha256"),
            _required_value(request, "review_epoch"),
            _required_text(request, "journal_id"),
            _required_value(request, "item_ids") if "item_ids" in request else _required_text(request, "item_id"),
            _required_value(request, "examined"),
        )
    if operation == "accept_cutting_review":
        from .cutting_review import accept

        return accept(
            _required_text(request, "path"),
            _required_text(request, "review_context_sha256"),
            _required_value(request, "review_epoch"),
            _required_text(request, "journal_id"),
            request.get("expected_identity_sha256"),
        )
    if operation == "preview_import":
        from .import_preview import preview

        return preview(
            _required_text(request, "path"),
            _required_text(request, "expected_updated_utc"),
            _required_text(request, "expected_source_sha256"),
            _required_value(request, "expected_revision"),
            _required_value(request, "settings"),
            _required_value(request, "raster"),
            _required_value(request, "panel"),
        )
    if operation == "suggest_readings":
        from .image_reading import project_candidates

        return project_candidates(
            _required_text(request, "path"),
            _required_text(request, "expected_source_sha256"),
            _required_value(request, "settings"),
        )
    if operation == "prepare_import_candidate":
        from .import_candidates import prepare

        return prepare(
            _required_text(request, "path"),
            _required_text(request, "expected_updated_utc"),
            _required_text(request, "expected_source_sha256"),
            _required_value(request, "expected_revision"),
            _required_value(request, "settings"),
            _required_value(request, "mechanical"),
            _required_value(request, "raster"),
            _required_value(request, "normalize_svg"),
            request.get("svg_strokes", "refuse"),
        )
    if operation == "apply_import_candidate":
        from .import_candidates import apply

        return apply(
            _required_text(request, "path"),
            _required_text(request, "candidate"),
            _required_text(request, "candidate_sha256"),
            _required_text(request, "expected_updated_utc"),
            _required_text(request, "expected_source_sha256"),
            _required_value(request, "expected_revision"),
        )
    if operation == "save_settings_draft":
        from .settings_drafts import save_draft

        return save_draft(
            _required_text(request, "path"),
            _required_text(request, "id"),
            _required_value(request, "sequence"),
            _required_text(request, "base_sha256"),
            _required_value(request, "values"),
        )
    if operation == "dismiss_settings_draft":
        from .settings_drafts import dismiss

        return dismiss(_required_text(request, "path"), _required_text(request, "id"))
    if operation == "recover_project":
        return projects.recover_project(_required_text(request, "path"))
    if operation == "resume_pending_project":
        return projects.resume_pending(_required_text(request, "path"))
    if operation == "stability_cycle":
        from .stability import project_cycle

        return project_cycle(
            _required_text(request, "path"), _required_value(request, "panel"), _required_text(request, "run_id"),
            _required_value(request, "imperfection_mm"), _required_text(request, "shape"),
            on_level=lambda level, total: emit("progress", {"stage": operation, "message": f"Charge-décharge · maillage {level}/{total}"}),
        )
    if operation == "stability_modes":
        from .stability import project_modes

        return project_modes(
            _required_text(request, "path"), _required_value(request, "panel"), _required_text(request, "run_id"),
            on_level=lambda level, total: emit("progress", {"stage": operation, "message": f"Flambement · maillage {level}/{total}"}),
        )
    if operation == "view_3d":
        from .view3d import project_view

        return project_view(_required_text(request, "path"), _required_value(request, "panel"), request.get("run_id"))
    if operation == "configure":
        return projects.configure(
            _required_text(request, "path"),
            _required_value(request, "settings"),
            _required_value(request, "mechanical"),
            _required_value(request, "raster"),
            request.get("site"),
            request.get("draft"),
        )
    if operation == "set_import_framing":
        from .import_framing import set_framing

        return set_framing(
            _required_text(request, "path"),
            _required_text(request, "expected_updated_utc"),
            _required_text(request, "expected_source_sha256"),
            _required_value(request, "options"),
            _required_value(request, "dimensions"),
        )
    if operation == "straighten_photo":
        from .straighten import straighten_photo

        return straighten_photo(
            _required_text(request, "path"),
            _required_text(request, "expected_updated_utc"),
            _required_text(request, "expected_source_sha256"),
            _required_value(request, "corners"),
            _required_value(request, "dimensions"),
        )
    if operation == "motif_gaps":
        from .motif_gaps import project_table

        return project_table(
            _required_text(request, "path"), _required_text(request, "motif"), _required_value(request, "reach")
        )
    if operation == "analyze":
        return projects.analyze_project(_required_text(request, "path"))
    if operation == "calculate":
        if "study" in request and type(request.get("study")) is not bool:
            raise InputError("study : booléen requis", code="schema")
        return projects.calculate_project(
            _required_text(request, "path"),
            _required_value(request, "panel"),
            _required_text(request, "solver"),
            request.get("study", True),
            lambda data: emit("progress", data),
        )
    if operation == "export_review":
        return projects.export_review(_required_text(request, "path"), _required_text(request, "destination"))
    if operation == "inspect_workshop_preparation":
        from .frozen_pieces import preparation

        return preparation(_required_text(request, "path"))
    if operation == "freeze_workshop_pieces":
        from .frozen_pieces import freeze

        return freeze(
            _required_text(request, "path"),
            _required_text(request, "expected_revision"),
            _required_text(request, "expected_approval_sha256"),
        )
    if operation == "inspect_frozen_pieces":
        from .frozen_pieces import inspect

        return inspect(_required_text(request, "directory"), request.get("expected_manifest_sha256"))
    if operation == "export_frozen_plan":
        from .cutting_plan import export

        return export(
            _required_text(request, "directory"),
            _required_text(request, "expected_manifest_sha256"),
            _required_text(request, "destination"),
        )
    if operation == "export_frozen_package":
        from .workshop_package import export

        return export(
            _required_text(request, "directory"),
            _required_text(request, "expected_manifest_sha256"),
            _required_text(request, "destination"),
        )
    if operation == "prepare_workshop_export":
        from .workshop_exports import prepare
        return prepare(_required_text(request, "path"), _required_text(request, "frozen_id"),
                       _required_text(request, "expected_manifest_sha256"))
    if operation == "publish_workshop_export":
        from .workshop_exports import publish
        return publish(_required_text(request, "path"), _required_text(request, "export_id"),
                       _required_text(request, "expected_record_sha256"), _required_text(request, "destination"))
    if operation == "cancel_workshop_export":
        from .workshop_exports import cancel
        return cancel(_required_text(request, "path"), _required_text(request, "export_id"),
                      _required_text(request, "expected_record_sha256"))
    if operation == "inspect_workshop_exports":
        from .workshop_exports import describe
        return describe(_required_text(request, "path"))
    if operation == "resume_workshop_export":
        from .workshop_exports import resume
        return resume(_required_text(request, "path"), _required_text(request, "export_id"),
                      _required_text(request, "expected_record_sha256"))
    if operation == "declare_workshop_sent":
        from .workshop_delivery import declare
        if set(request) != {'operation','path','export_id','expected_record_sha256','expected_archive_sha256','recipient','channel'}:
            raise InputError('Déclaration manuelle incompatible ; aucun envoi confirmé déduit.')
        return declare(_required_text(request,'path'),_required_text(request,'export_id'),
                       _required_text(request,'expected_record_sha256'),_required_text(request,'expected_archive_sha256'),
                       _required_text(request,'recipient'),_required_text(request,'channel'))
    if operation == "record_supplier_response":
        from .supplier_response import record
        fields = {'response_date', 'reference', 'quantity', 'decision', 'reservations', 'confirmed_rules'}
        if set(request) != {'operation', 'path', 'transmission_id', 'expected_archive_sha256'} | fields:
            raise InputError('Réponse fournisseur incompatible ; rien enregistré.')
        return record(_required_text(request, 'path'), _required_text(request, 'transmission_id'),
                      _required_text(request, 'expected_archive_sha256'), {k: request[k] for k in fields})
    if operation == "apply_supplier_rules":
        from .supplier_response import apply_rules
        result = apply_rules(_required_text(request, 'path'), _required_text(request, 'response_id'),
                             _required_text(request, 'expected_profile_sha256'),
                             _required_value(request, 'confirmed_by'))
        return {**result, "project_snapshot": projects.snapshot(_required_text(request, 'path'))}
    if operation == "inspect_laser_zones":
        from .laser_zones import inspect_project
        return inspect_project(_required_text(request, "path"), _required_value(request, "panel"),
                               request.get("expected_revision"))
    if operation == "prepare_trial_coupon":
        from .coupon_record import describe
        return describe(_required_text(request, "path"), _required_value(request, "choices"), request.get("expected_revision"))
    if operation == "export_trial_coupon":
        from .coupon_record import export
        return export(_required_text(request, "path"), _required_text(request, "destination"),
                      _required_value(request, "choices"), _required_text(request, "expected_revision"))
    if operation == "record_coupon_reading":
        from .coupon_record import measure
        return measure(_required_text(request, "path"), _required_text(request, "coupon_id"),
                       _required_text(request, "expected_archive_sha256"), _required_value(request, "reading"))
    if operation == "add_coupon_photo":
        from .coupon_photos import add
        return add(_required_text(request, "path"), _required_text(request, "coupon_id"),
                   _required_text(request, "expected_archive_sha256"), _required_text(request, "source"),
                   _required_value(request, "photo"))
    if operation == "withdraw_coupon_photo":
        from .coupon_photos import withdraw
        return withdraw(_required_text(request, "path"), _required_text(request, "photo_id"))
    if operation == "view_coupon_photos":
        from .coupon_photos import view
        return view(_required_text(request, "path"), _required_text(request, "coupon_id"), request.get("photo_id"))
    if operation == "describe_sheet_lot":
        from .sheet_lot import describe
        return describe(_required_text(request, "path"), request.get("coupon_id"))
    if operation == "record_supplier_quote":
        from .supplier_quotes import record
        return record(_required_text(request, "path"), request.get("coupon_id"),
                      _required_text(request, "expected_lot_sha256"), _required_value(request, "quote"))
    if operation == "supplier_questions":
        from .supplier_questions import describe
        return describe(_required_text(request, "path"))
    if operation == "workshop_delivery_summary":
        from .workshop_delivery import summary
        return summary(_required_text(request,'path'),_required_text(request,'export_id'),_required_text(request,'expected_archive_sha256'))
    if operation == "inspect_workshop_package":
        from .workshop_package import inspect

        return inspect(_required_text(request, "file"), request.get("expected_archive_sha256"))
    if operation == "export_cutting_package":
        from .cutting_package import export_package

        return export_package(
            _required_text(request, "path"),
            _required_text(request, "destination"),
            request.get("expected_revision"),
            request.get("quantity", 1),
            request.get("quantities"),
        )
    if operation in ("export_panel_dxf", "export_panel_svg"):
        from .panel_export import export_dxf, export_svg

        export = export_dxf if operation == "export_panel_dxf" else export_svg
        return export(
            _required_text(request, "path"),
            _required_value(request, "panel"),
            _required_text(request, "destination"),
            request.get("expected_revision"),
        )
    if operation in ("suggest_bridge", "suggest_bridges"):
        from .corrections import suggest_bridge

        return suggest_bridge(
            _required_text(request, "path"),
            _required_value(request, "panel"),
            center=request.get("center"),
            width_mm=request.get("width_mm"),
            expected_revision=request.get("expected_revision"),
            all_islands=operation == "suggest_bridges",
            preserved_zones=request.get("preserved_zones"),
        )
    if operation in ("load_workshop_profile", "save_workshop_profile"):
        from . import workshop_profile

        projects.load(_required_text(request, "path"))
        if operation == "load_workshop_profile":
            return workshop_profile.with_scope(request["path"], workshop_profile.load(request["path"]))
        result = workshop_profile.save(
            _required_text(request, "path"), _required_value(request, "expected"), _required_value(request, "profile")
        )
        result = workshop_profile.with_scope(request["path"], result)
        return {**result, "project_snapshot": projects.snapshot(_required_text(request, "path"))}
    if operation == "threshold_origins":
        from .threshold_origins import describe
        return describe(_required_text(request, "path"))
    if operation == "restore_workshop_rule":
        from .threshold_origins import restore
        return restore(_required_text(request, "path"), _required_text(request, "expected"),
                       _required_text(request, "rule"), _required_text(request, "history"))
    if operation in ("rename_variant_study", "variant_names_history", "duplicate_variant_study"):
        from . import variant_identity

        if operation == "duplicate_variant_study":
            return variant_identity.duplicate(_required_text(request, "path"), _required_value(request, "study"))
        return variant_identity.edit(
            _required_text(request, "path"),
            _required_value(request, "study"),
            _required_value(request, "expected_version"),
            names=request.get("names"),
            direction=request.get("direction") if operation == "variant_names_history" else None,
        )
    if operation in (
        "create_variant_study",
        "launch_variant_study",
        "resume_variant_study",
        "export_variant_study",
        "variant_comparison",
        "variant_view",
    ):
        from . import variant_study

        path = _required_text(request, "path")
        if operation == "create_variant_study":
            return variant_study.create_from_project(
                path,
                _required_value(request, "panel"),
                _required_text(request, "solver"),
                _required_text(request, "mode"),
                request.get("thicknesses"),
            )
        if operation == "launch_variant_study":
            return variant_study.launch_from_project(
                path, _required_value(request, "study"), lambda data: emit("progress", data)
            )
        if operation == "resume_variant_study":
            return variant_study.resume_from_project(
                path, _required_value(request, "study"), lambda data: emit("progress", data)
            )
        if operation == "export_variant_study":
            return variant_study.export_from_project(
                path,
                _required_value(request, "study"),
                _required_text(request, "destination"),
                request.get("contents", "light"),
                request.get("capture"),
            )
        if operation == "variant_view":
            return variant_study.variant_view(
                path, _required_value(request, "study"), _required_value(request, "index")
            )
        return variant_study.comparison_from_project(
            path,
            _required_value(request, "study"),
            _required_value(request, "index_a"),
            _required_value(request, "index_b"),
            request.get("with_views", True),
        )
    if operation == "measure_privacy":
        from . import privacy_record

        return privacy_record.measure(_required_text(request, "path"), _required_value(request, "need"))
    if operation == "compare_mechanical_solutions":
        from shapely import wkt

        from .mechanical_case import strict
        from .mechanical_comparison import compare_mechanical_solutions
        from .model import Settings

        path = _required_text(request, "path")
        panel_index = _required_value(request, "panel")
        if isinstance(panel_index, bool) or not isinstance(panel_index, int) or panel_index not in (1, 2, 3):
            raise InputError("Comparateur mécanique : numéro de panneau (1 à 3) requis.", code="schema")
        root, project = projects.load(path)
        revision, folder, report = projects.active(root, project)
        matching = [item for item in report["panels"] if item["index"] == panel_index]
        if not matching:
            raise InputError(f"Panneau {panel_index} introuvable dans la révision active.", code="schema")
        geometry = wkt.loads((folder / f"panel-{panel_index:02d}.wkt").read_text())
        settings = strict(Settings, project["settings"])
        snap = projects.snapshot(path)
        return compare_mechanical_solutions(
            geometry,
            settings,
            material=(project.get("mechanical") or {}).get("material"),
            site=project.get("site"),
            thicknesses_mm=request.get("thicknesses_mm"),
            stiffener_section=request.get("stiffener_section"),
            stiffener_profile=request.get("stiffener_profile"),
            benchmark_pressure_Pa=request.get("benchmark_pressure_Pa"),
            panel_index=panel_index,
            revision_id=revision["id"],
            runs=snap.get("runs"),
        )
    if operation == "prepare_ai_retouch_handoff":
        from . import ai_retouch

        return ai_retouch.prepare_ai_retouch_handoff(
            _required_text(request, "path"),
            _required_value(request, "panel"),
            _required_value(request, "zone_mm"),
            provider=request.get("provider", "chatgpt_image"),
            prompt=request.get("prompt", ""),
            preserved_zones=request.get("preserved_zones"),
            black_is_metal=request.get("black_is_metal", True),
        )
    if operation == "reinsert_ai_retouch":
        from . import ai_retouch

        return ai_retouch.propose_ai_retouch(
            _required_text(request, "path"),
            _required_value(request, "panel"),
            _required_text(request, "image_path"),
            _required_value(request, "zone_mm"),
            prompt=request.get("prompt", ""),
            provider=request.get("provider", "manual"),
            threshold=request.get("threshold"),
            black_is_metal=request.get("black_is_metal", True),
            preserved_zones=request.get("preserved_zones"),
            enforce_nominal_metal=request.get("enforce_nominal_metal", True),
            reject_if_aggravated=request.get("reject_if_aggravated", False),
        )
    if operation == "repair_finding":
        from . import finding_repair

        return finding_repair.repair_project(
            _required_text(request, "path"),
            _required_value(request, "panel"),
            _required_text(request, "code"),
            position_mm=request.get("position_mm"),
            preserved_zones=request.get("preserved_zones"),
        )
    if operation == "search_reinforcements":
        from . import reinforcement_search

        return reinforcement_search.search_project(
            _required_text(request, "path"),
            _required_value(request, "panel"),
            target_mm=request.get("target_mm"),
            max_rounds=request.get("max_rounds", 3),
            candidates_per_round=request.get("candidates_per_round", 6),
            screen_mesh_mm=request.get("screen_mesh_mm", 6.0),
            verify_mesh_mm=request.get("verify_mesh_mm", 3.0),
            confirm_mesh_mm=request.get("confirm_mesh_mm"),
            preserved_zones=request.get("preserved_zones"),
            max_added_mass_g=request.get("max_added_mass_g"),
            max_bridge_length_mm=request.get("max_bridge_length_mm"),
            solver=request.get("solver", "calculix"),
            repair_findings=request.get("repair_findings", True),
            emit=lambda data: emit("progress", data),
        )
    if operation == "propose_composition_variants":
        from . import composition_variants

        return composition_variants.propose_composition_variants(
            _required_text(request, "path"),
            _required_value(request, "panel"),
            family=request.get("family", "bamboo"),
            base_seed=request.get("base_seed", 1),
            dense_zones=request.get("dense_zones", "none"),
            opening_zone=request.get("opening_zone"),
            opening_mode=request.get("opening_mode", "leafless"),
            locked_zones=request.get("locked_zones"),
            preserved_zones=request.get("preserved_zones"),
            cane_count=request.get("cane_count", 4),
            border_mm=request.get("border_mm"),
            binding_heights_ratio=request.get("binding_heights_ratio"),
        )
    if operation == "derive_composition_variant":
        from . import composition_variants

        return composition_variants.derive_composition_variant(
            _required_text(request, "path"),
            _required_value(request, "panel"),
            action=_required_text(request, "action"),
            source_parameters=_required_value(request, "source_parameters"),
            partner_parameters=request.get("partner_parameters"),
            keep_band=request.get("keep_band", "bottom"),
            split_y_ratio=request.get("split_y_ratio", 0.5),
            rhythm_step=request.get("rhythm_step", 1),
            preserved_zones=request.get("preserved_zones"),
        )
    if operation == "save_composition_library_entry":
        from . import composition_library

        return composition_library.save_entry(
            _required_text(request, "path"),
            _required_value(request, "panel"),
            title=_required_text(request, "title"),
            parameters=_required_value(request, "parameters"),
            provenance=_required_value(request, "provenance"),
            library_dir=request.get("library_dir"),
        )
    if operation == "list_composition_library":
        from . import composition_library

        return composition_library.list_entries(library_dir=request.get("library_dir"))
    if operation == "create_project_from_composition":
        from . import composition_library

        return composition_library.create_independent_project(
            _required_text(request, "entry_id"),
            _required_text(request, "destination"),
            title=request.get("title"),
            thickness_mm=request.get("thickness_mm"),
            library_dir=request.get("library_dir"),
        )
    if operation in ("propose_correction", "preview_correction", "propose_junction_variants", "apply_correction", "undo", "redo"):
        from . import corrections

        if operation == "propose_correction":
            return corrections.propose(
                _required_text(request, "path"),
                _required_value(request, "panel"),
                _required_text(request, "correction"),
                _required_value(request, "parameters"),
                preserved_zones=request.get("preserved_zones"),
            )
        if operation == "preview_correction":
            return corrections.preview(
                _required_text(request, "path"),
                _required_value(request, "panel"),
                _required_text(request, "correction"),
                _required_value(request, "parameters"),
                preserved_zones=request.get("preserved_zones"),
            )
        if operation == "propose_junction_variants":
            return corrections.propose_junction_variants(
                _required_text(request, "path"),
                _required_value(request, "panel"),
                _required_value(request, "zone_mm"),
                fill_mm=request.get("fill_mm"),
                radii_mm=request.get("radii_mm", (3.0, 4.5, 6.0)),
                preserved_zones=request.get("preserved_zones"),
                reject_if_aggravated=bool(request.get("reject_if_aggravated", False)),
            )
        if operation == "apply_correction":
            return corrections.apply(
                _required_text(request, "path"),
                _required_text(request, "proposal"),
                preserved_zones=request.get("preserved_zones"),
            )
        return corrections.history(
            _required_text(request, "path"),
            -1 if operation == "undo" else 1,
            panel=request.get("panel"),
            preserved_zones=request.get("preserved_zones"),
        )
    if operation in (
        "adopt_recipe",
        "recover_recipe",
        "evaluate_recipe",
        "add_recipe_step",
        "update_recipe_step",
        "duplicate_recipe_step",
        "preview_recipe_step",
        "designate_output",
        "undo_recipe",
        "apply_recipe",
    ):
        from . import recipe

        path = _required_text(request, "path")
        if operation == "evaluate_recipe":
            root, project = projects.load(path)
            recipe.evaluate(root, project.get("recipe_id"))
            return projects.snapshot(root)
        if operation == "recover_recipe":
            return recipe.recover(path)
        if operation == "adopt_recipe":
            return recipe.adopt(path)
        if operation == "add_recipe_step":
            return recipe.add_step(
                path,
                _required_text(request, "correction"),
                _required_value(request, "panel"),
                _required_value(request, "parameters"),
                request.get("after"),
            )
        if operation == "update_recipe_step":
            return recipe.update_step(
                path, _required_text(request, "step"), request.get("parameters"), request.get("enabled")
            )
        if operation == "duplicate_recipe_step":
            return recipe.duplicate_step(path, _required_text(request, "step"))
        if operation == "preview_recipe_step":
            return recipe.select_preview(path, _required_text(request, "step"))
        if operation == "designate_output":
            return recipe.designate_output(path, _required_text(request, "step"))
        if operation == "undo_recipe":
            return recipe.undo(path, _required_value(request, "direction"))
        return recipe.apply_output(path, panel=request.get("panel"), preserved_zones=request.get("preserved_zones"))
    raise InputError("Commande worker inconnue", code="schema")


def _operation(request):
    value = request.get("operation") if isinstance(request, dict) else None
    return value if isinstance(value, str) else None


def _report_error(exc, request, *, internal=False):
    # Trace locations only: exception messages, source lines and locals can contain
    # request data or secrets. They are never copied into the debug trace.
    message = "Erreur interne du worker. Consultez le journal de débogage puis réessayez." if internal else str(exc)
    payload = {"message": message, "operation": _operation(request)}
    code = "internal" if internal else getattr(exc, "code", None)
    if not code and isinstance(exc, FileNotFoundError):
        code = "file_missing"
    if not code and isinstance(exc, PermissionError):
        code = "permission_denied"
    if not code and isinstance(exc, json.JSONDecodeError):
        code = "schema"
    if code:
        payload["code"] = code
    print("Worker error: " + ("internal" if internal else code or "input"), file=sys.stderr, flush=True)
    if os.environ.get("ACIER_CORTEN_DEBUG", "").lower() not in ("", "0", "false"):
        print(f"Worker traceback ({type(exc).__name__}, messages and locals omitted):", file=sys.stderr)
        for frame in traceback.extract_tb(exc.__traceback__):
            print(f"  {os.path.basename(frame.filename)}:{frame.lineno} in {frame.name}", file=sys.stderr)
    emit("error", payload)
    return 2


# Modules most requests need. A worker prepared ahead of time by the native shell
# imports them while it waits for its single request, so the action does not pay
# for them. The request itself, its isolation and its process stay unchanged.
PRELOADED = ("worker_execution", "worker_commands", "geometry", "flatness", "svg", "view3d",
             "cutting_workflow", "review_context", "motif_catalog")
# Loaded on use by svg.py and dxf.py: last, because reading a project needs neither.
PRELOADED_LIBRARIES = ("svgpathtools", "ezdxf.path")


def _request_waiting():
    import select

    try:
        return bool(select.select([sys.stdin], [], [], 0)[0])
    except (OSError, ValueError):
        return False


def preload():
    import importlib

    for name in (*(f"{__package__}.{name}" for name in PRELOADED), *PRELOADED_LIBRARIES):
        # A request that is already there loads what it needs itself, and only that.
        if _request_waiting():
            return
        try:
            importlib.import_module(name)
        except Exception:
            # The same import fails again inside the request, where it is reported.
            pass


MAX_REQUEST_BYTES = 2 * 1024 * 1024


def main():
    request = {}
    preloaded = os.environ.get("ACIER_CORTEN_PRELOAD") == "1"
    if preloaded:
        preload()
    from . import worker_trace

    tracing = worker_trace.is_enabled()
    t0 = time.perf_counter() if tracing else 0.0
    read_ms = decode_ms = execute_ms = serialize_ms = 0.0
    payload_bytes = response_bytes = 0
    identifier = None
    try:
        t_read = time.perf_counter() if tracing else 0.0
        line = sys.stdin.readline(MAX_REQUEST_BYTES + 1)
        payload_bytes = len(line.encode("utf-8"))
        if tracing:
            read_ms = (time.perf_counter() - t_read) * 1000.0
        if payload_bytes > MAX_REQUEST_BYTES:
            raise InputError("Requête trop volumineuse (2 Mio maximum).", code="schema")
        t_dec = time.perf_counter() if tracing else 0.0
        request = json.loads(line)
        if not isinstance(request, dict):
            raise InputError("Requête JSON objet requise", code="schema")
        from .worker_execution import unwrap
        from .worker_commands import run

        native_input = request
        request, identifier = unwrap(native_input)
        expected = native_input.get("expected_context") if identifier is not None else None
        if tracing:
            decode_ms = (time.perf_counter() - t_dec) * 1000.0
        t_exec = time.perf_counter() if tracing else 0.0
        result = run(request, identifier, expected, dispatch, progress=lambda data: emit("progress", data))
        if tracing:
            execute_ms = (time.perf_counter() - t_exec) * 1000.0
        t_ser = time.perf_counter() if tracing else 0.0
        response_bytes = emit("result", result)
        if tracing:
            serialize_ms = (time.perf_counter() - t_ser) * 1000.0
            worker_trace.record(
                action_id=identifier,
                operation=_operation(request),
                outcome="ok",
                phases_ms={
                    "read_ms": read_ms,
                    "decode_ms": decode_ms,
                    "execute_ms": execute_ms,
                    "serialize_ms": serialize_ms,
                    "total_ms": (time.perf_counter() - t0) * 1000.0,
                },
                payload_bytes=payload_bytes,
                response_bytes=response_bytes,
                preloaded=preloaded,
            )
        return 0
    except KeyboardInterrupt:
        print("Worker error: Opération annulée", file=sys.stderr, flush=True)
        response_bytes = emit("error", {"message": "Opération annulée", "code": "cancelled", "operation": _operation(request)})
        if tracing:
            worker_trace.record(
                action_id=identifier,
                operation=_operation(request),
                outcome="cancelled",
                error_code="cancelled",
                phases_ms={
                    "read_ms": read_ms,
                    "decode_ms": decode_ms,
                    "execute_ms": (time.perf_counter() - t0) * 1000.0 - read_ms - decode_ms,
                    "serialize_ms": serialize_ms,
                    "total_ms": (time.perf_counter() - t0) * 1000.0,
                },
                payload_bytes=payload_bytes,
                response_bytes=response_bytes,
                preloaded=preloaded,
            )
        return 130
    except (ValueError, OSError) as exc:
        code = getattr(exc, "code", None)
        rc = _report_error(exc, request)
        if tracing:
            worker_trace.record(
                action_id=identifier,
                operation=_operation(request),
                outcome="error",
                error_code=code or "input",
                phases_ms={
                    "read_ms": read_ms,
                    "decode_ms": decode_ms,
                    "execute_ms": execute_ms,
                    "serialize_ms": serialize_ms,
                    "total_ms": (time.perf_counter() - t0) * 1000.0,
                },
                payload_bytes=payload_bytes,
                response_bytes=response_bytes,
                preloaded=preloaded,
            )
        return rc
    except Exception as exc:
        rc = _report_error(exc, request, internal=True)
        if tracing:
            worker_trace.record(
                action_id=identifier,
                operation=_operation(request),
                outcome="error",
                error_code="internal",
                phases_ms={
                    "read_ms": read_ms,
                    "decode_ms": decode_ms,
                    "execute_ms": execute_ms,
                    "serialize_ms": serialize_ms,
                    "total_ms": (time.perf_counter() - t0) * 1000.0,
                },
                payload_bytes=payload_bytes,
                response_bytes=response_bytes,
                preloaded=preloaded,
            )
        return rc


if __name__ == "__main__":
    raise SystemExit(main())
