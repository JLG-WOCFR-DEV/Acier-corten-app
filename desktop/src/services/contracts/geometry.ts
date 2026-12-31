import { Schema } from 'effect';
import {
  boundedText,
  finite,
  integer,
  natural,
  nonnegative,
  nullable,
  optional,
  panel,
  point,
  positive,
  record,
  Settings,
  sha256,
  text,
} from './primitives.ts';

export const geometryStatus = Schema.Literals(['rejected', 'review_required', 'checked_in_supported_scope']);
export const manufacturingStatus = Schema.Literal('not_evaluated_supplier_profile_unconfirmed');
export const Finding = record({
  code: text,
  severity: Schema.Literals(['error', 'warning', 'info']),
  message: text,
  position_mm: optional(nullable(point)),
  // Extent of a group of gaps (x0, y0, x1, y1), with its count in evidence.
  cluster_bounds_mm: optional(Schema.Tuple([finite, finite, finite, finite])),
});
export const Metrics = record({
  metal_area_mm2: nonnegative,
  open_area_percent: finite.check(Schema.isBetween({ minimum: 0, maximum: 100 })),
  mass_kg: nonnegative,
  centroid_mm: optional(nullable(point)),
  cut_length_mm: nonnegative,
  metal_components: natural,
  holes: natural,
  closed_cut_contours: optional(natural),
  // Share of sight lines stopped per horizontal angle and height band (occlusion.py); absent from older analyses.
  occlusion: optional(
    record({
      angles_deg: Schema.Array(finite),
      occluded: Schema.Array(finite.check(Schema.isBetween({ minimum: 0, maximum: 1 }))),
      thickness_mm: positive,
      step_mm: positive,
      height_bands: optional(
        Schema.Array(
          record({
            bottom_mm: nonnegative,
            top_mm: positive,
            occluded_0_deg: finite.check(Schema.isBetween({ minimum: 0, maximum: 1 })),
            occluded_45_deg: finite.check(Schema.isBetween({ minimum: 0, maximum: 1 })),
          }),
        ),
      ),
    }),
  ),
});
export const dxfChecks = [
  'unit',
  'entities',
  'closed',
  'duplicates',
  'crossings',
  'topology',
  'box',
  'deviation',
  'layers',
  'direction',
] as const;
const DxfCheck = record({
  id: Schema.Literals(dxfChecks),
  // null: the file failed before this property could be read.
  passed: Schema.NullOr(Schema.Boolean),
  detail: text,
  position_mm: optional(Schema.Tuple([Schema.Number, Schema.Number])),
});
export const Roundtrip = record({
  passed: Schema.Boolean,
  symmetric_difference_mm2: nonnegative,
  boundary_deviation_mm: nonnegative,
  tolerance_mm: positive,
  topology_before: Schema.Tuple([natural, natural]),
  topology_after: Schema.Tuple([natural, natural]),
  // Older analyses compared the contours without naming each property of the file.
  checks: optional(Schema.Array(DxfCheck)),
});
const verdictStatus = Schema.Literals(['ok', 'review', 'blocked']);
const verdictSource = Schema.Literals(['confirmed', 'declared', 'default']);
export const verdictCriteria = ['cutting', 'stiffness', 'flatness', 'format', 'thickness', 'handling'] as const;
const VerdictLine = record({
  criterion: Schema.Literals(verdictCriteria),
  label: text,
  status: verdictStatus,
  status_label: text,
  source: verdictSource,
  source_text: text,
  finding_indices: Schema.Array(natural),
  codes: Schema.Array(text),
  detail: Schema.String,
});
/** Per-criterion verdict (verdict.py): six lines, the worst one decides, sources cited. */
export const Verdict = record({
  schema_version: Schema.Literal(1),
  status: verdictStatus,
  label: text,
  source: verdictSource,
  criteria: Schema.Array(VerdictLine).check(
    Schema.makeFilter(
      (lines) =>
        lines.length === verdictCriteria.length && lines.every((line, i) => line.criterion === verdictCriteria[i]),
    ),
  ),
});
export const geometryFields = {
  geometry_status: geometryStatus,
  manufacturing_status: manufacturingStatus,
  mechanical_status: Schema.Literal('not_evaluated'),
  metrics: Metrics,
  findings: Schema.Array(Finding),
  limitations: Schema.Array(Schema.String),
  // Older analyses predate the per-criterion verdict; geometry_status stays for them.
  verdict: optional(Verdict),
};
export const GeometryAnalysis = record(geometryFields);
export const PanelReport = record({
  ...geometryFields,
  index: panel,
  geometry_sha256: optional(sha256),
  preview_svg: text,
  report_path: Schema.String,
  dxf_roundtrip: optional(Roundtrip),
  dxf_file: optional(text),
  dxf_sha256: optional(sha256),
  export_purpose: optional(Schema.Literal('review_only_not_approved_for_manufacturing')),
});

