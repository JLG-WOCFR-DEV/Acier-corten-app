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
export const WorkshopProfile = Schema.Union([LegacyWorkshopProfile, NumericWorkshopProfile]);
export const workshopResponseFields = {
  profile: WorkshopProfile,
  etag: sha256,
  fields: Schema.Record(Schema.String, Schema.String),
  confirmed_count: natural.check(Schema.isLessThanOrEqualTo(10)),
  status: Schema.Literals(['provisional', 'confirmed']),
  missing: Schema.Array(Schema.Literals(workshopKeys)),
};
export const WorkshopResponse = record(workshopResponseFields);
