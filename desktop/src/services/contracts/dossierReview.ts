import { Schema } from 'effect';
import { integer, natural, nullable, panel, positive, sha256, text } from './primitives.ts';
import { CuttingReviewRecord } from './cuttingReview.ts';
import { reviewAuthorFields, authorsConsistent } from './reviewPeople.ts';
import { diagnosticFields, diagnosticsConsistent } from './reviewDiagnostics.ts';
export const DossierChoices = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('DossierReviewChoices'),
  panel_count: panel,
  pieces: Schema.Array(
    Schema.Struct({
      panel,
      bending_required: Schema.Boolean,
      selected_report_id: nullable(text.check(Schema.isMaxLength(160))),
    }),
  ).check(Schema.isMinLength(1), Schema.isMaxLength(3)),
}).check(
  Schema.makeFilter(
    (value) => value.pieces.length === value.panel_count && value.pieces.every((p, i) => p.panel === i + 1),
  ),
);
export const DossierChoicesState = Schema.Struct({
  choices: DossierChoices,
  etag: sha256,
  state: Schema.Literals(['missing', 'current', 'stale']),
});
export const SavedDossierContext = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ReviewContext'),
  scope: Schema.Literal('dossier'),
  matrix_version: Schema.Literal(2),
  geometry_eligible: Schema.Boolean,
  reasons: Schema.Array(text),
  context_sha256: sha256,
  bindings: Schema.Struct({
    cutting_context_sha256: sha256,
    pieces_sha256: sha256,
    material_sha256: sha256,
    workshop_profile_sha256: sha256,
    choices_sha256: sha256,
    bending_sha256: sha256,
    reports_sha256: sha256,
    checklist_sha256: sha256,
    cutting_review_sha256: sha256,
    pieces: Schema.Array(
      Schema.Struct({
        panel,
        quantity: nullable(integer.check(Schema.isLessThanOrEqualTo(10000))),
        width_mm: positive,
        height_mm: positive,
        thickness_mm: positive,
        wkt_sha256: sha256,
      }),
    ).check(
      Schema.isMinLength(1),
      Schema.isMaxLength(3),
      Schema.makeFilter((rows) => rows.every((row, i) => row.panel === i + 1)),
    ),
  }),
}).check(Schema.makeFilter((value) => value.geometry_eligible === (value.reasons.length === 0)));
export const DossierReviewRecord = Schema.Struct({
  ...CuttingReviewRecord.fields,
  kind: Schema.Literal('DossierReview'),
  matrix_version: Schema.Literal(2),
});
export const DossierReview = Schema.Struct({
  ...diagnosticFields,
  ...reviewAuthorFields,
  status: Schema.Literals([
    'missing',
    'reviewing',
    'accepted',
    'stale',
    'blocked',
    'invalid',
    'revoked',
    'awaiting_reviewer',
  ]),
  context: nullable(SavedDossierContext),
  journal_id: nullable(CuttingReviewRecord.fields.journal_id),
  epoch: nullable(CuttingReviewRecord.fields.epoch),
  items: Schema.Array(
    Schema.Struct({
      id: text.check(Schema.isMaxLength(160)),
      panel: nullable(panel),
      kind: Schema.Literals(['cutting', 'piece', 'material', 'workshop', 'choices', 'bending', 'mechanics']),
      label: text,
      message: text,
      state: Schema.Literals(['complete', 'missing', 'stale', 'warning', 'not_required', 'invalid']),
      action: nullable(
        Schema.Literals(['cutting', 'quantities', 'material', 'workshop', 'choices', 'bending', 'mechanics']),
      ),
      blocking: Schema.Boolean,
      requires_examination: Schema.Boolean,
      examined: Schema.Boolean,
    }).check(
      Schema.makeFilter(
        (item) =>
          (!item.examined || item.requires_examination) &&
          item.blocking === ['missing', 'stale', 'invalid'].includes(item.state) &&
          (item.state !== 'not_required' || !item.requires_examination),
      ),
    ),
  ),
  remaining: natural,
  can_accept: Schema.Boolean,
  decision: CuttingReviewRecord.fields.decision,
  reason: nullable(text),
  qualification_status: Schema.Literal('not_evaluated'),
  authorizes_export: Schema.Literal(false),
}).check(
  Schema.makeFilter((value) => {
    const remaining = value.items.filter((item) => item.requires_examination && !item.examined).length;
    const ready = value.context?.geometry_eligible === true && value.items.every((item) => !item.blocking);
    return (
      authorsConsistent('dossier', value) &&
      diagnosticsConsistent('dossier', value) &&
      new Set(value.items.map((item) => item.id)).size === value.items.length &&
      remaining === value.remaining &&
      (value.context === null
        ? value.journal_id === null && value.epoch === null && value.status === 'blocked'
        : value.journal_id !== null && value.epoch !== null) &&
      (value.context !== null || value.items.length === 0) &&
      (value.context === null ||
        value.items.filter((item) => item.kind === 'piece').length === value.context.bindings.pieces.length) &&
      (value.decision !== null) === (value.status === 'accepted') &&
      (!value.can_accept || (ready && remaining === 0 && value.status === 'reviewing')) &&
      (value.status !== 'accepted' || (ready && remaining === 0 && !value.can_accept))
    );
  }),
);
export type DossierReviewData = typeof DossierReview.Type;
export type DossierChoicesData = typeof DossierChoicesState.Type;