export const Bridge = Schema.Struct({
  start: point,
  end: point,
  width_mm: positive,
  center: optional(point),
  radius_mm: optional(positive),
  amount_mm: optional(positive),
});
export const Thicken = Schema.Struct({
  center: point,
  radius_mm: positive,
  amount_mm: positive,
  start: optional(point),
  end: optional(point),
  width_mm: optional(positive),
});
export const RemoveHole = Schema.Struct({
  center: point,
  start: optional(point),
  end: optional(point),
  width_mm: optional(positive),
  radius_mm: optional(positive),
  amount_mm: optional(positive),
});
export const Simplify = Schema.Struct({ tolerance_mm: positive });
export const BridgeGroup = Schema.Struct({
  // Empty only when every island was a speck: the group then removes them and links nothing.
  bridges: Schema.Array(Bridge).check(Schema.isMaxLength(64)),
  specks: optional(Schema.Struct({ area_mm2: positive, count: natural })),
});
export const RectTuple = Schema.Tuple([nonnegative, nonnegative, positive, positive]);
const polygonArea = (pts: readonly (readonly [number, number])[]) => {
  let twice = 0;
  for (let i = 0; i < pts.length; i++) {
    const [x1, y1] = pts[i];
    const [x2, y2] = pts[(i + 1) % pts.length];
    twice += x1 * y2 - x2 * y1;
  }
  return Math.abs(twice) / 2;
};
export const PolygonZone = Schema.Array(Schema.Tuple([nonnegative, nonnegative])).check(
  Schema.isMinLength(3),
  Schema.isMaxLength(64),
  Schema.makeFilter((pts) => polygonArea(pts) > 1e-6),
);
export const PreservedZone = Schema.Union([RectTuple, PolygonZone]);
export const PreservedZones = Schema.Array(PreservedZone).check(Schema.isMaxLength(16));
export const ReinforceJunction = Schema.Struct({
  zone_mm: RectTuple,
  fillet_radius_mm: positive.check(Schema.isBetween({ minimum: 0.5, maximum: 25 })),
  fill_mm: optional(nullable(RectTuple)),
  preserved_zones: optional(PreservedZones),
  reject_if_aggravated: optional(Schema.Boolean),
});
export const aiRetouchProviders = ['chatgpt_image', 'comfyui', 'manual'] as const;
export const AiRetouch = Schema.Struct({
  zone_mm: RectTuple,
  source_sha256: sha256,
  provider: Schema.Literals(aiRetouchProviders),
  threshold: optional(natural.check(Schema.isLessThanOrEqualTo(254))),
  black_is_metal: Schema.Boolean,
  preserved_zones: optional(PreservedZones),
  enforce_nominal_metal: Schema.Boolean,
  reject_if_aggravated: Schema.Boolean,
});
/** The drawing traced again from the image a mask project keeps (`mask_trace.py`). */
const Retrace = Schema.Struct({
  image_sha256: sha256,
  /** Corrections made since the image was traced: they leave the drawing. */
  corrections: natural,
  cleaned_detail_mm: nullable(positive),
});
export const AiRetouchScale = record({
  width_mm: positive,
  height_mm: positive,
  aspect_ratio: positive,
  recommended_pixels: Schema.Tuple([integer, integer]),
  recommended_px_per_mm: positive,
  actual_pixels: nullable(Schema.Tuple([integer, integer])),
  actual_px_per_mm: nullable(positive),
  polarity: Schema.Literals(['black_is_metal', 'white_is_metal']),
});
export const AiRetouchOutboundDisclosure = record({
  automatic_upload: Schema.Literal(false),
  mode: Schema.Literals(['external_manual', 'local_manual']),
  summary: text,
  would_leave_machine: Schema.Array(text),
  stays_local: Schema.Array(text),
  offline_fallback_note: text,
});
export const AiRetouchHandoff = record({
  schema_version: Schema.Literal(1),
  purpose: Schema.Literal('ai_retouch_handoff_preview'),
  base_revision: text,
  panel,
  provider: Schema.Literals(aiRetouchProviders),
  composition_scope_note: text,
  template_svg: text,
  mask_svg: text,
  zone_mm: RectTuple,
  preserved_zones: PreservedZones,
  allowed_area_mm2: positive,
  scale: AiRetouchScale,
  outbound_disclosure: AiRetouchOutboundDisclosure,
});
export const AiRetouchArchiveCheck = record({
  proposal_id: text,
  provider: Schema.Literals(aiRetouchProviders),
  created_utc: Schema.String,
  source_name: Schema.String,
  source_sha256: nullable(sha256),
  geometry_sha256: nullable(sha256),
  status: Schema.Literals(['verified', 'missing', 'mismatch']),
  detail: text,
  is_active: Schema.Boolean,
});
export const RetouchArchiveSummary = record({
  archive_path: text,
  source_sha256: sha256,
  brief_sha256: nullable(sha256),
  provider: Schema.Literals(aiRetouchProviders),
  discarded_outside_drift_mm2: nonnegative,
  nominal_restored_mm2: nonnegative,
  seam_restored_mm2: optional(nonnegative),
  tracing_threshold: nullable(natural.check(Schema.isLessThanOrEqualTo(254))),
  pixels: nullable(Schema.Tuple([integer, integer])),
  traced_pixels: nullable(Schema.Tuple([integer, integer])),
  template_svg: optional(text),
  mask_svg: optional(text),
  scale: optional(AiRetouchScale),
});
export const ReinforcementStep = Schema.Union([
  Schema.Struct({
    kind: Schema.Literal('bridge'),
    points: Schema.Array(point).check(Schema.isMinLength(2), Schema.isMaxLength(8)),
    width_mm: positive,
    fillet_radius_mm: nonnegative.check(Schema.isLessThanOrEqualTo(25)),
  }),
  Schema.Struct({
    kind: Schema.Literal('fillet'),
    center: point,
    radius_mm: positive,
    fillet_radius_mm: positive.check(Schema.isBetween({ minimum: 0.5, maximum: 25 })),
  }),
  Schema.Struct({ kind: Schema.Literal('thicken'), center: point, radius_mm: positive, amount_mm: positive }),
  Schema.Struct({
    kind: Schema.Literal('offset'),
    amount_mm: positive.check(Schema.isLessThanOrEqualTo(3)),
  }),
  Schema.Struct({ kind: Schema.Literal('fill'), point }),
]);
export const ReinforcementSet = Schema.Struct({
  steps: Schema.Array(ReinforcementStep).check(Schema.isMinLength(1), Schema.isMaxLength(16)),
  preserved_zones: optional(PreservedZones),
});
const ReinforcementRun = record({
  label: text,
  mesh_mm: positive,
  max_displacement_mm: nonnegative,
  mass_kg: nullable(nonnegative),
  run_sha256: sha256,
  directory: nullable(text),
});
const codes = Schema.Array(text);
// Stiffness rounds and cutting repairs share one candidate shape; only repairs report findings.
const ReinforcementRound = record({
  round: integer,
  candidates: Schema.Array(
    record({
      label: text,
      description: text,
      step: ReinforcementStep,
      status: Schema.Literals(['screened', 'checked', 'rejected', 'failed']),
      reason: nullable(Schema.String),
      findings_after: optional(nullable(codes)),
      max_displacement_mm: nullable(nonnegative),
      added_area_mm2: nullable(finite),
    }),
  ),
  accepted: nullable(text),
});
/** One finding repaired by the cutting analysis alone (repair_finding): no deflection is claimed. */
export const FindingRepairReport = record({
  schema_version: Schema.Literal(1),
  code: text,
  position_mm: nullable(point),
  findings_before: codes,
  findings_after: codes,
  chosen: text,
  lifted: Schema.Boolean,
  candidates: Schema.Array(record({ description: text, step: ReinforcementStep, reason: nullable(text) })),
  elapsed_seconds: nonnegative,
  notice: text,
});
/** One distinct answer of a search (G4), and why it would be set aside (G5). */
const ReinforcementSolution = record({
  name: text,
  status: Schema.Literals(['calculated', 'to_calculate']),
  reason: nullable(text),
  /** null: the search's own proposal, or an answer that has none. */
  proposal_id: nullable(text),
  roles: Schema.Array(Schema.Literals(['min_deflection', 'short_link', 'min_mass'])),
  descriptions: Schema.Array(text),
  deflection_mm: nullable(nonnegative),
  improvement_percent: nullable(finite),
  mesh_mm: nullable(positive),
  checked_meshes: natural,
  added_mass_g: nonnegative,
  visible_length_mm: nonnegative,
  added_cut_mm: finite,
  mass_kg: positive,
  findings: codes,
  new_findings: codes,
  excluded: Schema.Array(text),
  beaten_by: Schema.Array(text),
  two_people: Schema.Boolean,
});
export const ReinforcementSearchReport = record({
  solutions: optional(Schema.Array(ReinforcementSolution).check(Schema.isMinLength(1), Schema.isMaxLength(3))),
  max_bridge_length_mm: optional(nullable(positive)),
  alternatives_admitted_mm: optional(nullable(nonnegative)),
  schema_version: Schema.Literal(1),
  solver: Schema.Literals(['aster', 'calculix']),
  screen_mesh_mm: positive,
  verify_meshes_mm: Schema.Array(positive).check(Schema.isMinLength(1), Schema.isMaxLength(2)),
  target_mm: nullable(positive),
  baseline_screen_mm: nonnegative,
  baseline_peak_svg_mm: point,
  final_screen_mm: nonnegative,
  rounds: Schema.Array(ReinforcementRound),
  verification: Schema.Array(
    record({
      mesh_mm: positive,
      baseline_mm: nonnegative,
      final_mm: nonnegative,
      improvement_percent: finite,
      baseline_peak_svg_mm: point,
      final_peak_svg_mm: point,
      baseline_run: nullable(ReinforcementRun),
      final_run: nullable(ReinforcementRun),
    }),
  ),
  meets_target: nullable(Schema.Boolean),
  stop_reason: Schema.Literals(['target_reached', 'no_gain', 'no_candidate', 'max_rounds']),
  repair: optional(
    record({
      allowed_mm: positive,
      findings_before: codes,
      findings_after: codes,
      rounds: Schema.Array(ReinforcementRound),
      stop_reason: Schema.Literals(['resolved', 'no_improvement', 'max_rounds']),
    }),
  ),
  added_area_mm2: nonnegative,
  added_mass_g: nonnegative,
  elapsed_seconds: nonnegative,
  capacity: optional(
    record({
      requested: integer,
      batches: Schema.Array(
        record({
          mesh_mm: positive,
          wanted: integer,
          slots: integer,
          reduced_by: nullable(Schema.Literals(['memory', 'processors', 'unknown_memory'])),
          run_mb: nonnegative,
          available_mb: nullable(nonnegative),
        }),
      ),
      reduced: Schema.Boolean,
      repeated_alone: Schema.Array(record({ label: text, resource: Schema.Literals(['memory', 'time']) })),
    }),
  ),
  notice: text,
  reused_runs: optional(natural),
  work_directory: text,
  mesh_plan: optional(
    record({
      metal_area_mm2: nonnegative,
      used_mm: record({ screen: positive, verify: positive, confirm: optional(positive) }),
      adjustments: Schema.Array(record({ stage: Schema.Literals(['screen', 'verify', 'confirm']), message: text })),
    }),
  ),
});
export const JunctionSummary = record({
  mass_delta_g: finite,
  cut_length_delta_mm: finite,
  outside_zone_change_mm2: nonnegative,
  preserved_change_mm2: nonnegative,
  preserved_zones_intact: Schema.Boolean,
  target_findings_before: natural,
  target_findings_after: natural,
  errors_before: natural,
  errors_after: natural,
  new_findings: Schema.Record(Schema.String, integer),
  resolved_findings: Schema.Record(Schema.String, integer),
  aggravates_target: Schema.Boolean,
});
export const correctionFields = {
  bridge: Bridge,
  thicken: Thicken,
  remove_hole: RemoveHole,
  simplify_contours: Simplify,
  bridge_group: BridgeGroup,
  reinforce_junction: ReinforceJunction,
  ai_retouch: AiRetouch,
  reinforcement_set: ReinforcementSet,
};
export const correction = Schema.Literals([
  'bridge',
  'thicken',
  'remove_hole',
  'simplify_contours',
  'bridge_group',
  'reinforce_junction',
  'ai_retouch',
  'reinforcement_set',
]);
export const CorrectionParameters = Schema.Union([
  Bridge,
  Thicken,
  RemoveHole,
  Simplify,
  BridgeGroup,
  ReinforceJunction,
  AiRetouch,
  ReinforcementSet,
]);

