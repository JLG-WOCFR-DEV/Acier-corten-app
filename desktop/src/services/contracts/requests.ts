import { hasControlChars } from '../../textGuards.ts';
import { SupplierQuote } from './sheetLot.ts';
import { CouponChoices, CouponReading } from './trialCoupon.ts';
import { DossierChoices } from './dossierReview.ts';
import { ReviewPeopleChange } from './reviewPeople.ts';
import { Schema } from 'effect';
import {
  boundedText,
  EditingValues,
  finite,
  integer,
  MechanicalInput,
  natural,
  nonnegative,
  nullable,
  optional,
  panel,
  point,
  positive,
  Raster,
  SettingsInput,
  Settings,
  Site,
  sha256,
  solver,
  text,
} from './primitives.ts';
import {
  aiRetouchProviders,
  Bridge,
  BridgeGroup,
  BriefArbitration,
  compositionFamilies,
  CompositionParameters,
  LocalDesignArchive,
  CuttingSpec,
  PatternParameters,
  RectTuple,
  ReinforceJunction,
  RemoveHole,
  Simplify,
  SvgText,
  Thicken,
  FormatAdaptation,
  PrivacyNeed,
  PrivacyVariantKind,
} from './geometry.ts';
import { WorkshopProfile } from './workshop.ts';
import { ConfirmedRules, supplierDecisions } from './workshopDelivery.ts';
import { FramingOptions, FrameDimensions, StraightenCorners } from './framing.ts';
import { candidateId } from './importCandidate.ts';
import { DossierInputs } from './dossierInputs.ts';

const request = <O extends string, F extends Schema.Struct.Fields>(operation: O, fields: F) =>
  Schema.Struct({ operation: Schema.Literal(operation), ...fields, expected_context: optional(sha256) });
const path = { path: text };
const study = { ...path, study: text };
const step = { ...path, step: text };
const direction = Schema.Literals([-1, 1]);
const selection = Schema.Struct({ path: text, run_id: text, signature: sha256 });
const cutting = Schema.Struct({ path: text, panel, revision: text });
const draftId = text.check(Schema.makeFilter((value) => /^[a-f0-9-]{36}$/.test(value)));
const label = text.check(
  Schema.isMaxLength(120),
  Schema.makeFilter((value) => !hasControlChars(value)),
);
const revision = optional(nullable(text));
const thicknesses = Schema.Array(positive).check(
  Schema.isMinLength(2),
  Schema.isMaxLength(8),
  Schema.makeFilter((values) =>
    values.every((value, i) => values.slice(0, i).every((prior) => Math.abs(value - prior) > 1e-9)),
  ),
);
const preservedZones = optional(Schema.Array(RectTuple).check(Schema.isMaxLength(16)));
const correctionRequest = <O extends string>(operation: O) =>
  Schema.Union([
    request(operation, {
      ...path,
      panel,
      correction: Schema.Literal('bridge'),
      parameters: Bridge,
      preserved_zones: preservedZones,
    }),
    request(operation, {
      ...path,
      panel,
      correction: Schema.Literal('thicken'),
      parameters: Thicken,
      preserved_zones: preservedZones,
    }),
    request(operation, {
      ...path,
      panel,
      correction: Schema.Literal('remove_hole'),
      parameters: RemoveHole,
      preserved_zones: preservedZones,
    }),
    request(operation, {
      ...path,
      panel,
      correction: Schema.Literal('simplify_contours'),
      parameters: Simplify,
      preserved_zones: preservedZones,
    }),
    request(operation, {
      ...path,
      panel,
      correction: Schema.Literal('bridge_group'),
      parameters: BridgeGroup,
      preserved_zones: preservedZones,
    }),
    request(operation, {
      ...path,
      panel,
      correction: Schema.Literal('reinforce_junction'),
      parameters: ReinforceJunction,
      preserved_zones: preservedZones,
    }),
  ]);
