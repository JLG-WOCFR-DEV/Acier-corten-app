import { calculationStages } from '../../calculationProgress.ts';
import {
  WorkshopPreparation,
  FrozenPiecesInspection,
  FrozenCuttingPlan,
  WorkshopPackageInspection,
} from './frozenPieces.ts';
import { WorkshopExports } from './workshopExports.ts';
import { LaserInspection, MetalWidthMap } from './laserZones.ts';
import { ThresholdOrigins } from './thresholdOrigins.ts';
import { SheetLot, quoteRecordFields } from './sheetLot.ts';
import {
  CouponPhotos,
  CouponProfileProposal,
  TrialCoupon,
  couponExportFields,
  couponProfileApplyFields,
  couponReadingFields,
} from './trialCoupon.ts';
import { SupplierQuestions, WorkshopDeliverySummary } from './workshopDelivery.ts';
import { DossierReview } from './dossierReview.ts';
import { ReviewHistory } from './reviewPeople.ts';
import { Schema } from 'effect';
import { ImageReadings, ImportPreview } from './importPreview.ts';
import { MotifGaps } from './framing.ts';
import { ImportCandidate } from './importCandidate.ts';
import {
  execution,
  finite,
  integer,
  natural,
  nonnegative,
  nullable,
  numerical,
  optional,
  panel,
  positive,
  record,
  sha256,
  solver,
  text,
} from './primitives.ts';
import {
  AiRetouchHandoff,
  CompositionLibrary,
  CompositionLibraryEntry,
  CompositionVariantDerivation,
  CompositionVariants,
  CorrectionPreview,
  CorrectionProposal,
  SearchProposal,
  CuttingResume,
  Finding,
  geometryStatus,
  JunctionVariants,
  manufacturingStatus,
  FormatPreview,
  PrivacyMeasurement,
  PrivacyVariants,
  Roundtrip,
  SearchPreview,
  SvgCheck,
} from './geometry.ts';
import {
  CaseSummary,
  MechanicalSolutionsComparison,
  qualification,
  ResultMetrics,
  StabilityCycle,
  StabilityModes,
  View3D,
  VariantView,
} from './mechanics.ts';
import {
  DraftList,
  ProjectDrawing,
  ProjectSnapshot,
  VariantComparison,
  JournalRecovery,
  CreationRecovery,
  CreationReceiptRepair,
} from './project.ts';
import { WorkshopResponse, workshopResponseFields } from './workshop.ts';
import { ReviewEpochs } from './reviewJournal.ts';
import { CuttingReview } from './cuttingReview.ts';
import { DossierInputState, dossierInputFields } from './dossierInputs.ts';
import type { WorkerOperation } from './requests.ts';

