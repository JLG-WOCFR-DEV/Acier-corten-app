import { Schema } from 'effect';
import { integer, natural, record } from './primitives.ts';

const identity = (prefix: string) =>
  Schema.String.check(Schema.makeFilter((value) => new RegExp('^' + prefix + '-[a-f0-9]{32}$').test(value)));
export const ReviewEpochs = record({
  cutting: natural.check(Schema.isLessThanOrEqualTo(Number.MAX_SAFE_INTEGER)),
  dossier: natural.check(Schema.isLessThanOrEqualTo(Number.MAX_SAFE_INTEGER)),
}).check(Schema.makeFilter((value) => Object.keys(value).length === 2));
export const ReviewJournalBinding = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ReviewJournalBinding'),
  journal_id: identity('journal'),
  transaction_id: identity('tx'),
  intent_sequence: integer.check(Schema.isLessThanOrEqualTo(100000)),
  epochs: ReviewEpochs,
}).check(Schema.makeFilter((value) => Object.keys(value).length === 6));
