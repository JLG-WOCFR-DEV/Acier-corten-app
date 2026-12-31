import { Schema } from 'effect';
import { finite, integer, natural, nonnegative, nullable, positive, record, sha256, panel } from './primitives.ts';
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
const corner = Schema.Tuple([fraction, fraction]);
/** Corners of the panel on the photograph: top left, top right, bottom right, bottom left (`straighten.py`). */
export const StraightenCorners = Schema.Tuple([corner, corner, corner, corner]);
export const Straightening = record({
  schema_version: Schema.Literal(1),
  photo_sha256: sha256,
  corners: StraightenCorners,
  size_px: Schema.Tuple([integer, integer]),
  density: positive.check(Schema.isLessThanOrEqualTo(1)),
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
/** Gaps of a vector motif in its source units (`motif_gaps.py`): scaled by the framing, never re-measured. */
const numbers = Schema.Array(finite);
const indices = Schema.Array(natural);
const gapsHead = { schema_version: Schema.Literal(1), kind: Schema.Literal('MotifGaps'), source_sha256: sha256 };
export const MotifGaps = Schema.Union([
  record({ ...gapsHead, status: Schema.Literal('unavailable'), reason: Schema.Literal('vector_source_required') }),
  record({
    ...gapsHead,
    status: Schema.Literal('available'),
    motif: Schema.Literals(['metal', 'cut']),
    source_box: Schema.Tuple([positive, positive]),
    tolerance: positive,
    thresholds: record({ bridge_mm: positive, border_mm: positive, hole_mm: positive, provisional: Schema.Boolean }),
    requested_reach: positive,
    reach: nonnegative,
    truncated: Schema.Boolean,
    islands: natural,
    pieces: natural,
    cutouts: record({
      count: natural,
      bounds: numbers,
      part: indices,
      width: Schema.Array(nonnegative),
      outline_gap: nullable(Schema.Array(nonnegative)),
      outline_point: nullable(numbers),
    }),
    pairs: record({
      count: natural,
      first: indices,
      second: indices,
      gap: Schema.Array(nonnegative),
      point: numbers,
    }),
  }),
]);
