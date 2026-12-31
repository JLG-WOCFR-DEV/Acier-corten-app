import { Schema } from 'effect';

export const text = Schema.String.check(Schema.makeFilter((value) => value.trim().length > 0));
export const finite = Schema.Number.check(Schema.isFinite());
export const positive = finite.check(Schema.isGreaterThan(0));
export const nonnegative = finite.check(Schema.isGreaterThanOrEqualTo(0));
export const natural = nonnegative.check(Schema.isInt());
export const integer = positive.check(Schema.isInt());
export const sha256 = Schema.String.check(Schema.makeFilter((value) => /^[a-f0-9]{64}$/.test(value)));
export const panel = Schema.Literals([1, 2, 3]);
export const point = Schema.Tuple([finite, finite]);
export const vector = Schema.Tuple([finite, finite, finite]);
export const optional = Schema.optionalKey;
export const nullable = Schema.NullOr;
export const record = <F extends Schema.Struct.Fields>(fields: F) =>
  Schema.StructWithRest(Schema.Struct(fields), [Schema.Record(Schema.String, Schema.Json)]);
export const boundedText = (length: number) => Schema.String.check(Schema.isMaxLength(length));
export const execution = Schema.Literals([
  'prepared',
  'pending',
  'running',
  'completed',
  'failed',
  'cancelled',
  'timed_out',
  'unreadable',
]);
export const numerical = Schema.Literals([
  'not_evaluated',
  'insufficient',
  'satisfactory',
  'not_converged',
  'per_variant',
]);
export const solver = Schema.Literals(['aster', 'calculix']);
export const support = Schema.Literals(['clamped_bottom', 'clamped_perimeter', 'simply_supported_perimeter']);

export const settingsFields = {
  panel_width_mm: positive,
  panel_height_mm: positive,
  panels: panel,
  gap_mm: nonnegative,
  thickness_mm: positive,
  density_kg_m3: positive,
  tolerance_mm: positive,
  ligament_alert_mm: positive,
  hole_alert_mm: positive,
  profile_name: Schema.String,
};
const settingsValid = (value: { tolerance_mm?: number; panel_width_mm?: number; panel_height_mm?: number }) =>
  (value.tolerance_mm ?? 0.15) <= Math.min(value.panel_width_mm ?? 900, value.panel_height_mm ?? 1800) / 100;
export const Settings = Schema.Struct(settingsFields).check(Schema.makeFilter(settingsValid));
export const SettingsInput = Schema.Struct({
  panel_width_mm: optional(positive),
  panel_height_mm: optional(positive),
  panels: optional(panel),
  gap_mm: optional(nonnegative),
  thickness_mm: optional(positive),
  density_kg_m3: optional(positive),
  tolerance_mm: optional(positive),
  ligament_alert_mm: optional(positive),
  hole_alert_mm: optional(positive),
  profile_name: optional(Schema.String),
}).check(Schema.makeFilter(settingsValid));
/** Channel an image is thresholded on (`image_reading.READINGS`); absent means the grey level. */
export const Reading = Schema.Literals(['light', 'red_green', 'red_blue']);
export const Raster = Schema.Struct({
  threshold: integer.check(Schema.isLessThanOrEqualTo(254)),
  invert: Schema.Boolean,
  reading: optional(Reading),
  dust_area_mm2: optional(nonnegative.check(Schema.isLessThanOrEqualTo(100))),
  smoothing_mm: optional(nonnegative.check(Schema.isLessThanOrEqualTo(0.15))),
  simplify_mm: optional(nonnegative.check(Schema.isLessThanOrEqualTo(0.15))),
});