const recipeParameters = Schema.Union([Bridge, Thicken, RemoveHole, PatternParameters, CompositionParameters]);
const recipeAdd = Schema.Union([
  request('add_recipe_step', {
    ...path,
    panel,
    correction: Schema.Literal('bridge'),
    parameters: Bridge,
    after: optional(nullable(text)),
  }),
  request('add_recipe_step', {
    ...path,
    panel,
    correction: Schema.Literal('thicken'),
    parameters: Thicken,
    after: optional(nullable(text)),
  }),
  request('add_recipe_step', {
    ...path,
    panel,
    correction: Schema.Literal('remove_hole'),
    parameters: RemoveHole,
    after: optional(nullable(text)),
  }),
  request('add_recipe_step', {
    ...path,
    panel,
    correction: Schema.Literal('pattern'),
    parameters: PatternParameters,
    after: optional(nullable(text)),
  }),
  request('add_recipe_step', {
    ...path,
    panel,
    correction: Schema.Literal('composition'),
    parameters: CompositionParameters,
    after: optional(nullable(text)),
  }),
]);
const capture = Schema.Struct({
  camera: nullable(
    Schema.Struct({ position: Schema.Tuple([finite, finite, finite]), target: Schema.Tuple([finite, finite, finite]) }),
  ),
  field: Schema.Literals(['stress', 'yield', 'metal']),
  range: Schema.String,
  amplification: nonnegative,
  local_scale: Schema.Boolean,
  variants: Schema.Array(
    Schema.Struct({
      index: integer,
      thickness_mm: nullable(positive),
      max_displacement_mm: nullable(nonnegative),
      min_uz_mm: nullable(finite),
      max_uz_mm: nullable(finite),
      max_von_mises_MPa: nullable(nonnegative),
    }),
  ).check(Schema.isMinLength(1)),
});

