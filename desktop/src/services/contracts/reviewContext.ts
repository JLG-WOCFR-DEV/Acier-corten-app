import { Schema } from 'effect';
import { integer, nullable, panel, positive, sha256, text } from './primitives.ts';

// A4.01 binds content only. Publication, journal verification and export gates
// are added by A4.02–A4.07; these schemas confer no approval or authority.
const fields = {
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ReviewContext'),
  matrix_version: Schema.Literal(1),
  geometry_eligible: Schema.Boolean,
  reasons: Schema.Array(text),
  context_sha256: sha256,
};
const panels = Schema.Array(
  Schema.Struct({
    panel,
    wkt_sha256: sha256,
    svg_sha256: sha256,
    dxf_sha256: nullable(sha256),
  }),
).check(
  Schema.isMinLength(1),
  Schema.isMaxLength(3),
  Schema.makeFilter((rows) => rows.every((row, index) => row.panel === index + 1)),
);
const pieces = Schema.Array(
  Schema.Struct({
    panel,
    quantity: integer.check(Schema.isLessThanOrEqualTo(10000)),
    width_mm: positive,
    height_mm: positive,
    thickness_mm: positive,
    wkt_sha256: sha256,
  }),
).check(
  Schema.isMinLength(1),
  Schema.isMaxLength(3),
  Schema.makeFilter((rows) => rows.every((row, index) => row.panel === index + 1)),
);
export const CuttingReviewContext = Schema.Struct({
  ...fields,
  scope: Schema.Literal('cutting'),
  bindings: Schema.Struct({
    revision_id: text,
    report_sha256: sha256,
    source_sha256: sha256,
    parameters_sha256: sha256,
    geometry_sha256: sha256,
    controls_sha256: sha256,
    observations_sha256: sha256,
    panels,
  }),
}).check(
  Schema.makeFilter(
    (context) =>
      context.geometry_eligible === (context.reasons.length === 0) &&
      (!context.geometry_eligible || context.bindings.panels.every((row) => row.dxf_sha256 !== null)),
  ),
);
export const DossierReviewContext = Schema.Struct({
  ...fields,
  scope: Schema.Literal('dossier'),
  bindings: Schema.Struct({
    cutting_context_sha256: sha256,
    pieces_sha256: sha256,
    material_sha256: sha256,
    workshop_profile_sha256: sha256,
    pieces,
  }),
}).check(Schema.makeFilter((context) => context.geometry_eligible === (context.reasons.length === 0)));
export const ReviewContext = Schema.Union([CuttingReviewContext, DossierReviewContext]);
export const ReviewDecisionBinding = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ReviewDecisionBinding'),
  matrix_version: Schema.Literal(1),
  scope: Schema.Literals(['cutting', 'dossier']),
  status: Schema.Literals(['accepted', 'rejected', 'revoked']),
  context_sha256: sha256,
});
export const ReviewContextMatch = Schema.Struct({
  state: Schema.Literals(['matched', 'missing', 'future', 'rejected', 'revoked', 'stale', 'invalid', 'blocked']),
  context_matches: Schema.Boolean,
  authorizes_export: Schema.Literal(false),
}).check(Schema.makeFilter((value) => value.context_matches === (value.state === 'matched')));
