import { FrozenPiecesReferences } from './frozenPieces.ts';
import { WorkshopExportRecords, WorkshopExports } from './workshopExports.ts';
import {
  TransmissionDeclarations,
  WorkshopDelivery,
  SupplierResponseRecords,
  SupplierResponses,
} from './workshopDelivery.ts';
import { Schema } from 'effect';
import { ReviewPeople, ReviewPeopleState, ReviewAction } from './reviewPeople.ts';
import {
  EditingValues,
  finite,
  integer,
  LoadsInput,
  MaterialInput,
  MechanicalInput,
  Site,
  natural,
  nonnegative,
  nullable,
  optional,
  panel,
  positive,
  Raster,
  record,
  SettingsInput,
  sha256,
  solver,
  support,
  text,
  numerical,
} from './primitives.ts';
import {
  AiRetouchArchiveCheck,
  Bridge,
  CompositionParameters,
  PanelReport,
  PatternParameters,
  RemoveHole,
  Thicken,
} from './geometry.ts';
import { HistoryRecord, qualification, Run, VariantView, yieldStatus } from './mechanics.ts';
import { ImportOrigin, SourceImportSnapshot, SourceMetadata } from './sourceImport.ts';
import { ImportFraming, Straightening } from './framing.ts';
import { ReviewJournalBinding } from './reviewJournal.ts';
import { CuttingReview, CuttingReviewRecord } from './cuttingReview.ts';
import { DossierInputs, DossierInputState } from './dossierInputs.ts';
import { DossierChoices, DossierChoicesState, DossierReview, DossierReviewRecord } from './dossierReview.ts';

