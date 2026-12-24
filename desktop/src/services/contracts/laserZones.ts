import { Schema } from 'effect';
import { finite, natural, nonnegative, nullable, panel, point, positive, text } from './primitives.ts';

const level = Schema.Literals(['crossed', 'near', 'clear']);
/** Where a threshold comes from; only a workshop rule can be confirmed. */
export const ruleOrigin = Schema.Struct({
  source: text,
  status: Schema.Literals(['confirmed', 'provisional']),
  label: text,
  reference: Schema.String,
  date: Schema.String,
});
const rule = ruleOrigin;
const spot = Schema.Struct({
  width_mm: positive,
  free_length_mm: nonnegative,
  position_mm: point,
  contours: Schema.Array(positive),
  between: Schema.Literals(['cuts', 'edge', 'neck']),
  threshold_mm: positive,
  rule,
  level,
});
const clearance = Schema.Literals(['enough', 'short', 'unknown']);
/** Laser reading of one panel by zone (laser_zones.py). */
export const LaserInspection = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('LaserInspection'),
  revision: text,
  panel,
  panel_mm: point,
  narrowest: nullable(spot),
  spots: Schema.Array(spot),
  density: Schema.Struct({
    value_m_per_m2: nonnegative,
    limit_m_per_m2: positive,
    position_mm: point,
    window_mm: positive,
    level,
    rule,
    note: text,
  }),
  piercing: Schema.Struct({
    closed_contours: natural,
    openings: natural,
    required_mm: nullable(positive),
    rule: nullable(rule),
    counts: Schema.Struct({ enough: natural, short: natural, unknown: natural }),
    smallest: Schema.Array(
      Schema.Struct({
        contour: positive,
        position_mm: point,
        clearance_mm: nonnegative,
        area_mm2: positive,
        status: clearance,
      }),
    ),
  }),
  zones: Schema.Array(
    Schema.Struct({
      id: text,
      bounds_mm: Schema.Tuple([finite, finite, finite, finite]),
      density_m_per_m2: nonnegative,
      density_level: level,
      narrowest_mm: nullable(positive),
      openings: natural,
      openings_to_check: natural,
      level,
    }),
  ),
  authorizes_export: Schema.Literal(false),
});
export type LaserInspectionData = typeof LaserInspection.Type;
export type LaserSpot = typeof spot.Type;