const changeMetrics = record({
  boundary_deviation_mm: nonnegative,
  vertices_before: natural,
  vertices_after: natural,
  difference_fraction_of_metal: nonnegative,
});
const previewFields = {
  schema_version: Schema.Literal(1),
  base_revision: text,
  change_metrics: changeMetrics,
  panel,
  difference_area_mm2: nonnegative,
  added_metal_mm2: nonnegative,
  removed_metal_mm2: nonnegative,
  before: GeometryAnalysis,
  after: GeometryAnalysis,
  preview_svg: text,
  added_svg: Schema.String,
  removed_svg: Schema.String,
  preserved_zones: optional(PreservedZones),
};
/** Best screened geometry of a running search. It carries no proposal id: nothing can apply it. */
export const SearchPreview = record({
  purpose: Schema.Literal('screening_not_verified'),
  panel,
  base_revision: text,
  steps: integer,
  description: text,
  mesh_mm: positive,
  start_mm: nonnegative,
  max_displacement_mm: nonnegative,
  after: GeometryAnalysis,
  preview_svg: text,
  added_svg: Schema.String,
  removed_svg: Schema.String,
});
const variants = <F extends Schema.Struct.Fields>(fields: F) =>
  Schema.Union([
    record({ ...fields, operation: Schema.Literal('bridge'), parameters: Bridge }),
    record({ ...fields, operation: Schema.Literal('thicken'), parameters: Thicken }),
    record({ ...fields, operation: Schema.Literal('remove_hole'), parameters: RemoveHole }),
    record({ ...fields, operation: Schema.Literal('simplify_contours'), parameters: Simplify }),
    record({ ...fields, operation: Schema.Literal('bridge_group'), parameters: BridgeGroup }),
    record({ ...fields, operation: Schema.Literal('retrace'), parameters: Retrace }),
    record({
      ...fields,
      operation: Schema.Literal('reinforce_junction'),
      parameters: ReinforceJunction,
      junction_summary: optional(JunctionSummary),
    }),
    record({
      ...fields,
      operation: Schema.Literal('ai_retouch'),
      parameters: AiRetouch,
      junction_summary: optional(JunctionSummary),
      retouch_archive: optional(RetouchArchiveSummary),
    }),
    record({
      ...fields,
      operation: Schema.Literal('reinforcement_set'),
      parameters: ReinforcementSet,
      reinforcement_search: optional(ReinforcementSearchReport),
      finding_repair: optional(FindingRepairReport),
    }),
  ]);