const probe = record({ available: Schema.Boolean, detail: Schema.String });
const solverProbe = record({
  image: text,
  available: Schema.Boolean,
  detail: Schema.String,
  reason: Schema.Literals(['docker_unavailable', 'image_missing', 'available', 'native_linux_x86_required']),
});
export const Diagnosis = record({
  schema_version: Schema.Literal(1),
  python: record({ version: text, executable: text, supported: Schema.Boolean }),
  host: record({ system: text, architecture: text }),
  worker_runtime: record({
    version: nullable(Schema.String),
    package: text,
    environment: text,
    executable: text,
    state: Schema.Literals(['unversioned', 'unverified', 'verified', 'invalid']),
    release_id: nullable(Schema.String),
  }),
  gmsh: probe,
  docker: probe,
  solvers: record({ aster: solverProbe, calculix: solverProbe }),
  ready_for_geometry: Schema.Boolean,
  ready_for_meshing: Schema.Boolean,
  qualification_status: qualification,
});
const motif = record({
  id: text,
  version: integer,
  title: text,
  summary: text,
  category: Schema.Literals(['decorative', 'technical']),
  collection: optional(Schema.Literals(['atelier', 'examples'])),
  family: Schema.Literals(['botanical', 'geometric', 'linear', 'triptych', 'reference']),
  polarity: Schema.Literal('filled_is_metal'),
  expectedGeometry: Schema.Literals(['not_checked', 'checked_in_supported_scope', 'review_required', 'rejected']),
  panels: panel,
  panelWidthMm: positive,
  panelHeightMm: positive,
  source: text,
  thumbnail: text,
  sourceSha256: sha256,
  thumbnailSha256: sha256,
  provenance: record({ kind: text, reference: text }),
});
export const MotifCatalog = record({
  schemaVersion: Schema.Literal(1),
  kind: Schema.Literal('AcierCortenMotifCatalog'),
  entries: Schema.Array(motif).check(
    Schema.isMinLength(1),
    Schema.makeFilter((rows) => new Set(rows.map((row) => row.id)).size === rows.length),
  ),
});
const choiceFields = {
  id: text,
  panel,
  revision: text,
  solver,
  study: Schema.Boolean,
  created_utc: text,
  execution_status: optional(execution),
  numerical_status: optional(numerical),
  qualification_status: optional(qualification),
};
export const ResultChoice = Schema.Union([
  record({
    ...choiceFields,
    usable: Schema.Literal(false),
    reason: text,
    metrics: Schema.Null,
    signature: Schema.Null,
  }),
  record({
    ...choiceFields,
    usable: Schema.Literal(true),
    reason: Schema.Null,
    metrics: ResultMetrics,
    signature: sha256,
    case: CaseSummary,
    thickness_mm: positive,
    stress_method: nullable(Schema.String),
    current: Schema.Boolean,
  }),
]);
const ComparisonProject = record({
  path: text,
  name: text,
  runs: Schema.Array(ResultChoice),
  geometry: optional(
    record({
      panels: Schema.Array(
        record({ panel, svg: text, mass_kg: nonnegative, occlusion_percent: finite, codes: Schema.Array(text) }),
      ),
      revision: optional(text),
      reason: optional(text),
    }),
  ),
});
const ProjectChoices = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ProjectResultChoices'),
  projects: Schema.Tuple([ComparisonProject, ComparisonProject]),
});
const cuttingSide = record({
  path: text,
  name: text,
  panel,
  revision: text,
  panel_width_mm: positive,
  panel_height_mm: positive,
  thickness_mm: positive,
  density_kg_m3: positive,
  mass_kg: nonnegative,
  occlusion_percent: finite,
  cut_length_mm: nonnegative,
  closed_cut_contours: natural,
  cutting_findings: natural,
  svg: text,
});
const CuttingComparison = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('CuttingComparison'),
  sides: Schema.Tuple([cuttingSide, cuttingSide]),
  limits: Schema.Array(
    record({
      key: Schema.Literals(['bridges', 'holes', 'borders', 'long_bridges']),
      a: nullable(finite),
      b: nullable(finite),
    }),
  ),
  same_rules: Schema.Boolean,
  difference: nullable(
    record({
      added_svg: Schema.String,
      removed_svg: Schema.String,
      added_metal_mm2: nonnegative,
      removed_metal_mm2: nonnegative,
    }),
  ),
});
const ProjectComparison = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ProjectResultComparison'),
  results: Schema.Tuple([ResultChoice, ResultChoice]),
  compatible: Schema.Boolean,
  differences: Schema.Array(Schema.String),
  conflicts: optional(Schema.Array(record({ key: text, a: Schema.Json, b: Schema.Json }))),
  normal_peak_delta_mm: optional(nullable(finite)),
  delta_b_minus_a: nullable(
    record({
      mass_kg: finite,
      max_displacement_mm: finite,
      min_uz_mm: finite,
      max_uz_mm: finite,
      max_von_mises_MPa: finite,
      weight_N: finite,
    }),
  ),
  views: nullable(Schema.Tuple([View3D, View3D])),
  view_reasons: Schema.Array(Schema.String),
  shared_stress_max_MPa: nullable(nonnegative),
  qualification_status: qualification,
  policy: Schema.String,
});
const backupFields = {
  verified: Schema.Literal(true),
  files: natural,
  bytes: natural,
  creator: nullable(Schema.Json),
  created_utc: nullable(Schema.String),
  scope: Schema.String,
  archive: text,
  sha256,
};
const panelExportFields = {
  file: text,
  sha256,
  revision: text,
  panel,
  geometry_status: geometryStatus,
  findings: Schema.Array(Finding),
  manufacturing_status: manufacturingStatus,
};
const PanelDxfExport = record({ ...panelExportFields, format: Schema.Literal('dxf'), dxf_roundtrip: Roundtrip });
const PanelSvgExport = record({ ...panelExportFields, format: Schema.Literal('svg'), svg_roundtrip: Roundtrip });
const PanelStepExport = record({
  ...panelExportFields,
  format: Schema.Literal('step'),
  step_roundtrip: Roundtrip,
  purpose: Schema.Literal('assembly_reference_not_for_cutting'),
  solid: record({
    solids: natural,
    faces: natural,
    loose_shapes: natural,
    back_faces: natural,
    section_area_mm2: positive,
    volume_mm3: positive,
    thickness_mm: positive,
    expected_thickness_mm: positive,
    gmsh_version: text,
  }),
});
const SaveDraft = Schema.Union([
  record({ saved: Schema.Literal(true), sequence: integer, saved_utc: text }),
  record({ saved: Schema.Literal(false), sequence: integer, reason: Schema.Literal('older_or_duplicate') }),
]);