export const loadsFields = {
  pressure_MPa: finite,
  gravity_m_s2: vector,
  application: optional(Schema.Literals(['unspecified', 'single_static', 'repeated'])),
  cycles: optional(nullable(integer.check(Schema.isLessThanOrEqualTo(1e12)))),
};
export const Loads = Schema.Struct(loadsFields).check(
  Schema.makeFilter(
    (value) =>
      (value.pressure_MPa !== 0 || value.gravity_m_s2.some((component) => component !== 0)) &&
      (value.cycles == null || value.application === 'repeated'),
  ),
);
export const materialFields = {
  grade: optional(text.check(Schema.isMaxLength(40))),
  name: text,
  E_MPa: positive,
  poisson: finite.check(Schema.isBetween({ minimum: -0.99, maximum: 0.499 })),
  density_kg_m3: positive,
  qualification: Schema.Literal('experimental'),
  yield_strength_MPa: optional(nullable(positive)),
  yield_strength_source: optional(nullable(text.check(Schema.isMaxLength(2000)))),
  yield_thickness_min_mm: optional(nullable(positive)),
  yield_thickness_max_mm: optional(nullable(positive)),
};
export const Material = Schema.Struct(materialFields).check(
  Schema.makeFilter((value) => {
    if (value.yield_strength_MPa == null)
      return (
        value.yield_strength_source == null &&
        value.yield_thickness_min_mm == null &&
        value.yield_thickness_max_mm == null
      );
    return (
      value.yield_strength_source != null &&
      value.yield_thickness_min_mm != null &&
      value.yield_thickness_max_mm != null &&
      value.yield_thickness_max_mm >= value.yield_thickness_min_mm
    );
  }),
);
export const meshFields = {
  size_mm: positive,
  local_size_mm: nullable(positive),
  refine_distance_mm: positive,
  algorithm: Schema.Literals([5, 6]),
  max_triangles: integer.check(Schema.isLessThanOrEqualTo(2_000_000)),
  timeout_seconds: finite.check(Schema.isBetween({ minimum: 0.1, maximum: 3600 })),
  levels: Schema.Literals([3, 4]),
  max_levels: Schema.Literals([3, 4]),
  size_source_policy: optional(Schema.Literals(['legacy', 'background_field'])),
  contour_order: optional(Schema.Literals(['source', 'canonical_v1'])),
  contour_detail: optional(Schema.Literals(['exact', 'simplified_v1'])),
};
export const Mesh = Schema.Struct(meshFields).check(
  Schema.makeFilter(
    (value) =>
      value.levels <= value.max_levels &&
      (value.local_size_mm == null || value.local_size_mm <= value.size_mm) &&
      (value.size_source_policy !== 'background_field' || value.local_size_mm != null),
  ),
);
export const resourcesFields = {
  cpus: finite.check(Schema.isBetween({ minimum: 0.1, maximum: 64 })),
  memory_mb: integer.check(Schema.isBetween({ minimum: 512, maximum: 262144 })),
  timeout_seconds: finite.check(Schema.isBetween({ minimum: 1, maximum: 86400 })),
};
export const Resources = Schema.Struct(resourcesFields);
export const Mechanical = Schema.Struct({
  support,
  loads: Loads,
  material: Material,
  mesh: Mesh,
  resources: Resources,
  aster_postprocessing: optional(Schema.Literals(['auto', 'force'])),
});

// Python's version-one dataclasses accept omitted fields and apply defaults.
// Check that effective configuration without adding defaults to historical JSON:
// its exact representation participates in persisted signatures.
export const MaterialInput = Schema.Struct({
  grade: materialFields.grade,
  name: optional(text),
  E_MPa: optional(positive),
  poisson: optional(materialFields.poisson),
  density_kg_m3: optional(positive),
  qualification: optional(materialFields.qualification),
  yield_strength_MPa: materialFields.yield_strength_MPa,
  yield_strength_source: materialFields.yield_strength_source,
  yield_thickness_min_mm: materialFields.yield_thickness_min_mm,
  yield_thickness_max_mm: materialFields.yield_thickness_max_mm,
}).check(
  Schema.makeFilter((value) =>
    Schema.is(Material)({
      name: 'Acier',
      E_MPa: 210000,
      poisson: 0.3,
      density_kg_m3: 7850,
      qualification: 'experimental',
      ...value,
    }),
  ),
);
export const LoadsInput = Schema.Struct({
  pressure_MPa: optional(finite),
  gravity_m_s2: optional(vector),
  application: loadsFields.application,
  cycles: loadsFields.cycles,
}).check(Schema.makeFilter((value) => Schema.is(Loads)({ pressure_MPa: 0, gravity_m_s2: [0, 0, 0], ...value })));
export const MeshInput = Schema.Struct({
  size_mm: optional(meshFields.size_mm),
  local_size_mm: optional(meshFields.local_size_mm),
  refine_distance_mm: optional(meshFields.refine_distance_mm),
  algorithm: optional(meshFields.algorithm),
  max_triangles: optional(meshFields.max_triangles),
  timeout_seconds: optional(meshFields.timeout_seconds),
  levels: optional(meshFields.levels),
  max_levels: optional(meshFields.max_levels),
  size_source_policy: meshFields.size_source_policy,
  contour_order: meshFields.contour_order,
  contour_detail: meshFields.contour_detail,
}).check(
  Schema.makeFilter((value) =>
    Schema.is(Mesh)({
      size_mm: 15,
      local_size_mm: null,
      refine_distance_mm: 20,
      algorithm: 6,
      max_triangles: 200000,
      timeout_seconds: 120,
      levels: 3,
      max_levels: 4,
      ...value,
    }),
  ),
);
export const ResourcesInput = Schema.Struct({
  cpus: optional(resourcesFields.cpus),
  memory_mb: optional(resourcesFields.memory_mb),
  timeout_seconds: optional(resourcesFields.timeout_seconds),
});
export const MechanicalInput = Schema.Struct({
  support,
  loads: LoadsInput,
  material: MaterialInput,
  mesh: MeshInput,
  resources: ResourcesInput,
  aster_postprocessing: optional(Schema.Literals(['auto', 'force'])),
});

