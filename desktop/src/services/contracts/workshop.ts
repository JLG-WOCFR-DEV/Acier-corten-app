import { Schema } from 'effect';
import { boundedText, natural, positive, nullable, record, sha256 } from './primitives.ts';

export const workshopKeys = [
  'material',
  'thicknesses',
  'dxf',
  'bridges',
  'holes',
  'borders',
  'tolerance',
  'finish',
  'handling',
  'quantities',
] as const;
const date = boundedText(10).check(
  Schema.makeFilter((value) => {
    if (value === '') return true;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    const parsed = new Date(value + 'T00:00:00Z');
    return !Number.isNaN(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
  }),
);
const rule = Schema.Struct({
  value: boundedText(2000),
  source: boundedText(1000),
  date,
  confirmed_by: boundedText(120),
  status: Schema.Literals(['provisional', 'confirmed']),
});
const LegacyWorkshopProfile = Schema.Struct({
  schema_version: Schema.Literal(2),
  kind: Schema.Literal('WorkshopProfile'),
  revision: natural,
  name: boundedText(120),
  rules: Schema.Struct({
    material: rule,
    thicknesses: rule,
    dxf: rule,
    bridges: rule,
    holes: rule,
    borders: rule,
    tolerance: rule,
    finish: rule,
    handling: rule,
    quantities: rule,
  }),
}).check(
  Schema.makeFilter((value) =>
    Object.values(value.rules).every(
      (row) =>
        row.status !== 'confirmed' ||
        [value.name, row.value, row.source, row.date, row.confirmed_by].every((part) => part.trim().length > 0),
    ),
  ),
);
const length = nullable(Schema.Struct({ unit: Schema.Literal('mm'), value: positive }));
const thickness = nullable(
  Schema.Struct({ unit: Schema.Literal('mm'), minimum: positive, maximum: positive }).check(
    Schema.makeFilter((value) => value.maximum >= value.minimum),
  ),
);
const numericRule = (measurement: typeof length | typeof thickness | typeof Schema.Null) =>
  Schema.Struct({ ...rule.fields, measurement });
const NumericWorkshopProfile = Schema.Struct({
  schema_version: Schema.Literal(3),
  kind: Schema.Literal('WorkshopProfile'),
  revision: natural,
  name: boundedText(120),
  rules: Schema.Struct({
    material: numericRule(Schema.Null),
    thicknesses: numericRule(thickness),
    dxf: numericRule(Schema.Null),
    bridges: numericRule(length),
    holes: numericRule(length),
    borders: numericRule(length),
    tolerance: numericRule(length),
    finish: numericRule(Schema.Null),
    handling: numericRule(Schema.Null),
    quantities: numericRule(Schema.Null),
  }),
}).check(
  Schema.makeFilter((value) =>
    Object.entries(value.rules).every(
      ([key, row]) =>
        row.status !== 'confirmed' ||
        ([value.name, row.value, row.source, row.date, row.confirmed_by].every((part) => part.trim().length > 0) &&
          (!['thicknesses', 'bridges', 'holes', 'borders', 'tolerance'].includes(key) || row.measurement !== null)),
    ),
  ),
);
const bounded = (maximum: number) => positive.check(Schema.isLessThanOrEqualTo(maximum));
const layer = Schema.String.check(Schema.makeFilter((value) => /^[A-Za-z0-9_-]{1,31}$/.test(value)));
export const workshopV4Keys = [
  ...workshopKeys,
  'process',
  'sheet_formats',
  'inner_radius',
  'lead_in',
  'thickness_factors',
  'cut_density',
] as const;
const measuredV4 = new Set<string>([
  'thicknesses',
  'bridges',
  'holes',
  'borders',
  'tolerance',
  'process',
  'sheet_formats',
  'inner_radius',
  'lead_in',
  'thickness_factors',
  'cut_density',
]);
/** Schema 4: process, sheet formats, minimal radius, lead-in, k factors and cut density, each with its status. */
const CompleteWorkshopProfile = Schema.Struct({
  schema_version: Schema.Literal(4),
  kind: Schema.Literal('WorkshopProfile'),
  revision: natural,
  name: boundedText(120),
  rules: Schema.Struct({
    material: numericRule(Schema.Null),
    thicknesses: numericRule(thickness),
    dxf: Schema.Struct({
      ...rule.fields,
      measurement: nullable(
        Schema.Struct({
          outer_layer: layer,
          inner_layer: layer,
          direction: Schema.Literals(['outer_ccw_inner_cw', 'outer_cw_inner_ccw', 'any']),
        }),
      ),
    }),
    bridges: numericRule(length),
    holes: numericRule(length),
    borders: numericRule(length),
    tolerance: numericRule(length),
    finish: Schema.Struct({
      ...rule.fields,
      measurement: nullable(Schema.Struct({ finish: Schema.Literals(['raw', 'pre_weathered', 'other']) })),
    }),
    handling: numericRule(Schema.Null),
    quantities: numericRule(Schema.Null),
    process: Schema.Struct({
      ...rule.fields,
      measurement: nullable(
        Schema.Struct({ process: Schema.Literals(['laser_fibre', 'plasma', 'jet_eau', 'to_confirm']) }),
      ),
    }),
    sheet_formats: Schema.Struct({
      ...rule.fields,
      measurement: nullable(
        Schema.Struct({
          unit: Schema.Literal('mm'),
          formats: Schema.Array(Schema.Struct({ width_mm: bounded(20000), height_mm: bounded(20000) })).check(
            Schema.isMinLength(1),
            Schema.isMaxLength(12),
          ),
        }),
      ),
    }),
    inner_radius: numericRule(length),
    lead_in: numericRule(length),
    thickness_factors: Schema.Struct({
      ...rule.fields,
      measurement: nullable(Schema.Struct({ bridges: bounded(10), holes: bounded(10), borders: bounded(10) })),
    }),
    cut_density: Schema.Struct({
      ...rule.fields,
      measurement: nullable(
        Schema.Struct({
          unit: Schema.Literal('m/m2'),
          value: bounded(1000),
          domain: Schema.optionalKey(
            Schema.Struct({
              grade: boundedText(40),
              thickness_mm: bounded(500),
              window_mm: bounded(2000),
              process: Schema.Literals(['laser_fibre', 'plasma', 'jet_eau']),
            }),
          ),
        }),
      ),
    }),
  }),
}).check(
  Schema.makeFilter((value) =>
    Object.entries(value.rules).every(
      ([key, row]) =>
        row.status !== 'confirmed' ||
        ([value.name, row.value, row.source, row.date, row.confirmed_by].every((part) => part.trim().length > 0) &&
          (!measuredV4.has(key) || row.measurement !== null)),
    ),
  ),
);
const StockWorkshopProfile = Schema.Struct({
  ...CompleteWorkshopProfile.fields,
  schema_version: Schema.Literal(5),
  stock: Schema.Array(
    Schema.Struct({
      reference: boundedText(120),
      grade: boundedText(40),
      source: boundedText(1000),
      date,
      thickness_mm: bounded(20000),
      tolerance_mm: nullable(positive),
      width_mm: bounded(20000),
      height_mm: bounded(20000),
      process: Schema.Literals(['laser_fibre', 'plasma', 'jet_eau']),
      availability: Schema.Literals(['capacity', 'quote', 'confirmed']),
    }),
  ).check(Schema.isMaxLength(48)),
}).check(Schema.makeFilter((value) => Schema.is(CompleteWorkshopProfile)({ ...value, schema_version: 4 })));
export const workshopV6Keys = [...workshopV4Keys, 'long_bridges', 'open_area'] as const;
const measuredV6 = new Set<string>([...measuredV4, 'long_bridges', 'open_area', 'handling']);
/** Schema 6: long bridges, global open area and handling mass become measured, confirmable rules. */
const ReferenceWorkshopProfile = Schema.Struct({
  ...StockWorkshopProfile.fields,
  schema_version: Schema.Literal(6),
  rules: Schema.Struct({
    ...CompleteWorkshopProfile.fields.rules.fields,
    handling: Schema.Struct({
      ...rule.fields,
      measurement: nullable(Schema.Struct({ unit: Schema.Literal('kg'), value: bounded(200) })),
    }),
    long_bridges: Schema.Struct({
      ...rule.fields,
      measurement: nullable(
        Schema.Struct({ unit: Schema.Literal('mm'), value: bounded(500), length_mm: bounded(20000) }),
      ),
    }),
    open_area: Schema.Struct({
      ...rule.fields,
      measurement: nullable(
        Schema.Struct({ unit: Schema.Literal('%'), value: positive.check(Schema.isLessThan(100)) }),
      ),
    }),
  }),
}).check(
  Schema.makeFilter((value) =>
    Object.entries(value.rules).every(
      ([key, row]) =>
        row.status !== 'confirmed' ||
        ([value.name, row.value, row.source, row.date, row.confirmed_by].every((part) => part.trim().length > 0) &&
          (!measuredV6.has(key) || row.measurement !== null)),
    ),
  ),
);
export const WorkshopProfile = Schema.Union([
  LegacyWorkshopProfile,
  NumericWorkshopProfile,
  CompleteWorkshopProfile,
  StockWorkshopProfile,
  ReferenceWorkshopProfile,
]);
export const workshopResponseFields = {
  profile: WorkshopProfile,
  etag: sha256,
  fields: Schema.Record(Schema.String, Schema.String),
  confirmed_count: natural.check(Schema.isLessThanOrEqualTo(workshopV6Keys.length)),
  status: Schema.Literals(['provisional', 'confirmed']),
  missing: Schema.Array(Schema.Literals(workshopV6Keys)),
};
export const WorkshopResponse = record(workshopResponseFields);