// A response is decoded against its originating operation, never merely as an
// arbitrary JSON object. Shared snapshot operations still have explicit entries.
export const ResponseContracts = {
  update_review_people: ProjectSnapshot,
  inspect_review_history: ReviewHistory,
  second_review: ProjectSnapshot,
  revoke_review: ProjectSnapshot,
  inspect_dossier_review: Schema.Struct({ review: DossierReview }),
  save_dossier_choices: ProjectSnapshot,
  examine_dossier_item: ProjectSnapshot,
  accept_dossier_review: ProjectSnapshot,
  load_dossier_inputs: DossierInputState,
  save_dossier_inputs: record({ ...dossierInputFields, project_snapshot: ProjectSnapshot }).check(
    Schema.makeFilter((value) => {
      const snapshot = value.project_snapshot.dossier_inputs;
      return (
        !!snapshot &&
        snapshot.etag === value.etag &&
        snapshot.quantity_state === value.quantity_state &&
        JSON.stringify(snapshot.inputs) === JSON.stringify(value.inputs)
      );
    }),
  ),
  inspect_cutting_review: Schema.Struct({ review: CuttingReview }),
  examine_cutting_item: ProjectSnapshot,
  accept_cutting_review: ProjectSnapshot,
  doctor: Diagnosis,
  list_drafts: DraftList,
  project_drawing: ProjectDrawing,
  motif_catalog: MotifCatalog,
  generate_local_svg: Schema.Struct({
    failure: nullable(text),
    candidates: Schema.Array(
      Schema.Struct({
        variant: integer,
        attempt: integer,
        model: text,
        raw: Schema.String,
        model_output: optional(Schema.String),
        seconds: nonnegative,
        reason: Schema.String,
        check: nullable(SvgCheck),
      }),
    ).check(Schema.isMaxLength(4)),
  }),
  check_generated_svg: SvgCheck,
  create_generated_svg_draft: ProjectSnapshot,
  resume_cutting_workflow: CuttingResume,
  export_project_comparison: record({
    package: text,
    report_path: text,
    inspection: record({
      status: Schema.Literal('verified'),
      kind: Schema.Literal('ProjectComparisonPackage'),
      compatible: Schema.Boolean,
      calculations: Schema.Literal(2),
      files: natural,
      qualification_status: qualification,
      purpose: Schema.Literal('review_only_not_approved_for_manufacturing'),
    }),
  }),
  project_result_choices: ProjectChoices,
  compare_project_results: ProjectComparison,
  compare_cuttings: CuttingComparison,
  duplicate_project: ProjectSnapshot,
  preview_format: FormatPreview,
  propose_privacy_variants: PrivacyVariants,
  apply_privacy_variant: ProjectSnapshot,
  backup_project: record(backupFields),
  restore_project: record({
    ...backupFields,
    directory: text,
    message: text,
    preserved_directory: text,
    review_status: Schema.Literal('revalidation_required'),
    review_epochs: ReviewEpochs,
  }),
  inspect_project_creation: record({
    path: text,
    creation: nullable(CreationRecovery),
  }),
  inspect_project_creation_repair: record({ path: text, repair: nullable(CreationReceiptRepair) }),
  resolve_project_creation_repair: Schema.Union([
    ProjectSnapshot,
    record({ path: text, state: Schema.Literal('quarantined') }),
  ]),
  resolve_project_creation: Schema.Union([ProjectSnapshot, record({ path: text, state: Schema.Literal('abandoned') })]),
  create_motif_draft: ProjectSnapshot,
  new_project_from_motif: ProjectSnapshot,
  new_project: ProjectSnapshot,
  new_project_from_trial: ProjectSnapshot,
  new_project_from_preset: ProjectSnapshot,
  open_project: ProjectSnapshot,
  recover_project: ProjectSnapshot,
  repair_journal: ProjectSnapshot,
  inspect_journal_recovery: record({ path: text, recovery: nullable(JournalRecovery) }),
  resume_pending_project: ProjectSnapshot,
  resolve_command: ProjectSnapshot,
  save_settings_draft: SaveDraft,
  dismiss_settings_draft: record({ dismissed: text }),
  stability_cycle: StabilityCycle,
  stability_modes: StabilityModes,
  view_3d: View3D,
  configure: ProjectSnapshot,
  set_import_framing: ProjectSnapshot,
  straighten_photo: ProjectSnapshot,
  motif_gaps: MotifGaps,
  analyze: ProjectSnapshot,
  prepare_import_candidate: ImportCandidate,
  apply_import_candidate: ProjectSnapshot,
  calculate: ProjectSnapshot,
  inspect_workshop_preparation: WorkshopPreparation,
  freeze_workshop_pieces: ProjectSnapshot,
  inspect_frozen_pieces: FrozenPiecesInspection,
  export_frozen_plan: FrozenCuttingPlan,
  export_frozen_package: WorkshopPackageInspection,
  inspect_workshop_package: WorkshopPackageInspection,
  prepare_workshop_export: ProjectSnapshot,
  publish_workshop_export: ProjectSnapshot,
  cancel_workshop_export: ProjectSnapshot,
  inspect_workshop_exports: WorkshopExports,
  declare_workshop_sent: ProjectSnapshot,
  record_supplier_response: ProjectSnapshot,
  inspect_laser_zones: LaserInspection,
  inspect_metal_width_map: MetalWidthMap,
  threshold_origins: ThresholdOrigins,
  restore_workshop_rule: ProjectSnapshot,
  supplier_questions: SupplierQuestions,
  describe_sheet_lot: SheetLot,
  record_supplier_quote: record({ ...quoteRecordFields, project_snapshot: ProjectSnapshot }),
  prepare_trial_coupon: TrialCoupon,
  export_trial_coupon: record({ ...couponExportFields, project_snapshot: ProjectSnapshot }),
  record_coupon_reading: record({ ...couponReadingFields, project_snapshot: ProjectSnapshot }),
  propose_coupon_profile_update: CouponProfileProposal,
  apply_coupon_profile_update: record({ ...couponProfileApplyFields, project_snapshot: ProjectSnapshot }),
  add_coupon_photo: record({ photo_id: text, project_snapshot: ProjectSnapshot }),
  withdraw_coupon_photo: record({ photo_id: text, project_snapshot: ProjectSnapshot }),
  view_coupon_photos: CouponPhotos,
  workshop_delivery_summary: WorkshopDeliverySummary,
  resume_workshop_export: ProjectSnapshot,
  export_review: record({ directory: text, index: text, files: natural, purpose: Schema.Literal('dossier de revue') }),
  export_cutting_package: record({
    file: text,
    revision: text,
    sha256,
    panels: integer,
    quantity_per_panel: nullable(integer),
    quantities_by_panel: optional(Schema.Array(integer)),
    archive_verified: Schema.Literal(true),
  }).check(
    Schema.makeFilter((value) => {
      const quantities = value.quantities_by_panel;
      if (!quantities) return value.quantity_per_panel !== null;
      return (
        quantities.length === value.panels &&
        quantities.length >= 1 &&
        quantities.length <= 3 &&
        quantities.every((q) => q <= 10000) &&
        value.quantity_per_panel === (new Set(quantities).size === 1 ? quantities[0] : null)
      );
    }),
  ),
  export_panel_dxf: PanelDxfExport,
  export_panel_svg: PanelSvgExport,
  export_panel_step: PanelStepExport,
  suggest_bridge: CorrectionProposal,
  suggest_bridges: CorrectionProposal,
  load_workshop_profile: WorkshopResponse,
  save_workshop_profile: record({
    ...workshopResponseFields,
    downgraded_stock_references: optional(Schema.Array(text)),
    project_snapshot: ProjectSnapshot,
  }),
  apply_supplier_rules: record({
    ...workshopResponseFields,
    downgraded_stock_references: optional(Schema.Array(text)),
    project_snapshot: ProjectSnapshot,
  }),
  rename_variant_study: ProjectSnapshot,
  variant_names_history: ProjectSnapshot,
  duplicate_variant_study: ProjectSnapshot,
  create_variant_study: ProjectSnapshot,
  launch_variant_study: ProjectSnapshot,
  resume_variant_study: ProjectSnapshot,
  export_variant_study: record({
    directory: text,
    files: Schema.Array(text),
    contents: Schema.Literals(['light', 'complete']),
    batch_complete: Schema.Boolean,
    qualification_status: qualification,
  }),
  variant_view: VariantView,
  variant_comparison: VariantComparison,
  propose_correction: CorrectionProposal,
  preview_correction: CorrectionPreview,
  measure_privacy: record({
    schema_version: Schema.Literal(2),
    purpose: Schema.Literal('geometric_privacy_sightlines'),
    measurement: PrivacyMeasurement,
    recorded_revision: text,
    project_snapshot: ProjectSnapshot,
  }),
  compare_mechanical_solutions: MechanicalSolutionsComparison,
  propose_composition_variants: CompositionVariants,
  derive_composition_variant: CompositionVariantDerivation,
  save_composition_library_entry: CompositionLibraryEntry,
  list_composition_library: CompositionLibrary,
  create_project_from_composition: ProjectSnapshot,
  propose_junction_variants: JunctionVariants,
  prepare_ai_retouch_handoff: AiRetouchHandoff,
  reinsert_ai_retouch: CorrectionProposal,
  repair_finding: CorrectionProposal,
  search_reinforcements: SearchProposal,
  suggest_readings: ImageReadings,
  preview_import: ImportPreview,
  apply_correction: ProjectSnapshot,
  undo: ProjectSnapshot,
  redo: ProjectSnapshot,
  adopt_recipe: ProjectSnapshot,
  recover_recipe: ProjectSnapshot,
  evaluate_recipe: ProjectSnapshot,
  add_recipe_step: ProjectSnapshot,
  update_recipe_step: ProjectSnapshot,
  duplicate_recipe_step: ProjectSnapshot,
  preview_recipe_step: record({
    purpose: Schema.Literal('recipe_preview_not_exported'),
    step_id: text,
    output_step_id: text,
    preview_svg: text,
    changed_output: Schema.Literal(false),
  }),
  designate_output: ProjectSnapshot,
  undo_recipe: ProjectSnapshot,
  apply_recipe: ProjectSnapshot,
} satisfies Record<WorkerOperation, Schema.Top>;

export const WorkerProgress = Schema.Union([
  record({
    stage: Schema.Literals(['calculation', ...calculationStages]),
    message: text,
  }),
  record({
    stage: Schema.Literal('study-level'),
    message: text,
    level: integer,
    levels_authorized: Schema.Literals([3, 4]),
  }),
  record({
    stage: Schema.Literal('variant'),
    message: text,
    variant_index: integer,
    variant_count: integer,
    level: nullable(integer),
  }),
  record({
    stage: Schema.Literal('search_reinforcements'),
    message: text,
    search_preview: optional(nullable(SearchPreview)),
  }),
  record({
    stage: Schema.Literals(
      (Object.keys(ResponseContracts) as WorkerOperation[]).filter((name) => name !== 'search_reinforcements'),
    ),
    message: text,
  }),
]);