export const CorrectionPreview = variants({
  ...previewFields,
  purpose: Schema.Literal('transient_preview_not_a_revision'),
  persisted: Schema.Literal(false),
});
const proposalFields = {
  ...previewFields,
  id: text,
  base_source_sha256: sha256,
  geometry_sha256: sha256,
  purpose: Schema.Literal('proposal_only_not_applied'),
};
export const CorrectionProposal = variants(proposalFields);
/** The stiffest answer, with the other distinct ones: each is a proposal that applies on its own. */
export const SearchProposal = variants({
  ...proposalFields,
  alternatives: optional(Schema.Array(CorrectionProposal).check(Schema.isMaxLength(2))),
});
export const JunctionVariant = record({
  label: text,
  fillet_radius_mm: positive,
  status: Schema.Literals(['proposed', 'rejected']),
  proposal: nullable(CorrectionProposal),
  error: nullable(text),
});
export const JunctionVariants = record({
  schema_version: Schema.Literal(1),
  purpose: Schema.Literal('junction_variants_comparison'),
  base_revision: text,
  panel,
  zone_mm: RectTuple,
  original: GeometryAnalysis,
  variants: Schema.Array(JunctionVariant).check(Schema.isMinLength(1), Schema.isMaxLength(4)),
});
const unitFraction = finite.check(Schema.isBetween({ minimum: 0, maximum: 1 }));
const privacySituation = {
  name: text,
  observer_distance_mm: positive,
  observer_eye_mm: positive,
  /** From the middle of the assembly, positive towards the right of the drawing. */
  observer_offset_mm: finite,
  /** Length walked along the screen, centred on the offset: the worst place counts. */
  walk_mm: nonnegative,
  target_distance_mm: positive,
  /** null: as wide as the assembly. */
  target_width_mm: nullable(positive),
  target_bottom_mm: nonnegative,
  target_top_mm: positive,
  target_offset_mm: finite,
  limit: nullable(
    record({
      sense: Schema.Literals(['at_most', 'at_least']),
      visible_percent: finite.check(Schema.isBetween({ minimum: 0, maximum: 100 })),
      tolerance_points: finite.check(Schema.isBetween({ minimum: 0, maximum: 50 })),
    }),
  ),
};
const privacyInstallation = { post_width_mm: nonnegative, ground_clearance_mm: nonnegative };
const situations = <S extends Schema.Top>(row: S) =>
  Schema.Array(row).check(Schema.isMinLength(1), Schema.isMaxLength(8));
