import { Schema } from 'effect';
import {
  execution,
  finite,
  integer,
  LoadsInput,
  MaterialInput,
  MeshInput,
  natural,
  nonnegative,
  nullable,
  numerical,
  optional,
  panel,
  point,
  positive,
  record,
  ResourcesInput,
  sha256,
  solver,
  support,
  text,
  vector,
} from './primitives.ts';

export const units = Schema.Literal('mm,N,MPa,s');
export const qualification = Schema.Literal('not_evaluated');
export const application = Schema.Literals(['unspecified', 'single_static', 'repeated']);
export const yieldStatus = Schema.Literals([
  'missing_data',
  'thickness_outside_source',
  'limit_reached',
  'below_supplied_limit',
]);
export const ModelAssessment = record({
  schema_version: Schema.Literal(1),
  status: Schema.Literals(['beyond_elastic_model', 'review_required', 'missing_data', 'no_limit_detected']),
  yield: record({
    status: yieldStatus,
    strength_MPa: nullable(positive),
    stress_MPa: nonnegative,
    ratio: nullable(nonnegative),
    source: nullable(Schema.String),
    thickness_range_mm: nullable(Schema.Tuple([positive, positive])),
    criterion: Schema.Literal('max_von_mises_over_supplied_yield_no_safety_factor'),
  }),
  geometric: record({
    status: Schema.Literals(['review_required', 'no_alert']),
    max_normal_mm: nonnegative,
    deflection_over_thickness: nonnegative,
    indicative_threshold: positive,
    normative: Schema.Literal(false),
  }),
  fatigue: record({
    status: Schema.Literals(['requires_assessment', 'not_assessed']),
    application,
    cycles: nullable(integer),
    life_cycles: Schema.Null,
  }),
  permanent_set: record({ status: Schema.Literal('not_computed'), residual_displacement_mm: Schema.Null }),
  buckling: record({ status: Schema.Literal('not_assessed') }),
  qualification_status: qualification,
  messages: Schema.Array(Schema.String),
  limitations: Schema.Array(Schema.String),
});

// Old presentation snapshots contain a condensed case. New persisted cases add
// identity/version fields; every such field is validated when it is present.
export const CaseSummary = record({
  width_mm: positive,
  height_mm: positive,
  thickness_mm: positive,
  support,
  loads: LoadsInput,
  material: MaterialInput,
  schema_version: optional(Schema.Literal(1)),
  kind: optional(Schema.Literal('MechanicalCase')),
  units: optional(units),
  source_coordinates: optional(Schema.Literal('svg_y_down')),
  mesh: optional(MeshInput),
  resources: optional(ResourcesInput),
  source_sha256: optional(sha256),
});
export const ResultMetrics = record({
  mass_kg: nonnegative,
  max_displacement_mm: nonnegative,
  min_uz_mm: finite,
  max_uz_mm: finite,
  max_von_mises_MPa: nonnegative,
  weight_N: optional(nonnegative),
});
export const Results = record({
  mass_kg: nonnegative,
  max_displacement_mm: nonnegative,
  max_von_mises_MPa: nonnegative,
  units,
  coordinates: Schema.Literal('X right, Y up, Z normal'),
  min_uz_mm: optional(finite),
  max_uz_mm: optional(finite),
  stress_method: text,
  numerical_status: numerical,
  model_assessment: optional(ModelAssessment),
  applied_force_N: vector,
  reaction_force_N: vector,
  applied_moment_Nmm: vector,
  reaction_moment_Nmm: vector,
  warnings: Schema.Array(Schema.String),
});
export const RunData = record({
  case: CaseSummary,
  schema_version: optional(Schema.Literal(1)),
  kind: optional(Schema.Literals(['MechanicalRun', 'MechanicalStudy'])),
  execution_status: optional(execution),
  numerical_status: optional(numerical),
  qualification_status: optional(qualification),
  results: optional(nullable(Results)),
  runs: optional(
    Schema.Array(
      record({
        execution_status: execution,
        results: optional(nullable(Results)),
        numerical_status: optional(numerical),
        qualification_status: optional(qualification),
      }),
    ),
  ),
});
export const historyFields = {
  id: text,
  directory: text,
  revision: text,
  panel,
  solver,
  study: Schema.Boolean,
  created_utc: text,
  configuration_sha256: sha256,
  input_sha256: optional(sha256),
  result_manifest_sha256: optional(sha256),
  execution_status: execution,
  numerical_status: optional(numerical),
  qualification_status: optional(qualification),
};
export const HistoryRecord = record(historyFields);
export const Run = record({
  ...historyFields,
  current: Schema.Boolean,
  results: nullable(Results),
  report_path: Schema.String,
  data: nullable(RunData),
  read_error: optional(nullable(Schema.String)),
});

