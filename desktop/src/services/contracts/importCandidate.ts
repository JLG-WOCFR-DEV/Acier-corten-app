import { Schema } from 'effect';
import {
  Settings,
  SettingsInput,
  MechanicalInput,
  Raster,
  nullable,
  text,
  sha256,
  finite,
  positive,
  natural,
  optional,
  record,
} from './primitives.ts';
import { Source } from './project.ts';
import { ImportFraming } from './framing.ts';
import { PanelReport, Roundtrip } from './geometry.ts';

export const candidateId = text.check(Schema.makeFilter((v) => /^import-[a-f0-9]{24}$/.test(v)));
const State = record({
  settings: Settings,
  mechanical: MechanicalInput,
  raster: Raster,
  source: Source,
  active_revision: nullable(text),
  dirty: Schema.Boolean,
  source_cursor: natural,
  import_framing: nullable(ImportFraming),
});
const Normalization = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('SvgNormalization'),
  original_sha256: sha256,
  normalized_sha256: sha256,
  physical_size_mm: Schema.Tuple([positive, positive]),
  viewport: Schema.Tuple([finite, finite, positive, positive]),
  source_to_project_mm: Schema.Tuple([positive, finite, finite, positive, finite, finite]),
  project_scale: positive,
  preserve_aspect_ratio: text,
  css_px_per_inch: Schema.Literal(96),
  removed_unused_defs: natural,
  removed_editor_metadata: natural,
  area_difference_mm2: finite,
  roundtrip: Roundtrip,
  recovery: Schema.Literal('original'),
  // Absent from candidates prepared before thick strokes could be converted or ignored.
  strokes: optional(Schema.Literals(['refuse', 'metal', 'ignore'])),
  svg_read: optional(record({ strokes_converted: natural, strokes_ignored: natural, symbols_resolved: natural })),
});
export const ImportCandidate = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ImportCandidate'),
  id: candidateId,
  path: text,
  expected_updated_utc: text,
  expected_source_sha256: sha256,
  expected_revision: nullable(text),
  requested_settings: SettingsInput,
  requested_mechanical: MechanicalInput,
  requested_raster: Raster,
  settings: Settings,
  mechanical: MechanicalInput,
  raster: Raster,
  normalization: nullable(Normalization),
  before_settings: nullable(Settings),
  before_panels: Schema.Array(PanelReport),
  after_panels: Schema.Array(PanelReport),
  before: State,
  after: State,
  revision: record({
    id: text,
    directory: text,
    created_utc: text,
    settings: Settings,
    raster: Raster,
    source_sha256: sha256,
    report_sha256: sha256,
  }),
  files: Schema.Record(text, sha256),
  before_sha256: sha256,
  after_sha256: sha256,
  sha256,
  purpose: Schema.Literal('checked_import_candidate_not_applied'),
  persisted: Schema.Literal(true),
  applied: Schema.Literal(false),
}).check(
  Schema.makeFilter(
    (v) =>
      v.after_panels.length === v.settings.panels &&
      v.after_panels.every((p, i) => p.index === i + 1 && p.preview_svg.length <= 1024 * 1024) &&
      v.before.source.sha256 === v.expected_source_sha256 &&
      v.before.active_revision === v.expected_revision &&
      v.after.active_revision === v.revision.id &&
      v.after.source.sha256 === v.revision.source_sha256 &&
      !v.after.dirty &&
      (!v.normalization ||
        (v.normalization.original_sha256 === v.expected_source_sha256 &&
          v.normalization.normalized_sha256 === v.after.source.sha256 &&
          v.normalization.roundtrip.passed)) &&
      new TextEncoder().encode(JSON.stringify(v)).byteLength <= 8 * 1024 * 1024,
  ),
);