export const PrivacyNeed = record({ ...privacyInstallation, situations: situations(record(privacySituation)) });
/** The overall verdict (verdict.py), wind and sheet included; `geometryStatus` only knows the cut. */
const overallVerdict = record({ status: Schema.Literals(['ok', 'review', 'blocked']), label: text });
export const PrivacyVariantKind = Schema.Literals(['shrink', 'bars', 'close']);
const percentage = finite.check(Schema.isBetween({ minimum: 0, maximum: 100 }));
/** Roadmap E5: metal added only where the target is seen, or what no drawing can hide. */
export const PrivacyVariants = record({
  schema_version: Schema.Literal(1),
  purpose: Schema.Literal('privacy_variants_not_applied'),
  base_revision: text,
  /** The situations not held that the variants must hold. */
  wanted: Schema.Array(text).check(Schema.isMinLength(1), Schema.isMaxLength(8)),
  assembly_mm: point,
  /** Where the target is seen through each panel, in the coordinates of the assembly. */
  bands_mm: Schema.Array(Schema.Tuple([finite, finite, finite, finite])),
  limiting: nullable(
    record({
      name: text,
      visible_percent: percentage,
      limit_percent: percentage,
      through_gap_percent: percentage,
      around_frame_percent: percentage,
      through_cutout_percent: percentage,
    }),
  ),
  variants: Schema.Array(
    record({
      kind: PrivacyVariantKind,
      label: text,
      parameters: record({
        margin_mm: optional(positive),
        bar_mm: optional(positive),
        pitch_mm: optional(positive),
        closed: optional(natural),
      }),
      openings_changed: natural,
      mass_delta_kg: finite,
      cut_length_delta_mm: finite,
      added_metal_mm2: finite,
      verdict: overallVerdict,
      /** A blocking one leaves a rule or another need unmet once the variant is applied. */
      conflicts: Schema.Array(record({ message: text, blocking: Schema.Boolean })),
      situations: situations(
        record({
          name: text,
          verdict: Schema.Literals(['undefined', 'met', 'review', 'missed']),
          before_percent: percentage,
          after_percent: percentage,
        }),
      ),
      assembly_svg: text,
    }),
  ).check(Schema.isMaxLength(3)),
  refused: Schema.Array(record({ kind: PrivacyVariantKind, label: text, reason: text })),
});
const lock = {
  panel: nullable(panel),
  kind: Schema.Literals(['hole', 'reserve', 'zone']),
  rect_mm: RectTuple,
  x: Schema.Literals(['left', 'center', 'right']),
  y: Schema.Literals(['top', 'center', 'bottom']),
  position_mm: nullable(point),
};
const formatMode = Schema.Literals(['redistribute', 'crop']);
const series = {
  layout: Schema.Literals(['repeat', 'mirror', 'panorama']),
  panels: integer.check(Schema.isBetween({ minimum: 2, maximum: 3 })),
  source_panel: panel,
  post_width_mm: nonnegative,
  play_mm: nonnegative,
  reading: Schema.Literals(['left_to_right', 'right_to_left']),
  anchor: Schema.Literals(['top', 'center', 'bottom']),
};
/** Roadmap E4: one drawing over a row of panels. */
const SeriesAdaptation = record({ series: record(series) });
/** Roadmap E3: the drawing on another format. Without `locks`, the engine proposes them. */
const AnotherFormat = record({
  width_mm: positive,
  height_mm: positive,
  mode: formatMode,
  locks: optional(Schema.Array(record(lock)).check(Schema.isMaxLength(64))),
});
export const FormatAdaptation = Schema.Union([AnotherFormat, SeriesAdaptation]);
const edges = record({ left: finite, top: finite, right: finite, bottom: finite });
const formatFigures = record({
  metal_area_mm2: nonnegative,
  mass_kg: nonnegative,
  cut_length_mm: nonnegative,
  geometry_status: geometryStatus,
  verdict: overallVerdict,
  findings: Schema.Array(record({ code: text, severity: text, message: text, blocking: Schema.Boolean })),
});
export const FormatPreview = record({
  schema_version: Schema.Literal(1),
  purpose: Schema.Literal('format_preview_not_applied'),
  base_revision: text,
  mode: formatMode,
  before_mm: point,
  after_mm: point,
  applicable: Schema.Boolean,
  assembly_svg: optional(text),
  series: optional(
    record({
      ...series,
      gap_mm: nonnegative,
      assembly_width_mm: positive,
      pieces: Schema.Array(record({ mark: text, panel, same_as: nullable(text) })),
    }),
  ),
  locks: Schema.Array(
    record({
      ...lock,
      new_rect_mm: Schema.Tuple([finite, finite, finite, finite]),
      problem: nullable(Schema.Literals(['outside', 'overlap'])),
      edges_before_mm: edges,
      edges_after_mm: edges,
      clearance_before_mm: nullable(nonnegative),
      clearance_after_mm: nullable(nonnegative),
    }),
  ),
  panels: Schema.Array(
    record({
      panel,
      before: formatFigures,
      after: nullable(formatFigures),
      before_svg: text,
      after_svg: nullable(text),
      drawing: nullable(
        record({
          frame_before_mm: nullable(edges),
          frame_after_mm: nullable(edges),
          scale: positive,
          cut_openings: natural,
          dropped_openings: natural,
          merged_openings: natural,
        }),
      ),
    }),
  ),
});
const privacyVerdict = Schema.Literals(['undefined', 'met', 'review', 'missed']);
export const PrivacyMeasurement = record({
  current: Schema.Boolean,
  stale_reason: nullable(text),
  revision_id: text,
  measured_utc: text,
  verdict: privacyVerdict,
  /** Index of the situation that decides; the figures below are its own. */
  least_favourable: natural,
  ...privacyInstallation,
  situations: situations(
    record({
      ...privacySituation,
      verdict: privacyVerdict,
      margin_points: nullable(finite),
      visible_fraction: unitFraction,
      breakdown: record({
        blocked_by_metal: unitFraction,
        through_cutout: unitFraction,
        through_gap: unitFraction,
        around_frame: unitFraction,
      }),
      by_panel: Schema.Array(
        record({
          panel,
          metal_ratio: unitFraction,
          target_share: unitFraction,
          visible_fraction: nullable(unitFraction),
        }),
      ),
      seen_from_offset_mm: finite,
    }),
  ),
  visible_fraction: unitFraction,
  occluded_fraction: unitFraction,
  metal_ratio: unitFraction,
  scene: Schema.Record(Schema.String, Schema.Json),
}).check(Schema.makeFilter((value) => value.least_favourable < value.situations.length));