const stressCommon = { units: Schema.Literal('MPa'), max_MPa: nonnegative, display_method: text, source_method: text };
const Stress = Schema.Union([
  record({
    ...stressCommon,
    location: Schema.Literal('node_faces'),
    top_MPa: Schema.Array(nonnegative),
    bottom_MPa: Schema.Array(nonnegative),
  }),
  record({ ...stressCommon, location: Schema.Literal('element_envelope'), element_MPa: Schema.Array(nonnegative) }),
]);
const LoadContext = Schema.Union([
  record({ status: Schema.Literal('unavailable'), reason: text }),
  record({
    status: Schema.Literal('available'),
    coordinates: Schema.Literal('mechanical_y_up'),
    support,
    support_segments_mm: Schema.Array(Schema.Tuple([vector, vector])),
    anchors: Schema.Array(record({ position_mm: vector, dofs: Schema.Array(integer) })),
    pressure_MPa: finite,
    pressure_force_N: vector,
    pressure_points_mm: Schema.Array(vector),
    gravity_m_s2: vector,
    gravity_force_N: vector,
    centroid_mm: vector,
    applied_force_N: vector,
    symbol_convention: Schema.Literal('undeformed_reference_schematic_lengths'),
    source: text,
  }),
]);
const physicalFields = {
  width_mm: positive,
  height_mm: positive,
  thickness_mm: positive,
  mass_kg: nonnegative,
  weight_N: nonnegative,
  weight_reference_m_s2: Schema.Literal(9.80665),
};
const resultFields = {
  ...physicalFields,
  kind: Schema.Literal('result'),
  positions_mm: Schema.Array(vector).check(Schema.isMinLength(3)),
  triangles: Schema.Array(Schema.Tuple([natural, natural, natural])).check(
    Schema.isMinLength(1),
    Schema.isMaxLength(200000),
  ),
  displacements_mm: Schema.Array(vector),
  stress: Stress,
  model_assessment: ModelAssessment,
  load_context: LoadContext,
  self_weight_force_N: vector,
  solver,
  numerical_status: numerical,
  qualification_status: qualification,
  physical_sha256: sha256,
  peak_normal: Schema.optionalKey(
    Schema.Struct({ signed_mm: finite, position_mm: vector, displacement_mm: Schema.optionalKey(vector) }),
  ),
  max_displacement_mm: nonnegative,
};
const meshValid = (value: {
  positions_mm: readonly unknown[];
  displacements_mm: readonly unknown[];
  triangles: readonly (readonly number[])[];
  stress: typeof Stress.Type;
}) =>
  value.positions_mm.length === value.displacements_mm.length &&
  value.triangles.every(
    (triangle) => triangle.every((index) => index < value.positions_mm.length) && new Set(triangle).size === 3,
  ) &&
  (value.stress.location === 'node_faces'
    ? value.stress.top_MPa.length === value.positions_mm.length &&
      value.stress.bottom_MPa.length === value.positions_mm.length
    : value.stress.element_MPa.length === value.triangles.length);
