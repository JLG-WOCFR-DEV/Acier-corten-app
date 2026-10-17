#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
lint_python="${ACIER_CORTEN_BASE_PYTHON:-$project_dir/.venv/bin/python}"
cd "$project_dir"
# Progressive scope: worker transport, source lineage and their contract tests. Expand this
# list after reviewing legacy lint inventory; never silently rewrite solvers.
exec "$lint_python" -m ruff check src/oxypanel/desktop_worker.py tests/test_worker_errors.py tests/test_desktop_debug.py \
    src/oxypanel/source_import.py tests/test_source_import.py desktop/tests/sourceImport.fixture.py \
    src/oxypanel/raster.py tests/test_raster_adapter.py \
    src/oxypanel/import_framing.py tests/test_import_framing.py desktop/tests/importFraming.fixture.py desktop/tests/pairedViews.fixture.py \
    src/oxypanel/raster_cleanup.py tests/test_raster_cleanup.py desktop/tests/rasterCleanup.fixture.py \
    src/oxypanel/import_preview.py tests/test_import_preview.py desktop/tests/importPreview.fixture.py \
    src/oxypanel/import_candidates.py src/oxypanel/svg_normalization.py tests/test_import_candidates.py tests/test_svg_normalization.py desktop/tests/importCandidate.fixture.py desktop/tests/importInspector.fixture.py scripts/benchmark_import_inspector.py \
    src/oxypanel/review_context.py tests/test_review_context.py desktop/tests/reviewContext.fixture.py \
    src/oxypanel/review_journal.py tests/test_review_journal.py tests/test_journal_producers.py tests/test_journal_recipes.py src/oxypanel/worker_execution.py tests/test_worker_execution.py src/oxypanel/worker_commands.py tests/test_worker_commands.py src/oxypanel/journal_recovery.py tests/test_journal_recovery.py src/oxypanel/project_creation.py tests/test_project_creation.py src/oxypanel/drafts.py src/oxypanel/project_variants.py tests/test_managed_creation.py \
    src/oxypanel/review_auxiliary.py tests/test_review_auxiliary.py src/oxypanel/settings_drafts.py src/oxypanel/variant_identity.py \
    src/oxypanel/variant_study.py tests/test_journal_studies.py \
    src/oxypanel/creation_receipt_recovery.py tests/test_creation_receipt_recovery.py src/oxypanel/mechanical_case.py \
    src/oxypanel/project_artifacts.py tests/test_project_artifacts.py src/oxypanel/cutting_review.py tests/test_cutting_review.py src/oxypanel/dossier_inputs.py tests/test_dossier_inputs.py desktop/tests/dossierQuantities.fixture.py src/oxypanel/workshop_profile.py tests/test_workshop_numeric.py desktop/tests/dossierBending.fixture.py \
    src/oxypanel/dossier_choices.py src/oxypanel/dossier_checklist.py src/oxypanel/dossier_review.py tests/test_dossier_review.py desktop/tests/dossierReview.fixture.py \
    src/oxypanel/review_people.py src/oxypanel/review_actions.py tests/test_review_people.py desktop/tests/reviewPeople.fixture.py \
    src/oxypanel/review_diagnostics.py tests/test_review_states.py desktop/tests/reviewStates.fixture.py \
    src/oxypanel/frozen_pieces.py tests/test_frozen_pieces.py desktop/tests/frozenPieces.fixture.py \
    src/oxypanel/cutting_plan.py tests/test_cutting_plan.py desktop/tests/cuttingPlan.fixture.py \
    src/oxypanel/workshop_package.py tests/test_workshop_package.py desktop/tests/workshopPackage.fixture.py \
    src/oxypanel/workshop_exports.py tests/test_workshop_exports.py desktop/tests/workshopExports.fixture.py \
    scripts/registry_status.py tests/test_registry_status.py \
    src/oxypanel/workshop_delivery.py tests/test_workshop_delivery.py desktop/tests/workshopDelivery.fixture.py \
    src/oxypanel/flatness.py tests/test_flatness.py tests/test_svg_design_exports.py tests/test_worker_preload.py src/oxypanel/dxf.py tests/test_dxf_export.py
