import { Schema } from 'effect';
import { finite, nonnegative, positive, record, sha256, panel } from './primitives.ts';
import { MIN_PLACE_ZOOM } from '../../importFraming.ts';

const fraction = nonnegative.check(Schema.isLessThanOrEqualTo(1));
export const FramingOptions = Schema.Struct({
  mode: Schema.Literals(['crop', 'pad', 'adapt', 'place']),
  position_x: fraction,
  position_y: fraction,
  zoom: positive.check(Schema.isGreaterThanOrEqualTo(MIN_PLACE_ZOOM), Schema.isLessThanOrEqualTo(10)),
  margin: nonnegative.check(Schema.isLessThanOrEqualTo(0.45)),
  motif: Schema.optionalKey(Schema.Literals(['metal', 'cut'])),
}).check(
  Schema.makeFilter(
    (v) =>
      (v.mode === 'place' || v.zoom >= 1) &&
      (v.mode === 'crop' || v.mode === 'place' || v.zoom === 1) &&
      (v.mode === 'pad' || v.margin === 0) &&
      (v.mode !== 'adapt' || (v.position_x === 0.5 && v.position_y === 0.5)),
  ),
);
export const FrameDimensions = Schema.Struct({
  panel_width_mm: positive,
  panel_height_mm: positive,
  panels: panel,
  gap_mm: nonnegative,
});
const fields = { schema_version: Schema.Literal(1), source_sha256: sha256, options: FramingOptions };
export const ImportFraming = record(fields);
const bounds = Schema.Tuple([finite, finite, finite, finite]);
export const FramingReceipt = record({
  ...fields,
  kind: Schema.Literal('ImportFraming'),
  source_bounds_mm: bounds,
  visible_input_box: bounds,
  clipped: Schema.Boolean,
  margin_fill: Schema.Literals(['void', 'metal']),
  recovery: Schema.Literal('input'),
});