const rings = record({
  outer: Schema.Array(point).check(Schema.isMinLength(4)),
  holes: Schema.Array(Schema.Array(point).check(Schema.isMinLength(4))),
});
export const GeometryView = record({
  ...physicalFields,
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('geometry'),
  panel,
  revision_id: optional(text),
  current: Schema.Boolean,
  polygons: Schema.Array(rings).check(Schema.isMinLength(1)),
  // Faces cut along a grid for local triangulation; absent from scenes written before it.
  tiles: optional(
    record({
      size_mm: positive,
      x_mm: Schema.Array(finite).check(Schema.isMinLength(2)),
      y_mm: Schema.Array(finite).check(Schema.isMinLength(2)),
      polygons: Schema.Array(rings),
    }),
  ),
});
export const ResultView = record({
  ...resultFields,
  schema_version: Schema.Literal(1),
  panel,
  revision_id: text,
  run_id: text,
  current: Schema.Boolean,
  study_level: nullable(integer),
}).check(Schema.makeFilter(meshValid));
export const View3D = Schema.Union([GeometryView, ResultView]);
const signedMode = Schema.Array(finite.check(Schema.isBetween({ minimum: -1, maximum: 1 })));
const modalFactors = Schema.Tuple([positive, positive, positive]);
const unitInterval = finite.check(Schema.isBetween({ minimum: 0, maximum: 1 }));
const modalChange = Schema.Struct({ change: nonnegative, mac: nullable(unitInterval), passed: Schema.Boolean });
const modalLevel = Schema.Struct({
  size_mm: positive,
  local_size_mm: nullable(positive),
  triangles: integer.check(Schema.isGreaterThan(0)),
  factors: modalFactors,
  source_mesh_sha256: sha256,
  study_sha256: sha256,
  comparisons: optional(Schema.Tuple([modalChange, modalChange, modalChange])),
});
export const ModalSurface = Schema.Struct({
  status: Schema.Literal('completed'),
  panel,
  run_id: text,
  revision_id: text,
  qualification: Schema.Literal('experimental'),
  convergence: Schema.Literals(['single_mesh', 'converged', 'not_converged']),
  levels: optional(Schema.Array(modalLevel)),
  factor_tolerance: optional(unitInterval),
  minimum_mac: optional(unitInterval),
  points_mm: Schema.Array(point),
  triangles: Schema.Array(Schema.Tuple([natural, natural, natural])),
  factors: modalFactors,
  normal_modes: Schema.Tuple([signedMode, signedMode, signedMode]),
}).check(
  Schema.makeFilter(({ convergence, levels, factors, factor_tolerance, minimum_mac }) => {
    if (convergence === 'single_mesh') return !levels && factor_tolerance === undefined && minimum_mac === undefined;
    if (!levels || levels.length < 3 || levels.length > 4 || !factor_tolerance || !minimum_mac) return false;
    const last = levels[levels.length - 1];
    return (
      levels.every((row, i) =>
        i === 0
          ? !row.comparisons
          : !!row.comparisons &&
            row.size_mm < levels[i - 1].size_mm &&
            row.triangles > levels[i - 1].triangles &&
            row.comparisons.every(
              (c) => !c.passed || (c.mac !== null && c.mac >= minimum_mac && c.change <= factor_tolerance),
            ),
      ) &&
      last.factors.every((f, i) => f === factors[i]) &&
      (convergence === 'converged') === last.comparisons?.every((c) => c.passed)
    );
  }),
  Schema.makeFilter(
    ({ points_mm, triangles, normal_modes, factors }) =>
      points_mm.length >= 3 &&
      triangles.length > 0 &&
      triangles.every(
        ([a, b, c]) =>
          a < points_mm.length && b < points_mm.length && c < points_mm.length && a !== b && b !== c && c !== a,
      ) &&
      normal_modes.every((mode) => mode.length === points_mm.length && mode.some((value) => Math.abs(value) === 1)) &&
      factors[0] <= factors[1] &&
      factors[1] <= factors[2],
  ),
);
export type ModalSurfaceData = typeof ModalSurface.Type;
export const StabilityModes = Schema.Union([
  ModalSurface,
  Schema.Struct({ status: Schema.Literal('unavailable'), reason: text }),
]);

