import { Schema } from 'effect';
import { Finding } from './geometry.ts';
import { CuttingReviewContext } from './reviewContext.ts';
import { integer, natural, nullable, panel, sha256, text } from './primitives.ts';
import { reviewAuthorFields, authorsConsistent } from './reviewPeople.ts';
import { diagnosticFields, diagnosticsConsistent } from './reviewDiagnostics.ts';

const journalId = text.check(Schema.makeFilter((value) => /^journal-[a-f0-9]{32}$/.test(value)));
const actorId = text.check(Schema.makeFilter((value) => /^actor-[a-f0-9]{32}$/.test(value)));
const epoch = natural.check(Schema.isLessThanOrEqualTo(Number.MAX_SAFE_INTEGER));
const decision = Schema.Struct({
  status: Schema.Literal('accepted'),
  actor_id: actorId,
  created_utc: text,
  authorizes_export: Schema.Literal(false),
});
export const CuttingReviewRecord = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('CuttingReview'),
  context_sha256: sha256,
  matrix_version: Schema.Literal(1),
  journal_id: journalId,
  epoch,
  publication_sequence: integer.check(Schema.isLessThanOrEqualTo(100000)),
  examined: Schema.Array(text.check(Schema.isMaxLength(160))).check(
    Schema.isMaxLength(10000),
    Schema.makeFilter((items) => new Set(items).size === items.length),
  ),
  decision: nullable(decision),
});

export const CuttingReview = Schema.Struct({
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
  context: nullable(CuttingReviewContext),
  journal_id: nullable(journalId),
  epoch: nullable(epoch),
  items: Schema.Array(
    Schema.Struct({
      id: text,
      panel,
      kind: Schema.Literals(['panel', 'finding']),
      finding: nullable(Finding),
      examined: Schema.Boolean,
    }).check(Schema.makeFilter((item) => (item.kind === 'finding') === (item.finding !== null))),
  ),
  remaining: natural,
  can_accept: Schema.Boolean,
  decision: nullable(decision),
  reason: nullable(text),
  authorizes_export: Schema.Literal(false),
}).check(
  Schema.makeFilter((review) => {
    const ids = new Set(review.items.map((item) => item.id));
    const remaining = review.items.filter((item) => !item.examined).length;
    return (
      authorsConsistent('cutting', review) &&
      diagnosticsConsistent('cutting', review) &&
      ids.size === review.items.length &&
      remaining === review.remaining &&
      (review.context === null
        ? review.journal_id === null && review.epoch === null && review.status === 'blocked'
        : review.journal_id !== null && review.epoch !== null) &&
      (review.context !== null || review.items.length === 0) &&
      (review.context === null ||
        review.items.filter((item) => item.kind === 'panel').length === review.context.bindings.panels.length) &&
      (review.decision !== null) === (review.status === 'accepted') &&
      (!review.can_accept ||
        (review.context?.geometry_eligible === true && remaining === 0 && review.status === 'reviewing')) &&
      (review.status !== 'accepted' ||
        (review.decision !== null &&
          remaining === 0 &&
          review.context?.geometry_eligible === true &&
          !review.can_accept))
    );
  }),
);
export type CuttingReviewData = typeof CuttingReview.Type;