export const CuttingSpec = Schema.Struct({
  protected_zones: optional(
    Schema.Array(Schema.Tuple([nonnegative, nonnegative, positive, positive])).check(Schema.isMaxLength(16)),
  ),
  stock_reference: Schema.optional(text.check(Schema.isMaxLength(120))),
  width_mm: positive,
  height_mm: positive,
  thickness_mm: positive,
  bridge_mm: positive,
  hole_mm: positive,
  border_mm: positive,
  tolerance_mm: positive,
  process: Schema.Literals(['laser', 'plasma', 'to_confirm']),
  material: text.check(Schema.isMaxLength(120)),
  supplier: text.check(Schema.isMaxLength(120)),
}).check(
  Schema.makeFilter(
    (value) =>
      Math.max(value.bridge_mm, value.hole_mm, value.border_mm) * 2 < Math.min(value.width_mm, value.height_mm) &&
      value.tolerance_mm <= Math.min(value.width_mm, value.height_mm) / 100,
  ),
);
export const SvgText = text.check(Schema.makeFilter((value) => new TextEncoder().encode(value).length <= 300_000));
export const SvgCheck = record({
  ...geometryFields,
  preview_svg: SvgText,
  source_sha256: sha256,
  settings: Settings,
  spec: CuttingSpec,
});
export const LocalDesignArchive = Schema.Struct({
  selected: natural,
  edited: optional(Schema.Boolean),
  prompt: optional(boundedText(16000)),
  target: positive,
  tolerance: positive,
  candidates: Schema.Array(
    Schema.Struct({
      variant: integer,
      attempt: integer,
      model: boundedText(120),
      raw: boundedText(32000),
      model_output: optional(boundedText(32000)),
      seconds: nonnegative,
    }),
  ).check(Schema.isMaxLength(4)),
});
const arbitrationValues = Schema.Struct({
  target_percent: positive.check(Schema.isLessThan(100)),
  tolerance_points: positive.check(Schema.isLessThanOrEqualTo(25)),
  min_open_percent: finite.check(Schema.isBetween({ minimum: 0, maximum: 100 })),
});
export const BriefArbitration = Schema.Struct({
  schema_version: Schema.Literal(1),
  code: Schema.Literal('open_area_conflict'),
  choice: Schema.Literals(['adjust_target', 'explore_study']),
  author: boundedText(120),
  reason: boundedText(1000),
  decided_utc: boundedText(64),
  before: arbitrationValues,
  after: arbitrationValues,
  unit: Schema.Literal('%'),
  rule_reference: Schema.Struct({
    rule: Schema.Literal('open_area'),
    status: Schema.Literals(['provisional', 'confirmed']),
    max_open_percent: positive.check(Schema.isLessThan(100)),
    source: boundedText(200),
  }),
  scope_key: boundedText(300),
});
export const CuttingResume = record({
  generation: optional(LocalDesignArchive),
  arbitration: optional(BriefArbitration),
  svg: SvgText,
  spec: CuttingSpec,
  description: boundedText(2000),
  saved_prompt: text,
  revision: text,
  settings_changed: Schema.Boolean,
  source_changed: Schema.Boolean,
});

