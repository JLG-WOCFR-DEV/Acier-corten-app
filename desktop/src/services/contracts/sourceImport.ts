import { Schema } from 'effect';
import { FramingReceipt } from './framing.ts';
import { RasterCleanup } from './rasterCleanup.ts';
import { frameLayout } from '../../importFraming.ts';
import {
  finite,
  integer,
  nullable,
  optional,
  panel,
  positive,
  nonnegative,
  Reading,
  record,
  sha256,
  text,
} from './primitives.ts';

const matrix = Schema.Tuple([finite, finite, finite, finite, finite, finite]);
const localPath = text.check(
  Schema.makeFilter((value) => !/^(?:\/|\\|[a-zA-Z]:)/.test(value) && !value.split(/[\\/]/).includes('..')),
);
export const ImportFile = record({
  scope: Schema.Literals(['project', 'input_directory', 'revision']),
  path: localPath,
  sha256,
  bytes: nonnegative.check(Schema.isInt()),
  pixels_sha256: optional(sha256),
  width_px: optional(integer),
  height_px: optional(integer),
  mode: optional(Schema.Literal('RGB')),
});
export const SourceMetadata = record({
  status: Schema.Literals(['known', 'missing', 'unreadable']),
  format: text,
  units: nullable(Schema.Literals(['px', 'svg_user_unit', 'mm'])),
  width: nullable(positive),
  height: nullable(positive),
  physical_size_from_file: nullable(record({ width_mm: positive, height_mm: positive })),
  viewport: optional(Schema.Tuple([finite, finite, positive, positive])),
  raw_pixels: optional(Schema.Tuple([integer, integer])),
  orientation: optional(finite.check(Schema.isInt())),
  declared_width: optional(nullable(Schema.String)),
  declared_height: optional(nullable(Schema.String)),
  note: optional(Schema.String),
  reason: optional(Schema.String),
  insunits: optional(finite.check(Schema.isInt())),
});
const provenance = record({
  kind: Schema.Literals(['imported', 'catalog', 'generated_manual', 'generated_local', 'unknown']),
  reference: text,
  provider_connected: optional(Schema.Boolean),
});
export const ImportOrigin = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ImportOrigin'),
  original: ImportFile,
  metadata: SourceMetadata,
  provenance,
  sha256,
});
const close = (left: number, right: number) =>
  Math.abs(left - right) <= 1e-8 * Math.max(1, Math.abs(left), Math.abs(right));
