import { Schema } from 'effect';
import { natural, nullable, optional, sha256 } from './primitives.ts';
import { ReviewEpochs } from './reviewJournal.ts';

export const ReviewDiagnostics = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ReviewDiagnostics'),
  scope: Schema.Literals(['cutting', 'dossier']),
  state: Schema.Literals([
    'missing',
    'reviewing',
    'accepted',
    'stale',
    'blocked',
    'invalid',
    'revoked',
    'awaiting_reviewer',
  ]),
  codes: Schema.Array(
    Schema.Literals([
      'journal_legacy',
      'journal_pending',
      'journal_inconsistent',
      'journal_unreadable',
      'journal_command_pending',
      'journal_busy',
      'not_started',
      'examination_remaining',
      'ready_to_confirm',
      'current_decision',
      'context_changed',
      'inputs_incomplete',
      'context_unavailable',
      'publication_invalid',
      'decision_withdrawn',
      'second_reviewer_required',
      'identity_required',
    ]),
  ).check(
    Schema.isMinLength(1),
    Schema.isMaxLength(3),
    Schema.makeFilter((codes) => new Set(codes).size === codes.length),
  ),
  journal: Schema.Struct({
    state: Schema.Literals(['legacy', 'pending', 'current', 'command_pending', 'inconsistent', 'unreadable', 'busy']),
    journal_id: nullable(Schema.String.check(Schema.makeFilter((value) => /^journal-[a-f0-9]{32}$/.test(value)))),
    sequence: natural.check(Schema.isLessThanOrEqualTo(100000)),
    head_sha256: nullable(sha256),
    epochs: nullable(ReviewEpochs),
  }).check(
    Schema.makeFilter((j) =>
      ['unreadable', 'busy'].includes(j.state)
        ? j.journal_id === null && j.head_sha256 === null && j.epochs === null && j.sequence === 0
        : j.head_sha256 !== null && j.epochs !== null && (j.state === 'legacy' || j.journal_id !== null),
    ),
  ),
  authorizes_export: Schema.Literal(false),
});
export const diagnosticFields = { diagnostics: optional(ReviewDiagnostics) };
type Projection = {
  status: string;
  context: { context_sha256: string } | null;
  journal_id: string | null;
  epoch: number | null;
  remaining: number;
  can_accept: boolean;
  can_second_review?: boolean;
  can_revoke?: boolean;
  diagnostics?: typeof ReviewDiagnostics.Type;
};
export function diagnosticsConsistent(scope: 'cutting' | 'dossier', value: Projection) {
  const d = value.diagnostics;
  if (!d) return true; // Historical snapshots have no versioned projection.
  const primary = {
    missing: 'not_started',
    reviewing: value.remaining ? 'examination_remaining' : 'ready_to_confirm',
    accepted: 'current_decision',
    stale: 'context_changed',
    blocked: value.context ? 'inputs_incomplete' : 'context_unavailable',
    invalid: 'publication_invalid',
    revoked: 'decision_withdrawn',
    awaiting_reviewer: 'second_reviewer_required',
  }[value.status];
  const journalCode = d.journal.state === 'current' ? null : `journal_${d.journal.state}`;
  const codes = [...(journalCode ? [journalCode] : []), primary];
  if (d.codes.includes('identity_required')) {
    if (!value.context || !['missing', 'reviewing'].includes(value.status) || value.can_accept) return false;
    codes.push('identity_required');
  }
  return (
    d.scope === scope &&
    d.state === value.status &&
    JSON.stringify(codes) === JSON.stringify(d.codes) &&
    (!value.context || (d.journal.journal_id === value.journal_id && d.journal.epochs?.[scope] === value.epoch)) &&
    (!['accepted', 'awaiting_reviewer', 'reviewing', 'missing', 'stale', 'revoked'].includes(value.status) ||
      ['current', 'command_pending'].includes(d.journal.state)) &&
    (!['unreadable', 'busy'].includes(d.journal.state) || value.status === 'blocked') &&
    (value.context !== null || (!value.can_accept && !value.can_revoke && !value.can_second_review))
  );
}