const cyclePhase = Schema.Struct({
  peak_resultant_mm: nonnegative,
  peak_normal_mm: finite,
  peak_vector_mm: vector,
  peak_position_mm: vector,
  peak_normal_position_mm: vector,
  force_balanced: Schema.Literal(true),
  force_residual_N: vector,
});
const cycleDifference = Schema.Struct({
  vector_error_mm: nonnegative,
  normal_error_mm: nonnegative,
  vector_limit_mm: positive,
  normal_limit_mm: positive,
  passed: Schema.Boolean,
}).check(
  Schema.makeFilter(
    (d) => d.passed === (d.vector_error_mm <= d.vector_limit_mm && d.normal_error_mm <= d.normal_limit_mm),
  ),
);
const stressPeak = Schema.Struct({
  peak_MPa: nonnegative,
  element: integer,
  gauss_point: integer.check(Schema.isLessThanOrEqualTo(9)),
  element_center_mm: point,
});
const stressCheck = Schema.Struct({
  peak_change_MPa: nonnegative,
  field_rms_error_MPa: nonnegative,
  peak_limit_MPa: nonnegative,
  field_limit_MPa: nonnegative,
  passed: Schema.Boolean,
}).check(
  Schema.makeFilter(
    (d) => d.passed === (d.peak_change_MPa <= d.peak_limit_MPa && d.field_rms_error_MPa <= d.field_limit_MPa),
  ),
);
const cycleLevel = Schema.Struct({
  size_mm: positive,
  local_size_mm: nullable(positive),
  triangles: integer.check(Schema.isGreaterThan(0)),
  study_sha256: sha256,
  source_mesh_sha256: sha256,
  stress_peaks: optional(nullable(Schema.Struct({ loaded: stressPeak, unloaded: stressPeak }))),
  stress_checks: optional(nullable(Schema.Struct({ loaded: stressCheck, unloaded: stressCheck }))),
  phases: Schema.Struct({ loaded: cyclePhase, unloaded: cyclePhase }),
  comparisons: optional(nullable(Schema.Struct({ loaded: cycleDifference, unloaded: cycleDifference }))),
});
export const CycleReport = Schema.Struct({
  status: Schema.Literal('completed'),
  panel,
  run_id: text,
  revision_id: text,
  qualification: Schema.Literal('experimental'),
  permanent_set: Schema.Literal('not_computed'),
  material_law: Schema.Literal('linear_elastic'),
  unload_status: Schema.Literal('completed'),
  numerical_status: Schema.Literal('force_balance_checked'),
  convergence: Schema.Literals(['converged', 'not_converged']),
  source_study_sha256: sha256,
  solver_image_id: text,
  imperfection_reference_mesh_sha256: optional(sha256),
  imperfection_mm: finite,
  imperfection_shape: Schema.Literals(['mode_1', 'global_quadratic_bow', 'simply_supported_sinusoidal_bow']),
  absolute_tolerance_mm: positive,
  relative_tolerance: positive,
  stress_convergence: optional(Schema.Literals(['converged', 'not_converged', 'not_evaluated'])),
  levels: Schema.Array(cycleLevel),
}).check(
  Schema.makeFilter((r) => {
    const last = r.levels.at(-1)?.comparisons;
    const checks = r.levels.at(-1)?.stress_checks;
    const expected =
      checks && r.levels.every((row, i) => row.stress_peaks && (!i || row.stress_checks))
        ? checks.loaded.passed && checks.unloaded.passed
          ? 'converged'
          : 'not_converged'
        : 'not_evaluated';
    if (r.stress_convergence !== undefined && r.stress_convergence !== expected) return false;
    return (
      r.levels.length >= 3 &&
      r.levels.length <= 4 &&
      r.levels.every((v, i) =>
        i === 0
          ? v.comparisons === undefined
          : v.comparisons !== undefined &&
            v.size_mm < r.levels[i - 1].size_mm &&
            v.triangles > r.levels[i - 1].triangles,
      ) &&
      (r.convergence === 'converged') === !!(last?.loaded.passed && last.unloaded.passed)
    );
  }),
);
export type CycleReportData = typeof CycleReport.Type;
export const StabilityCycle = Schema.Union([
  CycleReport,
  Schema.Struct({ status: Schema.Literal('unavailable'), reason: text }),
]);

/** Historical standalone study scene: its enclosing document owns provenance. */
export const RecordedStudyScene = record({
  ...resultFields,
  study_level: integer,
  schema_version: optional(Schema.Literal(1)),
  units: optional(Schema.Literal('mm,N,MPa,s')),
}).check(Schema.makeFilter(meshValid));
export const VariantView = record({
  ...resultFields,
  variant_index: integer,
  study_id: text,
  study_mode: Schema.Literals(['run', 'study']),
  revision_id: text,
  run_id: text,
}).check(Schema.makeFilter(meshValid));