/** Project site and mounting (site_conditions.py): every default is provisional until the site is studied. */
const between = (minimum: number, maximum: number) => finite.check(Schema.isBetween({ minimum, maximum }));
export const siteSupports = [
  'two_posts',
  'top_bottom_rails',
  'four_edges',
  'posts_with_brackets',
  'ground_stakes',
] as const;
export const Site = Schema.Struct({
  schema_version: Schema.Literal(1),
  wind_pressure_kN_m2: between(0.05, 5),
  cp_net: between(0.1, 4),
  load_factor: between(1, 3),
  supports: Schema.Literals(siteSupports),
  brackets_per_edge: nullable(integer.check(Schema.isBetween({ minimum: 2, maximum: 12 }))),
  // Planted depth, only for a panel planted in the ground.
  embedment_mm: optional(between(50, 1000)),
  // Horizontal stiffeners / traverses, optional and forbidden for ground_stakes.
  horizontal_stiffeners: optional(
    Schema.Struct({
      count: integer.check(Schema.isBetween({ minimum: 1, maximum: 3 })),
      profile: boundedText(120).check(Schema.makeFilter((value) => value.trim().length > 0)),
      // Checked as a beam before the traverse counts as a support; absent on label-only traverses.
      section: optional(
        Schema.Union([
          Schema.Struct({
            shape: Schema.Literal('tube'),
            depth_mm: between(1, 500),
            breadth_mm: between(1, 500),
            wall_mm: positive.check(Schema.isLessThanOrEqualTo(500)),
          }).check(Schema.makeFilter((value) => 2 * value.wall_mm < Math.min(value.depth_mm, value.breadth_mm))),
          Schema.Struct({ shape: Schema.Literal('flat'), depth_mm: between(1, 500), breadth_mm: between(1, 500) }),
        ]),
      ),
    }),
  ),
  deflection_ratio: between(20, 1000),
  source: Schema.String.check(Schema.isMaxLength(1000)),
}).check(
  Schema.makeFilter((value) => (value.supports === 'posts_with_brackets') === (value.brackets_per_edge !== null)),
  Schema.makeFilter((value) => (value.supports === 'ground_stakes') === (value.embedment_mm !== undefined)),
  Schema.makeFilter((value) => !(value.supports === 'ground_stakes' && value.horizontal_stiffeners !== undefined)),
);

// Recovery copies preserve incomplete numeric fields. They are never launchable
// configuration merely because they can be stored and restored.
const draftNumber = nullable(finite);
export const EditingValues = Schema.Struct({
  settings: Schema.Struct({
    panel_width_mm: draftNumber,
    panel_height_mm: draftNumber,
    panels: draftNumber,
    gap_mm: draftNumber,
    thickness_mm: draftNumber,
    density_kg_m3: draftNumber,
    tolerance_mm: draftNumber,
    ligament_alert_mm: draftNumber,
    hole_alert_mm: draftNumber,
    profile_name: Schema.String,
  }),
  raster: Schema.Struct({
    threshold: draftNumber,
    invert: Schema.Boolean,
    reading: optional(Reading),
    dust_area_mm2: optional(draftNumber),
    smoothing_mm: optional(draftNumber),
    simplify_mm: optional(draftNumber),
  }),
  mechanical: Schema.Struct({
    support: Schema.String,
    loads: Schema.Struct({
      pressure_MPa: draftNumber,
      gravity_m_s2: Schema.Tuple([draftNumber, draftNumber, draftNumber]),
      application: optional(Schema.String),
      cycles: optional(draftNumber),
    }),
    material: Schema.Struct({
      name: Schema.String,
      E_MPa: draftNumber,
      poisson: draftNumber,
      density_kg_m3: draftNumber,
      qualification: Schema.String,
      yield_strength_MPa: optional(draftNumber),
      yield_strength_source: optional(nullable(Schema.String)),
      yield_thickness_min_mm: optional(draftNumber),
      yield_thickness_max_mm: optional(draftNumber),
    }),
    mesh: Schema.Struct({
      size_mm: draftNumber,
      local_size_mm: draftNumber,
      refine_distance_mm: draftNumber,
      algorithm: draftNumber,
      max_triangles: draftNumber,
      timeout_seconds: draftNumber,
      levels: draftNumber,
      max_levels: draftNumber,
      size_source_policy: optional(Schema.String),
      contour_order: optional(Schema.String),
      contour_detail: optional(Schema.String),
    }),
    resources: Schema.Struct({ cpus: draftNumber, memory_mb: draftNumber, timeout_seconds: draftNumber }),
    aster_postprocessing: optional(Schema.String),
  }),
});