// Every dispatcher branch has a request contract; unknown operations fail before IPC.
export const RequestContracts = {
  update_review_people: request('update_review_people', {
    ...path,
    expected_identity_sha256: sha256,
    change: ReviewPeopleChange,
  }),
  inspect_review_history: request('inspect_review_history', {
    ...path,
    scope: Schema.Literals(['cutting', 'dossier']),
  }),
  second_review: request('second_review', {
    ...path,
    scope: Schema.Literals(['cutting', 'dossier']),
    expected_identity_sha256: sha256,
    review_context_sha256: sha256,
    review_epoch: natural,
    journal_id: text,
    record_sha256: sha256,
  }),
  revoke_review: request('revoke_review', {
    ...path,
    scope: Schema.Literals(['cutting', 'dossier']),
    expected_identity_sha256: sha256,
    review_context_sha256: sha256,
    review_epoch: natural,
    journal_id: text,
    record_sha256: sha256,
  }),
  inspect_dossier_review: request('inspect_dossier_review', path),
  save_dossier_choices: request('save_dossier_choices', {
    ...path,
    expected_choices_sha256: sha256,
    choices: DossierChoices,
  }),
  examine_dossier_item: request('examine_dossier_item', {
    ...path,
    review_context_sha256: sha256,
    review_epoch: natural,
    journal_id: text,
    item_id: text,
    examined: Schema.Boolean,
  }),
  accept_dossier_review: request('accept_dossier_review', {
    expected_identity_sha256: optional(sha256),
    ...path,
    review_context_sha256: sha256,
    review_epoch: natural,
    journal_id: text,
  }),
  load_dossier_inputs: request('load_dossier_inputs', path),
  save_dossier_inputs: request('save_dossier_inputs', {
    ...path,
    expected_dossier_sha256: sha256,
    inputs: DossierInputs,
    local_copy: optional(
      Schema.Union([
        Schema.Struct({ kind: Schema.Literal('quantity'), key: text, raw: boundedText(256) }),
        Schema.Struct({
          kind: Schema.Literal('bending'),
          key: text.check(Schema.isMaxLength(2048)),
          raw: boundedText(100000).check(
            Schema.makeFilter((value) => new TextEncoder().encode(value).length <= 100000),
          ),
          panel,
        }),
      ]),
    ),
  }),
  inspect_cutting_review: request('inspect_cutting_review', path),
  // One point, or several of the same kind read together: each is still named.
  examine_cutting_item: request('examine_cutting_item', {
    ...path,
    review_context_sha256: sha256,
    review_epoch: natural,
    journal_id: text,
    item_ids: Schema.Array(text).check(
      Schema.isMinLength(1),
      Schema.isMaxLength(10000),
      Schema.makeFilter((items) => new Set(items).size === items.length),
    ),
    examined: Schema.Boolean,
  }),
  accept_cutting_review: request('accept_cutting_review', {
    expected_identity_sha256: optional(sha256),
    ...path,
    review_context_sha256: sha256,
    review_epoch: natural,
    journal_id: text,
  }),
  doctor: request('doctor', {}),
  list_drafts: request('list_drafts', {
    // The user's projects folder: imports are saved there, outside the managed library.
    folders: optional(Schema.Array(text).check(Schema.isMaxLength(4))),
  }),
  project_drawing: request('project_drawing', { ...path }),
  motif_catalog: request('motif_catalog', {}),
  generate_local_svg: request('generate_local_svg', {
    mode: optional(Schema.Literals(['svg', 'parametric'])),
    prompt: boundedText(16000),
    spec: CuttingSpec,
    workshop: optional(WorkshopProfile),
    target: positive,
    tolerance: positive,
  }),
  check_generated_svg: request('check_generated_svg', {
    svg: SvgText,
    spec: CuttingSpec,
    workshop: optional(WorkshopProfile),
  }),
  create_generated_svg_draft: request('create_generated_svg_draft', {
    generation: optional(LocalDesignArchive),
    arbitration: optional(BriefArbitration),
    svg: SvgText,
    spec: CuttingSpec,
    prompt: text,
    description: optional(boundedText(2000)),
    workshop: optional(WorkshopProfile),
    repair_disconnected: optional(Schema.Boolean),
  }),
  resume_cutting_workflow: request('resume_cutting_workflow', path),
  export_project_comparison: request('export_project_comparison', {
    left: selection,
    right: selection,
    destination: text,
  }),
  project_result_choices: request('project_result_choices', { paths: Schema.Tuple([text, text]) }),
  compare_project_results: request('compare_project_results', {
    left: selection,
    right: selection,
    with_views: optional(Schema.Boolean),
  }),
  compare_cuttings: request('compare_cuttings', { left: cutting, right: cutting }),
  duplicate_project: request('duplicate_project', {
    ...path,
    expected_updated_utc: text,
    name: optional(nullable(label)),
    adaptation: optional(FormatAdaptation),
  }),
  propose_privacy_variants: request('propose_privacy_variants', {
    ...path,
    panel: optional(panel),
    preserved_zones: preservedZones,
  }),
  apply_privacy_variant: request('apply_privacy_variant', {
    ...path,
    kind: PrivacyVariantKind,
    expected_revision: text,
    panel: optional(panel),
    preserved_zones: preservedZones,
  }),
  preview_format: request('preview_format', { ...path, adaptation: FormatAdaptation }),
  backup_project: request('backup_project', { ...path, destination: text }),
  restore_project: request('restore_project', { archive: text, destination: text }),
  inspect_project_creation: request('inspect_project_creation', path),
  inspect_project_creation_repair: request('inspect_project_creation_repair', path),
  resolve_project_creation_repair: request('resolve_project_creation_repair', {
    ...path,
    expected_repair_context: sha256,
    mode: Schema.Literals(['recover', 'quarantine', 'resume', 'stop']),
    project_copy: optional(Schema.Literals(['prepared', 'published'])),
  }).check(
    Schema.makeFilter((value) =>
      value.mode === 'recover' ? value.project_copy !== undefined : value.project_copy === undefined,
    ),
  ),
  resolve_project_creation: request('resolve_project_creation', {
    ...path,
    expected_creation_context: sha256,
    mode: Schema.Literals(['finish', 'abandon']),
  }),
  create_motif_draft: request('create_motif_draft', {
    motif: text,
    options: optional(nullable(Schema.Struct({ thickness_mm: positive, density_kg_m3: positive }))),
  }),
  new_project_from_motif: request('new_project_from_motif', { ...path, motif: text }),
  new_project: request('new_project', {
    ...path,
    source: text,
    settings: optional(nullable(SettingsInput)),
    image_brief: optional(
      Schema.Struct({
        local_attachments: optional(Schema.Boolean),
        spec: CuttingSpec,
        prompt: boundedText(16000),
        description: boundedText(2000),
        target: positive,
        tolerance: positive,
        workshop: optional(WorkshopProfile),
        arbitration: optional(BriefArbitration),
      }),
    ),
  }),
  new_project_from_trial: request('new_project_from_trial', { ...path, trial: text }),
  new_project_from_preset: request('new_project_from_preset', { ...path, preset: text }),
  open_project: request('open_project', path),
  recover_project: request('recover_project', path),
  inspect_journal_recovery: request('inspect_journal_recovery', path),
  repair_journal: request('repair_journal', {
    ...path,
    expected_repair_context: sha256,
    project_copy: optional(Schema.Literals(['current', 'previous'])),
  }),
  resume_pending_project: request('resume_pending_project', path),
  resolve_command: request('resolve_command', {
    ...path,
    command_id: text.check(Schema.makeFilter((value) => /^[A-Za-z0-9_-]{1,128}$/.test(value))),
    mode: Schema.Literals(['finish', 'abandon']),
  }),
  save_settings_draft: request('save_settings_draft', {
    ...path,
    id: draftId,
    sequence: integer,
    base_sha256: sha256,
    values: EditingValues,
  }),
  dismiss_settings_draft: request('dismiss_settings_draft', { ...path, id: draftId }),
  stability_cycle: request('stability_cycle', {
    ...path,
    panel,
    run_id: text,
    imperfection_mm: finite.check(Schema.makeFilter((n) => n !== 0)),
    shape: Schema.Literals(['global_quadratic_bow', 'mode_1']),
  }),
  stability_modes: request('stability_modes', { ...path, panel, run_id: text }),
  view_3d: request('view_3d', { ...path, panel, run_id: optional(nullable(text)) }),
  configure: request('configure', {
    ...path,
    settings: SettingsInput,
    mechanical: MechanicalInput,
    raster: Raster,
    site: optional(Site),
    draft: optional(draftId),
  }),
  set_import_framing: request('set_import_framing', {
    ...path,
    expected_updated_utc: text,
    expected_source_sha256: sha256,
    options: FramingOptions,
    dimensions: FrameDimensions,
  }),
  straighten_photo: request('straighten_photo', {
    ...path,
    expected_updated_utc: text,
    expected_source_sha256: sha256,
    corners: StraightenCorners,
    dimensions: FrameDimensions,
  }),
  motif_gaps: request('motif_gaps', { ...path, motif: Schema.Literals(['metal', 'cut']), reach: positive }),
  analyze: request('analyze', path),
  prepare_import_candidate: request('prepare_import_candidate', {
    ...path,
    expected_updated_utc: text,
    expected_source_sha256: sha256,
    expected_revision: nullable(text),
    settings: SettingsInput,
    mechanical: MechanicalInput,
    raster: Raster,
    normalize_svg: Schema.Boolean,
    // Thick strokes while normalizing (svg_normalization.normalize); absent means refuse.
    svg_strokes: optional(Schema.Literals(['refuse', 'metal', 'ignore'])),
  }),
  apply_import_candidate: request('apply_import_candidate', {
    ...path,
    candidate: candidateId,
    candidate_sha256: sha256,
    expected_updated_utc: text,
    expected_source_sha256: sha256,
    expected_revision: nullable(text),
  }),
  suggest_readings: request('suggest_readings', { ...path, expected_source_sha256: sha256, settings: Settings }),
  preview_import: request('preview_import', {
    ...path,
    expected_updated_utc: text,
    expected_source_sha256: sha256,
    expected_revision: nullable(text),
    settings: Settings,
    raster: Raster,
    panel,
  }),
  calculate: request('calculate', {
    ...path,
    panel,
    solver,
    study: optional(Schema.Boolean),
    interactive: optional(Schema.Boolean),
    reuse: optional(Schema.Boolean),
  }),
  inspect_workshop_preparation: request('inspect_workshop_preparation', path),
  freeze_workshop_pieces: request('freeze_workshop_pieces', {
    ...path,
    expected_revision: revision,
    expected_approval_sha256: sha256,
  }),
  inspect_frozen_pieces: request('inspect_frozen_pieces', {
    directory: text,
    expected_manifest_sha256: optional(sha256),
  }),
  export_frozen_plan: request('export_frozen_plan', {
    directory: text,
    destination: text,
    expected_manifest_sha256: sha256,
  }),
  export_frozen_package: request('export_frozen_package', {
    directory: text,
    expected_manifest_sha256: sha256,
    destination: text,
  }),
  inspect_workshop_package: request('inspect_workshop_package', {
    file: text,
    expected_archive_sha256: optional(sha256),
  }),
  prepare_workshop_export: request('prepare_workshop_export', {
    path: text,
    frozen_id: text,
    expected_manifest_sha256: sha256,
  }),
  publish_workshop_export: request('publish_workshop_export', {
    path: text,
    export_id: text,
    expected_record_sha256: sha256,
    destination: text,
  }),
  cancel_workshop_export: request('cancel_workshop_export', {
    path: text,
    export_id: text,
    expected_record_sha256: sha256,
  }),
  inspect_workshop_exports: request('inspect_workshop_exports', { path: text }),
  declare_workshop_sent: request('declare_workshop_sent', {
    path: text,
    export_id: text,
    expected_record_sha256: sha256,
    expected_archive_sha256: sha256,
    recipient: text,
    channel: Schema.Literals(['email', 'manual']),
  }),
  record_supplier_response: request('record_supplier_response', {
    path: text,
    transmission_id: text,
    expected_archive_sha256: sha256,
    response_date: text,
    reference: text,
    quantity: integer,
    decision: Schema.Literals(supplierDecisions),
    reservations: Schema.String,
    confirmed_rules: ConfirmedRules,
  }),
  apply_supplier_rules: request('apply_supplier_rules', {
    ...path,
    response_id: text,
    expected_profile_sha256: sha256,
    confirmed_by: text,
  }),
  inspect_laser_zones: request('inspect_laser_zones', { path: text, panel, expected_revision: optional(text) }),
  supplier_questions: request('supplier_questions', { path: text }),
  describe_sheet_lot: request('describe_sheet_lot', { path: text, coupon_id: optional(nullable(text)) }),
  record_supplier_quote: request('record_supplier_quote', {
    ...path,
    coupon_id: nullable(text),
    expected_lot_sha256: sha256,
    quote: SupplierQuote,
  }),
  prepare_trial_coupon: request('prepare_trial_coupon', {
    path: text,
    choices: CouponChoices,
    expected_revision: optional(text),
  }),
  export_trial_coupon: request('export_trial_coupon', {
    ...path,
    destination: text,
    choices: CouponChoices,
    expected_revision: text,
  }),
  record_coupon_reading: request('record_coupon_reading', {
    ...path,
    coupon_id: text,
    expected_archive_sha256: sha256,
    reading: CouponReading,
  }),
  workshop_delivery_summary: request('workshop_delivery_summary', {
    path: text,
    export_id: text,
    expected_archive_sha256: sha256,
  }),
  resume_workshop_export: request('resume_workshop_export', {
    path: text,
    export_id: text,
    expected_record_sha256: sha256,
  }),
  export_review: request('export_review', { ...path, destination: text }),
  export_cutting_package: request('export_cutting_package', {
    ...path,
    destination: text,
    expected_revision: revision,
    quantity: optional(integer),
    quantities: optional(
      Schema.Array(integer).pipe(
        Schema.check(
          Schema.makeFilter(
            (values) => values.length >= 1 && values.length <= 3 && values.every((q) => q >= 1 && q <= 10000),
          ),
        ),
      ),
    ),
  }),
  export_panel_dxf: request('export_panel_dxf', { ...path, panel, destination: text, expected_revision: revision }),
  export_panel_svg: request('export_panel_svg', { ...path, panel, destination: text, expected_revision: revision }),
  suggest_bridge: request('suggest_bridge', {
    ...path,
    panel,
    center: optional(nullable(point)),
    width_mm: optional(nullable(positive)),
    expected_revision: revision,
    preserved_zones: preservedZones,
  }),
  suggest_bridges: request('suggest_bridges', {
    ...path,
    panel,
    center: optional(nullable(point)),
    width_mm: optional(nullable(positive)),
    expected_revision: revision,
    preserved_zones: preservedZones,
  }),
  load_workshop_profile: request('load_workshop_profile', path),
  save_workshop_profile: request('save_workshop_profile', { ...path, expected: sha256, profile: WorkshopProfile }),
  rename_variant_study: request('rename_variant_study', {
    ...study,
    expected_version: natural,
    names: Schema.Struct({ name: label, variants: Schema.Record(Schema.String, label) }),
  }),
  variant_names_history: request('variant_names_history', { ...study, expected_version: natural, direction }),
  duplicate_variant_study: request('duplicate_variant_study', study),
  create_variant_study: request('create_variant_study', {
    ...path,
    panel,
    solver,
    mode: Schema.Literals(['run', 'study']),
    thicknesses: optional(thicknesses),
  }),
  launch_variant_study: request('launch_variant_study', study),
  resume_variant_study: request('resume_variant_study', study),
  export_variant_study: request('export_variant_study', {
    ...study,
    destination: text,
    contents: optional(Schema.Literals(['light', 'complete'])),
    capture: optional(nullable(capture)),
  }),
  variant_view: request('variant_view', { ...study, index: integer }),
  variant_comparison: request('variant_comparison', {
    ...study,
    index_a: integer,
    index_b: integer,
    with_views: optional(Schema.Boolean),
  }).check(Schema.makeFilter((value) => value.index_a !== value.index_b)),
  propose_correction: correctionRequest('propose_correction'),
  preview_correction: correctionRequest('preview_correction'),
  measure_privacy: request('measure_privacy', { ...path, need: PrivacyNeed }),
  compare_mechanical_solutions: request('compare_mechanical_solutions', {
    ...path,
    panel,
    thicknesses_mm: optional(
      nullable(
        Schema.Array(positive.check(Schema.isBetween({ minimum: 0.5, maximum: 50 }))).check(
          Schema.isMinLength(1),
          Schema.isMaxLength(6),
        ),
      ),
    ),
    benchmark_pressure_Pa: optional(nullable(finite.check(Schema.isBetween({ minimum: 50, maximum: 5000 })))),
    stiffener_profile: optional(nullable(text)),
    stiffener_section: optional(
      nullable(
        Schema.Union([
          Schema.Struct({
            shape: Schema.Literal('tube'),
            depth_mm: positive,
            breadth_mm: positive,
            wall_mm: positive,
          }),
          Schema.Struct({ shape: Schema.Literal('flat'), depth_mm: positive, breadth_mm: positive }),
        ]),
      ),
    ),
  }),
  propose_composition_variants: request('propose_composition_variants', {
    ...path,
    panel,
    family: optional(Schema.Literals(compositionFamilies)),
    base_seed: optional(natural),
    dense_zones: optional(Schema.Literals(['none', 'bottom', 'center', 'top', 'left', 'right'])),
    opening_zone: optional(nullable(RectTuple)),
    opening_mode: optional(Schema.Literals(['leafless', 'clear'])),
    locked_zones: optional(Schema.Array(RectTuple).check(Schema.isMaxLength(16))),
    preserved_zones: preservedZones,
    cane_count: optional(integer.check(Schema.isBetween({ minimum: 2, maximum: 8 }))),
    border_mm: optional(nullable(positive)),
    binding_heights_ratio: optional(
      nullable(
        Schema.Array(positive.check(Schema.isBetween({ minimum: 0.15, maximum: 0.85 }))).check(
          Schema.isMinLength(1),
          Schema.isMaxLength(4),
        ),
      ),
    ),
  }),
  derive_composition_variant: request('derive_composition_variant', {
    ...path,
    panel,
    action: Schema.Literals(['vary_rhythm', 'combine_band']),
    source_parameters: CompositionParameters,
    partner_parameters: optional(nullable(CompositionParameters)),
    keep_band: optional(Schema.Literals(['bottom', 'top'])),
    split_y_ratio: optional(finite.check(Schema.isBetween({ minimum: 0.25, maximum: 0.75 }))),
    rhythm_step: optional(integer.check(Schema.isBetween({ minimum: 1, maximum: 12 }))),
    preserved_zones: preservedZones,
  }),
  save_composition_library_entry: request('save_composition_library_entry', {
    ...path,
    panel,
    title: boundedText(120),
    parameters: CompositionParameters,
    provenance: Schema.Struct({
      source: boundedText(200),
      rights: optional(Schema.Literals(['internal_project', 'reusable_library', 'client_restricted'])),
      client_asset_consent: optional(Schema.Boolean),
      provider: optional(boundedText(120)),
      duration_ms: optional(nonnegative),
      known_cost_eur: optional(nullable(nonnegative)),
      attempts: optional(integer),
    }),
    library_dir: optional(nullable(text)),
  }),
  list_composition_library: request('list_composition_library', {
    library_dir: optional(nullable(text)),
  }),
  create_project_from_composition: request('create_project_from_composition', {
    entry_id: text,
    destination: text,
    title: optional(nullable(boundedText(120))),
    thickness_mm: optional(nullable(positive)),
    library_dir: optional(nullable(text)),
  }),
  propose_junction_variants: request('propose_junction_variants', {
    ...path,
    panel,
    zone_mm: RectTuple,
    fill_mm: optional(nullable(RectTuple)),
    radii_mm: optional(
      Schema.Array(positive.check(Schema.isBetween({ minimum: 0.5, maximum: 25 }))).check(
        Schema.isMinLength(1),
        Schema.isMaxLength(4),
      ),
    ),
    preserved_zones: optional(Schema.Array(RectTuple).check(Schema.isMaxLength(16))),
    reject_if_aggravated: optional(Schema.Boolean),
  }),
  prepare_ai_retouch_handoff: request('prepare_ai_retouch_handoff', {
    ...path,
    panel,
    zone_mm: RectTuple,
    provider: optional(Schema.Literals(aiRetouchProviders)),
    prompt: optional(boundedText(16000)),
    preserved_zones: preservedZones,
    black_is_metal: optional(Schema.Boolean),
  }),
  reinsert_ai_retouch: request('reinsert_ai_retouch', {
    ...path,
    panel,
    image_path: text,
    zone_mm: RectTuple,
    prompt: optional(boundedText(16000)),
    provider: optional(Schema.Literals(aiRetouchProviders)),
    threshold: optional(nullable(integer.check(Schema.isLessThanOrEqualTo(254)))),
    black_is_metal: optional(Schema.Boolean),
    preserved_zones: optional(Schema.Array(RectTuple).check(Schema.isMaxLength(16))),
    enforce_nominal_metal: optional(Schema.Boolean),
    reject_if_aggravated: optional(Schema.Boolean),
  }),
  repair_finding: request('repair_finding', {
    ...path,
    panel,
    code: text,
    position_mm: optional(Schema.Tuple([finite, finite])),
    preserved_zones: optional(Schema.Array(RectTuple).check(Schema.isMaxLength(16))),
  }),
  search_reinforcements: request('search_reinforcements', {
    ...path,
    panel,
    target_mm: optional(nullable(positive)),
    max_rounds: optional(integer.check(Schema.isLessThanOrEqualTo(6))),
    candidates_per_round: optional(integer.check(Schema.isLessThanOrEqualTo(12))),
    screen_mesh_mm: optional(positive),
    verify_mesh_mm: optional(positive),
    confirm_mesh_mm: optional(nullable(positive)),
    preserved_zones: optional(Schema.Array(RectTuple).check(Schema.isMaxLength(16))),
    max_added_mass_g: optional(nullable(positive)),
    max_bridge_length_mm: optional(nullable(positive)),
    solver: optional(solver),
    repair_findings: optional(Schema.Boolean),
  }),
  apply_correction: request('apply_correction', { ...path, proposal: text, preserved_zones: preservedZones }),
  undo: request('undo', { ...path, panel: optional(panel), preserved_zones: preservedZones }),
  redo: request('redo', { ...path, panel: optional(panel), preserved_zones: preservedZones }),
  adopt_recipe: request('adopt_recipe', path),
  recover_recipe: request('recover_recipe', path),
  evaluate_recipe: request('evaluate_recipe', path),
  add_recipe_step: recipeAdd,
  update_recipe_step: request('update_recipe_step', {
    ...step,
    parameters: optional(nullable(recipeParameters)),
    enabled: optional(nullable(Schema.Boolean)),
  }),
  duplicate_recipe_step: request('duplicate_recipe_step', step),
  preview_recipe_step: request('preview_recipe_step', step),
  designate_output: request('designate_output', step),
  undo_recipe: request('undo_recipe', { ...path, direction }),
  apply_recipe: request('apply_recipe', { ...path, panel: optional(panel), preserved_zones: preservedZones }),
};
export const WorkerRequest = Schema.Union(Object.values(RequestContracts));
export type WorkerOperation = keyof typeof RequestContracts;