export const PatternParameters = Schema.Struct({
  kind: Schema.Literals(['rounds', 'slots', 'foliage']),
  margin_mm: positive,
  pitch_mm: positive,
  orientation_deg: finite.check(Schema.isBetween({ minimum: 0, maximum: 180 })),
  columns: integer,
  rows: integer,
  radius_mm: optional(positive),
  slot_length_mm: optional(nonnegative),
  motif: optional(nullable(Schema.Literals(['leaves', 'fronds']))),
  leaf_length_mm: optional(nullable(positive)),
  leaf_width_mm: optional(nullable(positive)),
  row_pitch_mm: optional(nullable(positive)),
  stagger: optional(Schema.Boolean),
  gradient: optional(
    Schema.Struct({
      enabled: Schema.Boolean,
      axis: optional(nullable(Schema.Literals(['x', 'y']))),
      radius_min_mm: optional(positive),
      radius_max_mm: optional(positive),
      scale_min: optional(positive),
      scale_max: optional(positive),
    }),
  ),
  generator_version: optional(Schema.Literal(1)),
  rule: optional(Schema.Literal('provisional_workshop')),
}).check(
  Schema.makeFilter((value) => {
    const gradient = value.gradient;
    if (gradient?.enabled && gradient.axis == null) return false;
    if (value.kind === 'foliage')
      return (
        value.motif != null &&
        value.leaf_length_mm != null &&
        value.leaf_width_mm != null &&
        value.row_pitch_mm != null &&
        (!gradient?.enabled ||
          (gradient.scale_min != null && gradient.scale_max != null && gradient.scale_max >= gradient.scale_min))
      );
    return (
      (value.kind !== 'slots' || value.slot_length_mm != null) &&
      (gradient?.enabled
        ? gradient.radius_min_mm != null &&
          gradient.radius_max_mm != null &&
          gradient.radius_max_mm >= gradient.radius_min_mm
        : value.radius_mm != null)
    );
  }),
);

export const compositionFamilies = ['bamboo', 'branches', 'foliage', 'waves', 'lattice'] as const;
const compositionLayouts = [
  'offcenter_grove',
  'vertical_curtain',
  'diagonal_opening',
  'single_trunk',
  'twin_trees',
  'continuous_canopy',
  'lower_masses',
  'sparse_canopy',
  'light_clearings',
  'slow_swell',
  'dual_rhythm',
  'oblique_ribbons',
  'regular_grid',
  'local_gradient',
  'direction_shift',
] as const;

const compositionBaseFields = {
  family: optional(Schema.Literals(compositionFamilies)),
  generator_version: optional(Schema.Literals([1, 2])),
  seed: optional(natural),
  layout: optional(Schema.Literals(compositionLayouts)),
  cane_count: optional(integer.check(Schema.isBetween({ minimum: 2, maximum: 8 }))),
  cane_width_mm: optional(positive),
  cluster_bias: optional(finite.check(Schema.isBetween({ minimum: -1, maximum: 1 }))),
  twig_width_mm: optional(positive),
  leaf_length_mm: optional(positive),
  leaf_width_mm: optional(positive),
  node_step_mm: optional(positive),
  dense_band: optional(Schema.Literals(['none', 'bottom', 'center', 'top'])),
  opening_zone: optional(nullable(RectTuple)),
  opening_mode: optional(Schema.Literals(['leafless', 'clear'])),
  border_mm: optional(positive),
  binding_heights_ratio: optional(
    Schema.Array(positive.check(Schema.isBetween({ minimum: 0.15, maximum: 0.85 }))).check(
      Schema.isMinLength(1),
      Schema.isMaxLength(4),
    ),
  ),
  binding_width_mm: optional(positive),
  locked_zones: optional(Schema.Array(RectTuple).check(Schema.isMaxLength(16))),
  source_links: optional(
    Schema.Struct({
      brief_sha256: optional(sha256),
      source_sha256: optional(sha256),
      ai_archive_sha256: optional(sha256),
      deterministic: optional(Schema.Boolean),
    }),
  ),
};

const CompositionBaseParameters = Schema.Struct(compositionBaseFields);

export const CompositionParameters = Schema.Struct({
  ...compositionBaseFields,
  combine: optional(
    Schema.Struct({
      top: CompositionBaseParameters,
      bottom: CompositionBaseParameters,
      split_y_ratio: optional(finite.check(Schema.isBetween({ minimum: 0.25, maximum: 0.75 }))),
      seam_width_mm: optional(positive),
    }),
  ),
});

const signedInt = finite.check(Schema.isInt());

