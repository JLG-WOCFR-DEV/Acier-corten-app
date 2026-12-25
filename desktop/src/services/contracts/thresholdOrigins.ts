import { Schema } from 'effect';
import { natural, nullable, sha256, text } from './primitives.ts';

const row = Schema.Struct({
  key: text,
  label: text,
  value: text,
  origin: Schema.Literals(['workshop', 'brief', 'material', 'site', 'settings', 'published', 'default']),
  origin_text: text,
  confirmed: Schema.Boolean,
  reference: Schema.String,
  date: Schema.String,
  note: Schema.String,
});
const replaced = Schema.Struct({
  key: text,
  label: text,
  history: text,
  current: Schema.String,
  confirmed: text,
  reference: text,
  date: text,
  confirmed_by: text,
  note: Schema.String,
});
/** Where each threshold in force comes from (threshold_origins.py). */
export const ThresholdOrigins = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ThresholdOrigins'),
  workshop: Schema.String,
  etag: sha256,
  rows: Schema.Array(row),
  replaced: Schema.Array(replaced),
  undo: nullable(Schema.Struct({ key: text, label: text, history: text, current: text, previous: Schema.String })),
  conflict: Schema.Boolean,
  to_analyse: Schema.Boolean,
  unread_history: natural,
});
export type ThresholdOriginsData = typeof ThresholdOrigins.Type;
export type ThresholdRow = typeof row.Type;