const stepFields = {
  id: text,
  version: Schema.Literal(1),
  units: Schema.Literal('mm'),
  enabled: Schema.Boolean,
  depends_on: Schema.Array(text),
  status: Schema.Literals(['pending', 'ok', 'disabled', 'blocked', 'failed']),
  reason: nullable(Schema.String),
  input_sha256: nullable(sha256),
  output_sha256: nullable(sha256),
  report: nullable(Schema.JsonObject),
};
export const RecipeStep = Schema.Union([
  record({ ...stepFields, type: Schema.Literal('import'), panel: Schema.Null, parameters: Schema.JsonObject }),
  record({ ...stepFields, type: Schema.Literal('bridge'), panel, parameters: Bridge }),
  record({ ...stepFields, type: Schema.Literal('thicken'), panel, parameters: Thicken }),
  record({ ...stepFields, type: Schema.Literal('remove_hole'), panel, parameters: RemoveHole }),
  record({ ...stepFields, type: Schema.Literal('pattern'), panel, parameters: PatternParameters }),
  record({ ...stepFields, type: Schema.Literal('composition'), panel, parameters: CompositionParameters }),
]);
export const Recipe = Schema.Union([
  record({ id: text, status: Schema.Literals(['missing', 'future', 'unreadable']), reason: text }),
  record({
    schema_version: Schema.Literal(1),
    kind: Schema.Literal('PanelRecipe'),
    id: text,
    output_step_id: text,
    output_ready: Schema.Boolean,
    output_sha256: nullable(sha256),
    output_reason: nullable(Schema.String),
    source_sha256: sha256,
    history_cursor: finite.check(Schema.isInt(), Schema.isGreaterThanOrEqualTo(-1)),
    history_length: natural,
    steps: Schema.Array(RecipeStep).check(Schema.isMinLength(1)),
    limit: Schema.String,
    recovery: optional(Schema.String),
  }),
]);
export const variantExecution = Schema.Literals([
  'created',
  'running',
  'completed',
  'partial',
  'failed',
  'cancelled',
  'interrupted',
  'unreadable',
]);
export const VariantRow = record({
  index: integer,
  thickness_mm: positive,
  status: Schema.Literals([
    'pending',
    'running',
    'completed',
    'failed',
    'cancelled',
    'interrupted',
    'not_started',
    'timed_out',
  ]),
  reason: nullable(Schema.String),
  attempts: natural,
  active_attempt: nullable(integer),
  result_sha256: nullable(sha256),
  mass_kg: nullable(nonnegative),
  reference_weight_N: nullable(nonnegative),
  max_displacement_mm: nullable(nonnegative),
  min_uz_mm: nullable(finite),
  max_uz_mm: nullable(finite),
  max_von_mises_MPa: nullable(nonnegative),
  numerical_status: nullable(numerical),
  stress_method: nullable(Schema.String),
  yield_status: nullable(yieldStatus),
  yield_ratio: nullable(nonnegative),
  missing_reason: nullable(Schema.String),
  name: optional(text),
});
export const VariantStudy = Schema.Union([
  record({
    schema_version: Schema.Literal(1),
    kind: Schema.Literal('VariantStudy'),
    id: text,
    execution_status: Schema.Literal('unreadable'),
    batch_complete: Schema.Literal(false),
    qualification_status: qualification,
    reason: text,
    variants: Schema.Array(Schema.Never),
  }),
  record({
    schema_version: Schema.Literal(1),
    kind: Schema.Literal('VariantStudy'),
    id: text,
    panel,
    revision_id: text,
    geometry_sha256: sha256,
    solver,
    mode: Schema.Literals(['run', 'study']),
    thicknesses_mm: Schema.Array(positive),
    estimate: record({
      variants: integer,
      levels_authorized_per_variant: integer,
      maximum_solver_runs: integer,
      solver_cpus: positive,
      solver_memory_mb: integer,
      solver_timeout_seconds: positive,
      mesh_timeout_seconds: positive,
      execution: Schema.Literal('sequential'),
      note: Schema.String,
    }),
    execution_status: variantExecution,
    batch_complete: Schema.Boolean,
    qualification_status: qualification,
    numerical_status: Schema.Literal('per_variant'),
    reason: nullable(Schema.String),
    context: record({
      ...MechanicalInput.fields,
      width_mm: positive,
      height_mm: positive,
      geometry_sha256: sha256,
      units: Schema.Literal('mm,N,MPa,s'),
      source_coordinates: Schema.Literal('svg_y_down'),
      solver,
      mode: Schema.Literals(['run', 'study']),
    }),
    context_sha256: sha256,
    revision_matches_active: Schema.Boolean,
    configuration_matches_active: Schema.Boolean,
    active_thickness_mm: positive,
    result_signature_sha256: sha256,
    variants_verified: natural,
    variant_count: integer,
    identity: record({
      name: text,
      variants: Schema.Record(Schema.String, text),
      version: nullable(natural),
      can_undo: Schema.Boolean,
      can_redo: Schema.Boolean,
      origin: Schema.JsonObject,
    }),
    name: text,
    variants: Schema.Array(VariantRow),
    limitations: Schema.Array(Schema.String),
  }),
]);
export const VariantComparison = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('VariantComparison'),
  study_id: text,
  index_a: integer,
  index_b: integer,
  result_signature_sha256: nullable(sha256),
  superposition_allowed: Schema.Boolean,
  differences: Schema.Array(Schema.String),
  shared_stress_max_MPa: nullable(nonnegative),
  shared_scale_note: Schema.String,
  local_scale_note: Schema.String,
  yield_comparison_allowed: Schema.Boolean,
  yield_comparison_reason: nullable(Schema.String),
  calculation_policy: Schema.String,
  qualification_status: qualification,
  camera: Schema.String,
  variants: Schema.Tuple([VariantRow, VariantRow]),
  views: optional(nullable(Schema.Tuple([VariantView, VariantView]))),
});

