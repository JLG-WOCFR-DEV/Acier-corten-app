import { Schema } from 'effect';
import {
  Settings,
  Raster,
  Reading,
  integer,
  natural,
  nonnegative,
  optional,
  panel,
  sha256,
  text,
  nullable,
  positive,
} from './primitives.ts';
import { RasterCleanup } from './rasterCleanup.ts';
import { MaskRepair, ReadingDoubt } from './sourceImport.ts';

const layer = text.check(Schema.isMaxLength(1024 * 1024));
const share = nonnegative.check(Schema.isLessThanOrEqualTo(100));
/** Plausible readings of an image, best first (`image_reading.project_candidates`); none is applied. */
export const ImageReadings = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ImageReadings'),
  source_sha256: sha256,
  readings: Schema.Array(
    Schema.Struct({
      reading: Reading,
      threshold: integer.check(Schema.isLessThanOrEqualTo(254)),
      invert: Schema.Boolean,
      doubt_percent: share,
      detached_percent: share,
      metal_percent: share,
      thumbnail: layer.check(Schema.makeFilter((value) => value.startsWith('data:image/png;base64,'))),
    }),
  ).check(Schema.isMaxLength(6)),
});
export const ImportPreview = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ImportPreview'),
  purpose: Schema.Literal('transient_import_preview_not_revision'),
  persisted: Schema.Literal(false),
  path: text,
  updated_utc: text,
  source_sha256: sha256,
  base_revision: nullable(text),
  settings: Settings,
  raster: Raster,
  panel,
  context_sha256: sha256,
  units: Schema.Literal('mm'),
  reused_geometry: Schema.Boolean,
  layers: Schema.Struct({ source_svg: layer, mask_svg: nullable(layer), contours_svg: layer }),
  limits: Schema.Struct({ response_bytes: Schema.Literal(2 * 1024 * 1024), layer_chars: Schema.Literal(1024 * 1024) }),
  cleanup: nullable(RasterCleanup),
  mask_repair: optional(MaskRepair),
  reading_doubt: optional(ReadingDoubt),
  mm_per_pixel: optional(positive),
  // SVG reads only: strokes converted or ignored and symbols drawn through <use> (svg.read_svg).
  svg_read: optional(
    Schema.Struct({ strokes_converted: natural, strokes_ignored: natural, symbols_resolved: natural }),
  ),
}).check(
  Schema.makeFilter(
    (v) =>
      v.panel <= v.settings.panels &&
      (!v.mask_repair || v.mm_per_pixel !== undefined) &&
      (!v.cleanup ||
        (v.cleanup.source_sha256 === v.source_sha256 &&
          ['dust_area_mm2', 'smoothing_mm', 'simplify_mm'].every(
            (k) =>
              v.cleanup!.options[k as keyof typeof v.cleanup.options] === (v.raster[k as keyof typeof v.raster] ?? 0),
          ))) &&
      new TextEncoder().encode(JSON.stringify(v)).byteLength <= v.limits.response_bytes,
  ),
);