const stiffenerEval = record({
  status: Schema.Literals(['verified', 'insufficient', 'unverified']),
  effective: Schema.Boolean,
  deflection_mm: nullable(nonnegative),
  deflection_limit_mm: nullable(positive),
  max_stress_MPa: nullable(nonnegative),
  yield_MPa: nullable(positive),
});
const normalLoadEval = {
  out_of_plane_mm: nullable(nonnegative),
  deflection_limit_mm: positive,
  max_stress_MPa: nullable(nonnegative),
  yield_ratio: nullable(nonnegative),
  position_mm: point,
  stiffener: optional(stiffenerEval),
};
const feaMatchSummary = record({
  run_id: text,
  solver,
  support,
  revision: text,
  current: Schema.Boolean,
  stale_reason: nullable(text),
  out_of_plane_mm: nullable(nonnegative),
  total_displacement_mm: nonnegative,
  max_von_mises_MPa: nonnegative,
  numerical_status: numerical,
  qualification_status: qualification,
});
export const MechanicalSolutionsComparison = record({
  schema_version: Schema.Literal(1),
  purpose: Schema.Literal('mechanical_solutions_comparison'),
  panel,
  revision_id: nullable(text),
  width_mm: positive,
  height_mm: positive,
  active_thickness_mm: positive,
  thicknesses_mm: Schema.Array(positive).check(Schema.isMinLength(1), Schema.isMaxLength(6)),
  solidity: finite.check(Schema.isBetween({ minimum: 0, maximum: 1 })),
  benchmark_pressure_Pa: finite.check(Schema.isBetween({ minimum: 50, maximum: 5000 })),
  benchmark_note: text,
  material: record({
    name: text,
    E_MPa: positive,
    density_kg_m3: positive,
    yield_strength_MPa: nullable(positive),
    yield_source: Schema.Literals(['project_material', 'missing_from_project_material', 'provisional_default']),
  }),
  stiffener: record({
    count: integer.check(Schema.isBetween({ minimum: 1, maximum: 3 })),
    profile: text,
    section: Schema.Union([
      Schema.Struct({
        shape: Schema.Literal('tube'),
        depth_mm: positive,
        breadth_mm: positive,
        wall_mm: positive,
      }),
      Schema.Struct({ shape: Schema.Literal('flat'), depth_mm: positive, breadth_mm: positive }),
    ]),
  }),
  mountings: Schema.Array(
    record({
      id: text,
      label: text,
      fea_covered: Schema.Boolean,
      fea_coverage_note: text,
    }),
  ).check(Schema.isMinLength(3)),
  rows: Schema.Array(
    record({
      mounting_id: text,
      mounting_label: text,
      thickness_mm: positive,
      is_active_thickness: Schema.Boolean,
      method: Schema.Literal('rapid_estimate'),
      fea_covered: Schema.Boolean,
      fea_coverage_note: text,
      fea_match: nullable(feaMatchSummary),
      physical_measurement: Schema.Literal('absent'),
      handling_self_weight: record({
        mass_kg: nonnegative,
        weight_N: nonnegative,
        handling_class: Schema.Literals(['one_person', 'two_people', 'lifting_required']),
        flat_out_of_plane_mm: nullable(nonnegative),
        flat_stress_MPa: nullable(nonnegative),
        position_mm: point,
      }),
      installed_self_weight: record({
        weight_N: nonnegative,
        load_direction: Schema.Literal('in_plane_vertical'),
        buckling_assessed: Schema.Literal(false),
        note: text,
      }),
      benchmark_normal: record({
        pressure_Pa: positive,
        is_site_load: Schema.Literal(false),
        ...normalLoadEval,
      }),
      site_wind: record({
        wind_pressure_kN_m2: positive,
        cp_net: positive,
        pressure_coefficient: positive,
        pressure_coefficient_rule: Schema.Literals(['solid_wall', 'porous_lattice']),
        load_factor: positive,
        design_pressure_kN_m2: positive,
        site_declared: Schema.Boolean,
        ...normalLoadEval,
      }),
    }),
  ),
  traverse_gain: Schema.Array(
    record({
      thickness_mm: positive,
      pressure_Pa: positive,
      deflection_without_traverse_mm: nullable(nonnegative),
      deflection_with_traverse_mm: nullable(nonnegative),
      deflection_reduction_percent: nullable(finite),
      stress_without_traverse_MPa: nullable(nonnegative),
      stress_with_traverse_MPa: nullable(nonnegative),
      stiffener_effective: Schema.Boolean,
      stiffener_status: Schema.Literals(['verified', 'insufficient', 'unverified']),
    }),
  ),
  validity_guards: Schema.Array(text).check(Schema.isMinLength(1)),
});