export const CompositionConsequences = record({
  metal_ratio_delta: finite,
  mass_delta_kg: finite,
  piercings_delta: signedInt,
  cut_length_delta_mm: finite,
  findings_delta: signedInt,
  modified_area_mm2: nonnegative,
  modified_area_percent: finite.check(Schema.isBetween({ minimum: 0, maximum: 100 })),
  modified_bands: Schema.Array(Schema.Literals(['bas', 'centre', 'haut'])),
  modified_bbox_mm: nullable(RectTuple),
});

export const CompositionSeamSummary = record({
  seam_y_mm: positive,
  seam_width_mm: positive,
  keep_band: Schema.Literals(['bottom', 'top']),
  split_y_ratio: finite.check(Schema.isBetween({ minimum: 0.25, maximum: 0.75 })),
  pruned_fragments: natural,
  filled_seam_pinholes: natural,
  connected_to_frame: Schema.Boolean,
  disconnected_finding: Schema.Boolean,
});

const compositionCardFields = {
  svg: text,
  metal_ratio: unitFraction,
  open_area_percent: finite.check(Schema.isBetween({ minimum: 0, maximum: 100 })),
  mass_kg: nonnegative,
  cut_length_mm: nonnegative,
  closed_contours: natural,
  findings_count: natural,
  findings_codes: Schema.Array(text),
  band_metal_ratios: Schema.Tuple([unitFraction, unitFraction, unitFraction]),
  normalized_sha256: sha256,
};

export const CompositionVariantCard = record({
  id: text,
  label: text,
  layout: Schema.Literals(compositionLayouts),
  seed: natural,
  parameters: CompositionParameters,
  ...compositionCardFields,
  silhouette_distance: unitFraction,
  band_deltas: Schema.Tuple([finite, finite, finite]),
  consequences_vs_original: optional(CompositionConsequences),
  opening_mode: optional(Schema.Literals(['leafless', 'clear'])),
  opening_zone_metal_mm2: optional(nonnegative),
  duration_ms: nonnegative,
});

export const CompositionRejected = record({
  id: text,
  label: text,
  layout: Schema.Literals(compositionLayouts),
  seed: natural,
  category: Schema.Literals(['constraint', 'duplicate_fingerprint', 'duplicate_silhouette', 'cap_reached']),
  reason: text,
  duration_ms: nonnegative,
  silhouette_distance: optional(unitFraction),
  normalized_sha256: optional(sha256),
});

const studyArbitrationSummary = record({
  choice: Schema.Literal('explore_study'),
  author: Schema.String,
  reason: Schema.String,
  max_open_percent: optional(nullable(positive)),
});

export const CompositionVariants = record({
  schema_version: Schema.Literal(1),
  purpose: Schema.Literal('composition_variants_comparison'),
  base_revision: text,
  panel,
  panel_width_mm: positive,
  panel_height_mm: positive,
  thickness_mm: positive,
  density_kg_m3: optional(positive),
  original: record(compositionCardFields),
  variants: Schema.Array(CompositionVariantCard).check(Schema.isMaxLength(2)),
  rejected: Schema.Array(CompositionRejected),
  tried_count: natural,
  total_duration_ms: nonnegative,
  dedup_thresholds: record({
    silhouette_min_distance: unitFraction,
    clear_opening_area_tolerance_mm2: nonnegative,
  }),
  dense_zone_note: optional(text),
  preserved_zones: optional(PreservedZones),
  study_arbitration: optional(studyArbitrationSummary),
  scope_fingerprint: sha256,
});

export const CompositionVariantDerivation = record({
  schema_version: Schema.Literal(1),
  purpose: Schema.Literal('composition_variant_derivation'),
  action: Schema.Literals(['vary_rhythm', 'combine_band']),
  base_revision: text,
  panel,
  panel_width_mm: positive,
  panel_height_mm: positive,
  thickness_mm: positive,
  density_kg_m3: positive,
  variant: CompositionVariantCard,
  consequences_vs_source: CompositionConsequences,
  consequences_vs_partner: optional(CompositionConsequences),
  seam_summary: optional(CompositionSeamSummary),
  preserved_zones: optional(PreservedZones),
  study_arbitration: optional(studyArbitrationSummary),
  scope_fingerprint: sha256,
});

export const CompositionProvenance = record({
  source: text,
  rights: Schema.Literals(['internal_project', 'reusable_library', 'client_restricted']),
  client_asset_consent: Schema.Boolean,
  client_file_excluded: Schema.Literal(true),
  provider: text,
  generator_version: Schema.Literals([1, 2]),
  duration_ms: nonnegative,
  known_cost_eur: nullable(nonnegative),
  attempts: integer,
});

export const CompositionLibraryEntry = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('CompositionLibraryEntry'),
  id: text,
  title: text,
  saved_utc: text,
  family: Schema.Literals(compositionFamilies),
  layout: Schema.Literals(compositionLayouts),
  parameters: CompositionParameters,
  dimensions_mm: Schema.Tuple([positive, positive]),
  thickness_mm: positive,
  metal_ratio: unitFraction,
  open_area_percent: finite.check(Schema.isBetween({ minimum: 0, maximum: 100 })),
  normalized_sha256: sha256,
  svg_sha256: sha256,
  provenance: CompositionProvenance,
  integrity: Schema.Literals(['verified', 'missing', 'mismatch']),
  preview_svg: nullable(text),
});

export const CompositionLibrary = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('CompositionLibrary'),
  directory: text,
  entries: Schema.Array(CompositionLibraryEntry),
});
