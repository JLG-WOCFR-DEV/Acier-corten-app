import { Schema } from 'effect';
import { finite, integer, natural, nonnegative, nullable, optional, positive, sha256, text } from './primitives.ts';

const sheet = Schema.Struct({ width_mm: positive, height_mm: positive });
const copy = Schema.Struct({ id: text, copy: integer });
const scope = Schema.Struct({ grade: nullable(text), thickness_mm: positive, process: text });
export const quoteLines = ['fixed', 'material', 'cutting', 'finish', 'transport'] as const;
export const quoteStates = ['included', 'excluded', 'unknown'] as const;
export const quoteCurrencies = ['EUR', 'CHF', 'GBP', 'USD'] as const;
const lineKey = Schema.Literals(quoteLines);
const quoteId = text.check(Schema.makeFilter((v) => /^quote-[a-f0-9]{32}$/.test(v)));
const quoteLine = Schema.Struct({ state: Schema.Literals(quoteStates), amount: nullable(nonnegative) });
/** One price as the supplier gave it; what it does not say stays null or unknown. */
export const SupplierQuote = Schema.Struct({
  supplier: text,
  reference: text,
  received_on: text,
  currency: Schema.Literals(quoteCurrencies),
  tax: Schema.Literals(quoteStates),
  lines: Schema.Struct({
    fixed: quoteLine,
    material: quoteLine,
    cutting: quoteLine,
    finish: quoteLine,
    transport: quoteLine,
  }),
  total: nullable(nonnegative),
  sheets: nullable(integer),
  note: Schema.String,
});
export const SupplierQuoteRecord = Schema.Struct({
  ...SupplierQuote.fields,
  id: quoteId,
  recorded_utc: text,
  lot_sha256: sha256,
  revision_id: text,
  scope,
  coupon_id: nullable(text),
  pieces: Schema.Array(
    Schema.Struct({ id: text, label: text, quantity: integer, width_mm: positive, height_mm: positive }),
  ),
  estimate: Schema.Struct({ nominal_sheets: nullable(natural), mixed_sheets: nullable(natural) }),
});
export type SupplierQuoteRecordData = typeof SupplierQuoteRecord.Type;
/** Sheets a whole lot consumes: the historical grid, and the placement with the workshop's own distances. */
export const SheetLot = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('SheetLot'),
  revision: text,
  scope,
  sha256,
  coupon_id: nullable(text),
  quantities_known: Schema.Boolean,
  pieces: Schema.Array(
    Schema.Struct({
      id: text,
      label: text,
      quantity: integer,
      width_mm: positive,
      height_mm: positive,
      sha256,
      mass_kg: optional(positive),
      cut_length_mm: optional(positive),
      piercings: optional(natural),
    }),
  ),
  stock: Schema.Struct({
    status: Schema.Literals(['confirmed', 'to_confirm', 'assumed']),
    reference: nullable(text),
    source: text,
    date: Schema.String,
    sheets: Schema.NonEmptyArray(sheet),
  }),
  rule: nullable(
    Schema.Struct({
      gap_mm: nonnegative,
      edge_mm: nonnegative,
      edges_deducted: Schema.Boolean,
      spacing_mm: nonnegative,
      around_cut_mm: nonnegative,
      rotations: Schema.Literals(['none', 'half_turn', 'quarter_turns', 'free']),
      face: Schema.Literals(['free', 'fixed']),
      status: Schema.Literals(['confirmed', 'provisional']),
      source: Schema.String,
      date: Schema.String,
    }),
  ),
  nominal: Schema.Struct({
    sheets: nullable(natural),
    gross_area_mm2: nullable(positive),
    missing: Schema.Array(text),
    complete: Schema.Boolean,
    by_format: Schema.Array(Schema.Struct({ sheet, sheets: integer })),
  }),
  mixed: nullable(
    Schema.Struct({
      sheet,
      sheets: natural,
      placed: Schema.Array(
        Schema.Struct({
          ...copy.fields,
          sheet: integer,
          x_mm: nonnegative,
          y_mm: nonnegative,
          width_mm: positive,
          height_mm: positive,
          turned: Schema.Boolean,
        }),
      ),
      missing: Schema.Array(copy),
      complete: Schema.Boolean,
      closest_mm: nullable(nonnegative),
      gross_area_mm2: nullable(positive),
      outside_percent: nullable(finite),
    }),
  ),
  unknown: Schema.Array(text),
  totals: Schema.Struct({
    mass_kg: positive,
    cut_length_mm: positive,
    piercings: natural,
    heaviest_kg: positive,
    handling_limit_kg: positive,
    handling_status: Schema.Literals(['confirmed', 'provisional']),
  }),
  note: text,
  authorizes_export: Schema.Literal(false),
  quotes: Schema.Struct({
    entries: Schema.Array(Schema.Struct({ id: quoteId, current: Schema.Boolean, changed: Schema.Array(text) })),
    comparison: nullable(
      Schema.Struct({
        basis: nullable(Schema.Literals(['total', 'lines'])),
        lines: Schema.Array(lineKey),
        amounts: Schema.Array(Schema.Struct({ id: quoteId, amount: nonnegative })),
        reason: Schema.String,
      }),
    ),
  }),
});
export type SheetLotData = typeof SheetLot.Type;
export const quoteRecordFields = { quote_id: quoteId };
