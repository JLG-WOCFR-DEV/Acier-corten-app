import { Schema } from 'effect';
import { boundedText, nullable, optional, record } from './primitives.ts';

const amount = nullable(Schema.Number);
const line = record({
  key: Schema.Literals(['material', 'cut', 'piercing', 'setup']),
  label: boundedText(200),
  quantity: Schema.Number,
  high_quantity: amount,
  unit: boundedText(40),
  rate: amount,
  rate_unit: boundedText(40),
  low: amount,
  high: amount,
  status: Schema.Literals(['priced', 'partial', 'missing']),
  note: optional(boundedText(400)),
});
const total = nullable(
  record({ low: Schema.Number, high: Schema.Number, per_panel_low: Schema.Number, per_panel_high: Schema.Number }),
);
const missing = Schema.Array(boundedText(200)).check(Schema.isMaxLength(64));
/** Indicative estimate of the saved quantities (price_estimate.py); never an offer. */
export const PriceEstimate = Schema.Union([
  record({
    kind: Schema.Literal('IndicativePriceEstimate'),
    is_offer: Schema.Literal(false),
    notice: boundedText(400),
    status: Schema.Literals(['estimated', 'partial', 'unpriced']),
    currency: nullable(Schema.Literal('EUR')),
    taxes: nullable(Schema.Literals(['HT', 'TTC'])),
    rates_status: Schema.Literals(['provisional', 'confirmed']),
    rates_source: boundedText(1000),
    rates_date: boundedText(20),
    measures: record({
      quantity: Schema.Number,
      cut_length_m: Schema.Number,
      closed_contours: Schema.Number,
      minimum_piercings: Schema.Number,
      net_mass_kg: Schema.Number,
      nominal_area_m2: Schema.Number,
      sheet_area_m2: amount,
      sheet_count: amount,
      thickness_mm: Schema.Number,
    }),
    lines: Schema.Array(line).check(Schema.isMaxLength(8)),
    total,
    missing,
    assumptions: Schema.Array(boundedText(400)).check(Schema.isMaxLength(16)),
    comparisons: Schema.Array(
      record({
        thickness_mm: Schema.Number,
        status: Schema.Literals(['estimated', 'partial', 'unpriced']),
        total,
        lines: Schema.Array(line).check(Schema.isMaxLength(8)),
        missing,
      }),
    ).check(Schema.isMaxLength(12)),
    comparison_note: boundedText(400),
  }),
  record({
    status: Schema.Literals(['no_quantities', 'unavailable']),
    notice: boundedText(400),
    missing,
    reason: optional(boundedText(1000)),
  }),
]);
export type PriceEstimate = typeof PriceEstimate.Type;