export const Source = record({
  path: text.check(
    Schema.makeFilter((value) => !/^(?:\/|\\|[a-zA-Z]:)/.test(value) && !value.split(/[\\/]/).includes('..')),
  ),
  sha256,
  original_name: text.check(Schema.makeFilter((value) => !/[\\/]/.test(value))),
  straightening: optional(Straightening),
  catalog: optional(
    nullable(
      record({
        id: text,
        version: integer,
        sourceSha256: sha256,
        polarity: Schema.Literal('filled_is_metal'),
        provenance: record({ kind: text, reference: text }),
      }),
    ),
  ),
}).check(Schema.makeFilter((value) => !value.catalog || value.catalog.sourceSha256 === value.sha256));
export const ProjectFile = record({
  review_people: optional(ReviewPeople),
  review_actions: optional(Schema.Array(ReviewAction).check(Schema.isMaxLength(1024))),
  dossier_review_choices: optional(DossierChoices),
  dossier_review_history: optional(Schema.Array(DossierReviewRecord).check(Schema.isMaxLength(256))),
  dossier: optional(DossierInputs),
  frozen_pieces: optional(FrozenPiecesReferences),
  workshop_exports: optional(WorkshopExportRecords),
  workshop_transmissions: optional(TransmissionDeclarations),
  supplier_responses: optional(SupplierResponseRecords),
  cutting_review_history: optional(Schema.Array(CuttingReviewRecord).check(Schema.isMaxLength(256))),
  review_journal: optional(ReviewJournalBinding),
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('AcierCortenProject'),
  name: text,
  source: Source,
  import_origin: optional(ImportOrigin),
  import_framing: optional(ImportFraming),
  settings: SettingsInput,
  raster: Raster,
  mechanical: MechanicalInput,
  site: optional(Site),
  active_revision: nullable(text),
  dirty: Schema.Boolean,
  created_utc: optional(text),
  updated_utc: optional(text),
  revisions: Schema.Array(
    record({
      id: text,
      directory: text,
      created_utc: text,
      settings: SettingsInput,
      raster: Raster,
      source_sha256: sha256,
      report_sha256: sha256,
    }),
  ),
  history: Schema.Array(HistoryRecord),
  source_versions: optional(Schema.Array(Source)),
  source_cursor: optional(natural),
}).check(
  Schema.makeFilter(
    (value) =>
      !value.import_framing ||
      (value.source_versions ?? [value.source]).some(
        (source) =>
          source.sha256 === value.import_framing?.source_sha256 && /\.(png|jpe?g|webp|svg)$/i.test(source.path),
      ),
  ),
);
export const SettingsDraft = Schema.Union([
  record({ id: text, status: Schema.Literal('unreadable'), reason: text }),
  record({
    schema_version: Schema.Literal(1),
    kind: Schema.Literal('SettingsDraft'),
    id: text,
    sequence: integer,
    base_sha256: sha256,
    values: EditingValues,
    state: Schema.Literals(['editing', 'dismissed']),
    saved_utc: text,
    status: Schema.Literals(['recoverable', 'conflict']),
  }),
]);
export const JournalRecovery = record({
  state: Schema.Literals(['needed', 'interrupted']),
  context_sha256: sha256,
  can_current: Schema.Boolean,
  can_previous: Schema.Boolean,
});
export const decisionQuestionIds = [
  'drawing_fidelity',
  'usage_fit',
  'cutting_readiness',
  'installed_behavior',
  'supplier_acceptance',
] as const;
export const decisionStatuses = ['ready', 'review', 'missing', 'blocked'] as const;
export const DecisionQuestion = record({
  id: Schema.Literals(decisionQuestionIds),
  question: text,
  status: Schema.Literals(decisionStatuses),
  status_label: text,
  summary: text,
  missing_proof: nullable(text),
  evidence: Schema.Array(Schema.String),
  next_action: nullable(text),
});
export const DecisionSheet = record({
  schema_version: Schema.Literal(1),
  purpose: Schema.Literal('project_decision_sheet'),
  no_average_score: Schema.Literal(true),
  revision_id: nullable(text),
  dirty: Schema.Boolean,
  overall_status: Schema.Literals(decisionStatuses),
  overall_label: text,
  counts: record({
    ready: natural,
    review: natural,
    missing: natural,
    blocked: natural,
  }),
  technical_verdict: nullable(
    record({
      schema_version: Schema.Literal(1),
      status: Schema.Literals(['ok', 'review', 'blocked']),
      label: text,
      source: Schema.Literals(['confirmed', 'declared', 'default']),
      criteria: Schema.Array(
        record({
          criterion: text,
          label: text,
          status: Schema.Literals(['ok', 'review', 'blocked']),
          status_label: text,
          source: Schema.Literals(['confirmed', 'declared', 'default']),
          source_text: text,
          panels: Schema.Array(panel),
        }),
      ),
    }),
  ),
  questions: Schema.Array(DecisionQuestion).check(
    Schema.makeFilter(
      (rows) => rows.length === decisionQuestionIds.length && rows.every((row, i) => row.id === decisionQuestionIds[i]),
    ),
  ),
}).check(
  Schema.makeFilter((sheet) => {
    const worst = sheet.questions.reduce(
      (acc, q) => (decisionStatuses.indexOf(q.status) > decisionStatuses.indexOf(acc) ? q.status : acc),
      'ready' as (typeof decisionStatuses)[number],
    );
    return sheet.overall_status === worst;
  }),
);
export const ProjectSnapshot = record({
  decision_sheet: optional(DecisionSheet),
  privacy_measurement: optional(
    record({
      current: Schema.Boolean,
      stale_reason: nullable(text),
      revision_id: text,
      measured_utc: text,
      visible_fraction: finite,
      occluded_fraction: finite,
      metal_ratio: finite,
      scene: Schema.Record(Schema.String, Schema.Json),
    }),
  ),
  workshop_delivery: optional(WorkshopDelivery),
  supplier_responses: optional(SupplierResponses),
  workshop_exports: optional(WorkshopExports),
  review_people: optional(ReviewPeopleState),
  dossier_choices: optional(DossierChoicesState),
  dossier_review: optional(DossierReview),
  path: text,
  project: ProjectFile,
  import_history_state: optional(Schema.Struct({ can_undo: Schema.Boolean, can_redo: Schema.Boolean })),
  ai_retouch_archives: optional(Schema.Array(AiRetouchArchiveCheck)),
  panels: Schema.Array(PanelReport),
  runs: Schema.Array(Run),
  variant_studies: optional(Schema.Array(VariantStudy)),
  recipe: optional(nullable(Recipe)),
  journal_context_sha256: optional(sha256),
  cutting_review: optional(CuttingReview),
  review_projection_version: optional(Schema.Literal(1)),
  dossier_inputs: optional(DossierInputState),
  journal_recovery: optional(nullable(JournalRecovery)),
  pending_command: optional(
    nullable(
      record({
        request_id: text.check(Schema.makeFilter((value) => /^[A-Za-z0-9_-]{1,128}$/.test(value))),
        operation: text,
        can_finish: Schema.Boolean,
        publication_pending: Schema.Boolean,
      }),
    ),
  ),
  pending_save: optional(nullable(Schema.String)),
  settings_base_sha256: optional(sha256),
  solid_reserves: optional(
    record({ border_mm: finite, zones: Schema.Array(Schema.Tuple([finite, finite, finite, finite])) }),
  ),
  settings_drafts: optional(Schema.Array(SettingsDraft)),
  original_image: optional(text),
  source_image: optional(text),
  source_import: optional(SourceImportSnapshot),
  input_metadata: optional(SourceMetadata),
}).check(
  Schema.makeFilter((value) => {
    if (value.workshop_delivery) {
      const rows = value.workshop_exports?.entries ?? [];
      if (
        rows.length !== value.workshop_delivery.entries.length ||
        value.workshop_delivery.entries.some((r) => {
          const job = rows.find((j) => j.id === r.export_id);
          const declaration = [...(value.project.workshop_transmissions ?? [])]
            .reverse()
            .find((d) => d.export_id === r.export_id && d.archive_sha256 === r.archive_sha256);
          return (
            !job ||
            job.archive_sha256 !== r.archive_sha256 ||
            job.current !== r.current ||
            (declaration?.id ?? null) !== (r.declaration?.id ?? null) ||
            (!!declaration &&
              !!r.declaration &&
              (['recipient', 'channel', 'declared_utc'] as const).some((k) => declaration[k] !== r.declaration![k]))
          );
        })
      )
        return false;
    }
    if (value.workshop_exports) {
      const records = value.project.workshop_exports ?? [];
      if (
        records.length !== value.workshop_exports.entries.length ||
        value.workshop_exports.entries.some((row) => {
          const record = records.find((r) => r.id === row.id);
          return (
            !record ||
            (['state', 'revision', 'archive_sha256', 'destination'] as const).some((key) => record[key] !== row[key])
          );
        })
      )
        return false;
    }
    if (
      value.review_projection_version !== undefined &&
      (!value.cutting_review?.diagnostics || !value.dossier_review?.diagnostics || !value.review_people)
    )
      return false;
    if (
      value.review_projection_version !== undefined &&
      JSON.stringify(value.cutting_review?.diagnostics?.journal) !==
        JSON.stringify(value.dossier_review?.diagnostics?.journal)
    )
      return false;
    if (value.review_projection_version !== undefined) {
      for (const review of [value.cutting_review, value.dossier_review]) {
        if (
          !review ||
          !['author', 'second_review', 'can_second_review', 'can_revoke', 'record_sha256'].every((field) =>
            Object.hasOwn(review, field),
          )
        )
          return false;
        if (review.status === 'accepted' && !review.author) return false;
      }
    }
    if (value.review_people) {
      const stored = value.project.review_people;
      if (
        stored
          ? JSON.stringify(value.review_people.value) !== JSON.stringify(stored)
          : value.review_people.value.people.length > 0 ||
            value.review_people.value.active_id !== null ||
            value.review_people.value.require_second_reviewer
      )
        return false;
    }
    for (const review of [value.cutting_review, value.dossier_review]) {
      if (!review) continue;
      const active = value.review_people?.value.active_id;
      if ((review.can_revoke || review.can_second_review || ('author' in review && review.can_accept)) && !active)
        return false;
      if (review.can_second_review && active === review.author?.identity_id) return false;
    }
    const choices = value.dossier_choices;
    if (choices) {
      const saved = value.project.dossier_review_choices;
      if (saved && JSON.stringify(saved) !== JSON.stringify(choices.choices)) return false;
      if ((choices.state === 'missing') !== !saved) return false;
      if (saved && (choices.state === 'current') !== (saved.panel_count === value.project.settings.panels))
        return false;
    }
    if (
      value.dossier_review?.context &&
      value.dossier_review.context.bindings.pieces.length !== value.project.settings.panels
    )
      return false;
    const dossier = value.dossier_inputs;
    if (dossier) {
      if (value.project.dossier && JSON.stringify(dossier.inputs) !== JSON.stringify(value.project.dossier))
        return false;
      const quantity = dossier.inputs.quantities;
      if (
        quantity &&
        (dossier.quantity_state === 'current') !== (quantity.panel_count === value.project.settings.panels)
      )
        return false;
    }
    const snapshot = value.source_import;
    if (!snapshot) return true;
    const contract = snapshot.contract,
      project = value.project,
      physical = contract.physical;
    if (project.import_origin && project.import_origin.original.sha256 !== contract.original.sha256) return false;
    if (snapshot.state === 'stale') return true;
    if (contract.input_metadata.format === 'raster') {
      const options = ['dust_area_mm2', 'smoothing_mm', 'simplify_mm'] as const;
      if (options.some((k) => (project.raster[k] ?? 0) !== (contract.cleanup?.options[k] ?? 0))) return false;
      if (contract.cleanup && contract.cleanup.limits.boundary_deviation_mm !== project.settings.tolerance_mm)
        return false;
      const conversion = contract.preprocessing[2];
      if (
        conversion?.operation !== 'vectorization' ||
        conversion.threshold !== project.raster.threshold ||
        conversion.source_black_is_metal === project.raster.invert ||
        (('reading' in conversion && conversion.reading) || 'light') !== (project.raster.reading ?? 'light')
      )
        return false;
    }
    const activeFraming =
      project.import_framing?.source_sha256 === project.source.sha256 ? project.import_framing : undefined;
    if (
      !!contract.framing !== !!activeFraming ||
      (activeFraming &&
        contract.framing &&
        Object.entries(activeFraming.options).some(
          ([key, v]) => contract.framing?.options[key as keyof typeof activeFraming.options] !== v,
        ))
    )
      return false;
    return (
      !project.dirty &&
      snapshot.revision_id === project.active_revision &&
      contract.input.sha256 === project.source.sha256 &&
      physical.panel_width_mm === project.settings.panel_width_mm &&
      physical.height_mm === project.settings.panel_height_mm &&
      physical.gap_mm === project.settings.gap_mm &&
      physical.panels === project.settings.panels
    );
  }),
);
export const CreationRecovery = record({
  request_id: text.check(Schema.makeFilter((value) => /^[A-Za-z0-9_-]{1,128}$/.test(value))),
  operation: Schema.Literals([
    'new_project',
    'new_project_from_motif',
    'new_project_from_trial',
    'new_project_from_preset',
    'restore_project',
    'create_motif_draft',
    'create_generated_svg_draft',
    'duplicate_project',
  ]),
  state: Schema.Literals(['pending', 'prepared', 'published', 'abandoned']),
  context_sha256: sha256,
  can_finish: Schema.Boolean,
  can_abandon: Schema.Boolean,
}).check(
  Schema.makeFilter(
    (value) =>
      (value.state === 'prepared') === value.can_finish &&
      (!['published', 'abandoned'].includes(value.state) || !value.can_abandon),
  ),
);
export const CreationReceiptRepair = record({
  name: text,
  state: Schema.Literals(['needed', 'interrupted']),
  context_sha256: sha256,
  choices: Schema.Array(Schema.Literals(['prepared', 'published'])),
  can_recover: Schema.Boolean,
  can_quarantine: Schema.Boolean,
  can_resume: Schema.Boolean,
  can_stop: Schema.Boolean,
}).check(
  Schema.makeFilter((value) =>
    value.state === 'needed'
      ? value.can_recover === value.choices.length > 0 && value.can_quarantine && !value.can_resume && !value.can_stop
      : !value.choices.length && !value.can_recover && !value.can_quarantine && value.can_stop,
  ),
);
export const DraftList = record({
  directory: text,
  pending_creations: optional(Schema.Array(record({ path: text, name: text, creation: CreationRecovery }))),
  unreadable_creations: optional(
    Schema.Array(record({ path: text, reason: text, repair: optional(CreationReceiptRepair) })),
  ),
  drafts: Schema.Array(
    Schema.Union([
      record({ path: text, name: text, state: Schema.Literal('incomplete'), error: text }),
      record({
        path: text,
        name: text,
        state: Schema.Literals(['ready', 'recoverable']),
        created_utc: text,
        summary: record({
          updated_utc: nullable(Schema.String),
          source_name: text,
          source_sha256: sha256,
          origin_name: nullable(Schema.String),
          catalog_id: nullable(text),
          open_area_percent: nullable(nonnegative),
          revision: nullable(text),
          dirty: Schema.Boolean,
          settings: SettingsInput,
          raster: Raster,
          material: MaterialInput,
          support,
          loads: LoadsInput,
        }),
      }),
    ]),
  ),
});

/** Cut drawings of the last analysis: `revision` is null and `panels` empty when nothing has been analysed. */
export const ProjectDrawing = record({
  path: text,
  revision: nullable(text),
  current: Schema.Boolean,
  panel_width_mm: nullable(positive),
  panel_height_mm: nullable(positive),
  panels: Schema.Array(text).check(Schema.isMaxLength(3)),
}).check(
  Schema.makeFilter(
    (value) =>
      (value.revision !== null) === value.panels.length > 0 &&
      (value.revision !== null) === (value.panel_width_mm !== null && value.panel_height_mm !== null),
  ),
);