const inversePair = (forward: readonly number[], inverse: readonly number[]) => {
  const [a, b, c, d, e, f] = forward;
  const [g, h, i, j, k, l] = inverse;
  return (
    close(a * g + c * h, 1) &&
    close(b * g + d * h, 0) &&
    close(a * i + c * j, 0) &&
    close(b * i + d * j, 1) &&
    close(a * k + c * l + e, 0) &&
    close(b * k + d * l + f, 0)
  );
};
const Orientation = record({
  operation: Schema.Literal('exif_orientation'),
  orientation: finite.check(Schema.isInt()),
  orientation_applied: integer.check(Schema.isLessThanOrEqualTo(8)),
  matrix,
  inverse: matrix,
  raw_pixels: Schema.Tuple([integer, integer]),
  normalized_pixels: Schema.Tuple([integer, integer]),
  recovery: Schema.Literal('original'),
}).check(Schema.makeFilter((value) => inversePair(value.matrix, value.inverse)));
const conversionFields = {
  operation: Schema.Literal('vectorization'),
  engine: Schema.Literal('vtracer'),
  threshold: integer.check(Schema.isLessThanOrEqualTo(254)),
  source_black_is_metal: Schema.Boolean,
  width_px: integer,
  height_px: integer,
  mm_per_pixel: positive,
  mm_per_pixel_y: positive,
  reversible_pixels: Schema.Literal(false),
  recovery: Schema.Literal('input'),
};
const receiptKeys = ['schema_version', 'kind', 'parameters', 'limits', 'source_sha256', 'normalization', 'artifacts'];
// Existing reports remain readable, but an incomplete new receipt cannot fall back
// to the legacy schema merely because StructWithRest retains unknown JSON fields.
const LegacyConversion = record({ ...conversionFields, version: text }).check(
  Schema.makeFilter((value) => receiptKeys.every((key) => !Object.hasOwn(value, key))),
);
const boundedInteger = (maximum: number) => integer.check(Schema.isLessThanOrEqualTo(maximum));
const artifact = record({
  path: localPath.check(Schema.makeFilter((value) => !/[\\/]/.test(value) && value !== '.')),
  sha256,
  bytes: boundedInteger(10 * 1024 * 1024),
});
const pixels = nonnegative.check(Schema.isInt());
// Written only when the exact mask was refused (raster.MASK_REPAIRS).
export const MaskRepair = record({
  version: Schema.Literal(1),
  scale: Schema.Literals([1, 2, 3]),
  smoothing_px: Schema.Literals([0, 3]),
  fragment_px: Schema.Literal(6),
  detail_px: Schema.Literal(3),
  metal_added_px: pixels,
  metal_removed_px: pixels,
});
const percent = nonnegative.check(Schema.isLessThanOrEqualTo(100));
/** Why the drawing read from the image may be wrong (`image_reading.assess`); absent when nothing suggests it. */
export const ReadingDoubt = record({
  reading: Reading,
  reasons: Schema.NonEmptyArray(Schema.Literals(['close_levels', 'colour_conflict'])),
  doubt_percent: percent,
  conflict_percent: percent,
  contrast_levels: Schema.Number,
});
const Conversion = record({
  ...conversionFields,
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('RasterVectorization'),
  version: Schema.Literal('0.6.15'),
  parameters: record({
    colormode: Schema.Literal('binary'),
    hierarchical: Schema.Literal('stacked'),
    mode: Schema.Literal('polygon'),
    filter_speckle: Schema.Literal(0),
    color_precision: Schema.Literal(6),
    layer_difference: Schema.Literal(16),
    corner_threshold: Schema.Literal(60),
    length_threshold: Schema.Literal(4),
    max_iterations: Schema.Literal(10),
    splice_threshold: Schema.Literal(45),
    path_precision: Schema.Literal(5),
  }),
  limits: record({
    max_pixels: boundedInteger(16_777_216),
    max_dimension: boundedInteger(8192),
    max_input_bytes: boundedInteger(64 * 1024 * 1024),
    max_output_bytes: boundedInteger(10 * 1024 * 1024),
    max_protocol_bytes: boundedInteger(64 * 1024),
    timeout_seconds: positive.check(Schema.isLessThanOrEqualTo(90)),
  }),
  source_sha256: sha256,
  orientation: finite.check(Schema.isInt()),
  normalization: record({
    version: Schema.Literal(1),
    units: Schema.Literal('px'),
    reader: Schema.Literal('strict_svg'),
    passed: Schema.Literal(true),
    boundary_deviation_px: nonnegative.check(Schema.isLessThanOrEqualTo(1e-7)),
    area_difference_px2: nonnegative,
    components: nonnegative.check(Schema.isInt()),
    holes: nonnegative.check(Schema.isInt()),
    isolated_pixels_recovered: optional(integer),
    // Absent from the traces made before 25 December 2026, whose slanted edges sat outside their shape.
    centering: optional(
      record({
        version: Schema.Literal(1),
        vertices: integer,
        vertices_kept: nonnegative.check(Schema.isInt()),
        max_shift_px: nonnegative.check(Schema.isLessThanOrEqualTo(1.5)),
      }),
    ),
  }),
  mask_repair: optional(MaskRepair),
  // Written only when the image is not read on its grey level.
  reading: optional(Schema.Literals(['red_green', 'red_blue'])),
  reading_doubt: optional(ReadingDoubt),
  artifacts: record({ svg: artifact, raw_svg: artifact, mask: artifact }),
}).check(
  Schema.makeFilter(
    (value) =>
      value.width_px * value.height_px <= value.limits.max_pixels &&
      Math.max(value.width_px, value.height_px) <= value.limits.max_dimension &&
      Object.values(value.artifacts).every(
        (item) =>
          typeof item === 'object' &&
          item !== null &&
          'bytes' in item &&
          typeof item.bytes === 'number' &&
          item.bytes <= value.limits.max_output_bytes,
      ),
  ),
);
const Preprocessing = Schema.Union([
  Orientation,
  record({
    operation: Schema.Literal('alpha_on_white_and_rgb'),
    reversible_pixels: Schema.Literal(false),
    recovery: Schema.Literal('original'),
  }),
  LegacyConversion,
  Conversion,
]);
export const SourceImportContract = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('SourceImportContract'),
  original: ImportFile,
  original_metadata: SourceMetadata,
  provenance,
  input: ImportFile,
  input_metadata: SourceMetadata,
  input_version: Schema.JsonObject,
  normalized: ImportFile,
  candidate: ImportFile,
  physical: record({
    units: Schema.Literal('mm'),
    width_mm: positive,
    height_mm: positive,
    panel_width_mm: positive,
    panels: panel,
    gap_mm: nonnegative,
  }),
  physical_mapping: record({ matrix, inverse: matrix, mm_per_unit: positive }),
  framing: optional(FramingReceipt),
  cleanup: optional(RasterCleanup),
  preprocessing: Schema.Array(Preprocessing),
  panel_windows: Schema.Array(
    record({
      panel,
      bounds_mm: Schema.Tuple([nonnegative, Schema.Literal(0), positive, positive]),
      to_panel: matrix,
      to_composition: matrix,
    }),
  ),
  gap_policy: Schema.Literal('remove_from_master'),
  gap_recovery: Schema.Literal('candidate'),
  context_sha256: sha256,
  sha256,
}).check(
  Schema.makeFilter((value) => {
    const p = value.physical,
      mapping = value.physical_mapping;
    if (
      !close(p.width_mm, p.panels * p.panel_width_mm + (p.panels - 1) * p.gap_mm) ||
      value.panel_windows.length !== p.panels ||
      !inversePair(mapping.matrix, mapping.inverse) ||
      !close(Math.abs(mapping.matrix[0]), mapping.mm_per_unit) ||
      !close(Math.abs(mapping.matrix[3]), mapping.mm_per_unit) ||
      mapping.matrix[1] !== 0 ||
      mapping.matrix[2] !== 0 ||
      value.input_metadata.status !== 'known' ||
      value.normalized.scope !== 'revision' ||
      value.candidate.scope !== 'revision'
    )
      return false;
    const info = value.input_metadata;
    if (value.cleanup && info.format !== 'raster') return false;
    if (value.framing && info.format !== 'raster' && info.format !== 'svg') return false;
    if (value.cleanup && value.cleanup.source_sha256 !== value.input.sha256) return false;
    if (!['svg', 'raster', 'dxf'].includes(info.format)) return false;
    if (info.format === 'raster') {
      const orientation = value.preprocessing[0],
        conversion = value.preprocessing[2];
      if (
        info.units !== 'px' ||
        value.preprocessing.length !== 3 ||
        !info.raw_pixels ||
        orientation?.operation !== 'exif_orientation' ||
        conversion?.operation !== 'vectorization' ||
        value.preprocessing[1]?.operation !== 'alpha_on_white_and_rgb' ||
        orientation.orientation !== info.orientation ||
        orientation.raw_pixels.some((v, i) => v !== info.raw_pixels?.[i]) ||
        orientation.normalized_pixels[0] !== info.width ||
        orientation.normalized_pixels[1] !== info.height ||
        value.normalized.width_px !== info.width ||
        value.normalized.height_px !== info.height ||
        conversion.width_px !== info.width ||
        conversion.height_px !== info.height ||
        !close(conversion.mm_per_pixel, mapping.mm_per_unit) ||
        !close(conversion.mm_per_pixel_y, mapping.mm_per_unit)
      )
        return false;
      if (
        Schema.is(Conversion)(conversion) &&
        (conversion.source_sha256 !== value.input.sha256 ||
          conversion.orientation !== info.orientation ||
          value.input.bytes > conversion.limits.max_input_bytes)
      )
        return false;
    } else if (value.preprocessing.length !== 0 || (info.format === 'svg' && info.units !== 'svg_user_unit'))
      return false;
    if (info.format === 'dxf') {
      if (
        info.units !== 'mm' ||
        info.insunits !== 4 ||
        !mapping.matrix.every((v, i) => close(v, [1, 0, 0, -1, 0, p.height_mm][i]))
      )
        return false;
    } else if (value.framing) {
      const box = info.format === 'svg' ? info.viewport : [0, 0, info.width, info.height];
      if (
        !box ||
        box.some((v) => v === null) ||
        value.framing.source_sha256 !== value.input.sha256 ||
        value.framing.margin_fill !== (value.framing.options.motif === 'cut' ? 'metal' : 'void')
      )
        return false;
      const [vx, vy, sw, sh] = box as number[];
      const expected = frameLayout(
        sw,
        sh,
        { panel_width_mm: p.panel_width_mm, panel_height_mm: p.height_mm, panels: p.panels, gap_mm: p.gap_mm },
        value.framing.options,
      );
      if (
        !expected ||
        !mapping.matrix.every((v, i) =>
          close(
            v,
            [expected.scale, 0, 0, expected.scale, expected.x - vx * expected.scale, expected.y - vy * expected.scale][
              i
            ],
          ),
        ) ||
        !value.framing.source_bounds_mm.every((v, i) =>
          close(v, [expected.x, expected.y, expected.x + expected.imageWidth, expected.y + expected.imageHeight][i]),
        ) ||
        !value.framing.visible_input_box.every((v, i) => close(v, expected.visible[i])) ||
        value.framing.clipped !== expected.clipped
      )
        return false;
    } else {
      const viewport = info.viewport ?? [0, 0, info.width, info.height];
      if (
        viewport[2] === null ||
        viewport[3] === null ||
        !close(viewport[2] * mapping.mm_per_unit, p.width_mm) ||
        !close(viewport[3] * mapping.mm_per_unit, p.height_mm) ||
        !mapping.matrix.every((v, i) =>
          close(
            v,
            [
              mapping.mm_per_unit,
              0,
              0,
              mapping.mm_per_unit,
              -viewport[0] * mapping.mm_per_unit,
              -viewport[1] * mapping.mm_per_unit,
            ][i],
          ),
        )
      )
        return false;
    }
    return value.panel_windows.every((window, index) => {
      const x = index * (p.panel_width_mm + p.gap_mm);
      return (
        window.panel === index + 1 &&
        close(window.bounds_mm[0], x) &&
        close(window.bounds_mm[2], x + p.panel_width_mm) &&
        close(window.bounds_mm[3], p.height_mm) &&
        window.to_panel.every((v, i) => close(v, [1, 0, 0, 1, -x, 0][i])) &&
        inversePair(window.to_panel, window.to_composition)
      );
    });
  }),
);
export const SourceImportSnapshot = record({
  state: Schema.Literals(['current', 'stale']),
  revision_id: text,
  contract: SourceImportContract,
});
