import { hasControlChars } from '../../textGuards.ts';
import { Schema } from 'effect';
import { integer, nullable, optional, sha256, text } from './primitives.ts';

export const personId = text.check(Schema.makeFilter((value) => /^person-[a-f0-9]{32}$/.test(value)));
const name = text.check(
  Schema.isMaxLength(120),
  Schema.makeFilter((value) => value === value.trim() && !hasControlChars(value, { del: true })),
);
export const ReviewPeople = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ReviewPeople'),
  people: Schema.Array(Schema.Struct({ id: personId, name, created_utc: text })).check(Schema.isMaxLength(32)),
  active_id: nullable(personId),
  require_second_reviewer: Schema.Boolean,
}).check(
  Schema.makeFilter(
    (v) =>
      new Set(v.people.map((p) => p.id)).size === v.people.length &&
      (v.people.length > 0 ? v.people.some((p) => p.id === v.active_id) : v.active_id === null),
  ),
);
export const ReviewPeopleState = Schema.Struct({ value: ReviewPeople, etag: sha256 });
export const ReviewPeopleChange = Schema.Union([
  Schema.Struct({ action: Schema.Literal('create'), name }),
  Schema.Struct({ action: Schema.Literal('rename'), id: personId, name }),
  Schema.Struct({ action: Schema.Literal('select'), id: personId }),
  Schema.Struct({ action: Schema.Literal('policy'), required: Schema.Boolean }),
]);
export const ReviewAction = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('ReviewAction'),
  scope: Schema.Literals(['cutting', 'dossier']),
  action: Schema.Literals(['author', 'second_review', 'revoke']),
  record_sha256: sha256,
  identity_id: personId,
  declared_name: name,
  created_utc: text,
  actor_id: text.check(Schema.makeFilter((value) => /^actor-[a-f0-9]{32}$/.test(value))),
  publication_sequence: integer.check(Schema.isLessThanOrEqualTo(100000)),
  require_second_reviewer: Schema.Boolean,
  authorizes_export: Schema.Literal(false),
});
export const reviewAuthorFields = {
  author: optional(nullable(ReviewAction)),
  second_review: optional(nullable(ReviewAction)),
  can_second_review: optional(Schema.Boolean),
  can_revoke: optional(Schema.Boolean),
  record_sha256: optional(nullable(sha256)),
};
export function authorsConsistent(
  scope: 'cutting' | 'dossier',
  value: {
    status: string;
    author?: typeof ReviewAction.Type | null;
    second_review?: typeof ReviewAction.Type | null;
    can_second_review?: boolean;
    can_revoke?: boolean;
    record_sha256?: string | null;
  },
) {
  const a = value.author,
    b = value.second_review;
  return (
    (!a || (a.action === 'author' && a.scope === scope && a.record_sha256 === value.record_sha256)) &&
    (!b ||
      (!!a &&
        b.action === 'second_review' &&
        b.scope === scope &&
        b.record_sha256 === value.record_sha256 &&
        b.identity_id !== a.identity_id)) &&
    (!value.can_second_review || (!!a && !b && ['accepted', 'awaiting_reviewer'].includes(value.status))) &&
    (!value.can_revoke || (!!a && ['accepted', 'awaiting_reviewer'].includes(value.status))) &&
    (value.status !== 'awaiting_reviewer' || (!!a && a.require_second_reviewer && !b && scope === 'dossier'))
  );
}
const decision = Schema.Struct({
  status: Schema.Literal('accepted'),
  actor_id: ReviewAction.fields.actor_id,
  created_utc: text,
  authorizes_export: Schema.Literal(false),
});
export const ReviewHistory = Schema.Struct({
  scope: Schema.Literals(['cutting', 'dossier']),
  authorizes_export: Schema.Literal(false),
  records: Schema.Array(
    Schema.Struct({
      record_sha256: sha256,
      context_sha256: sha256,
      decision,
      author: nullable(ReviewAction),
      second_review: nullable(ReviewAction),
      revocation: nullable(ReviewAction),
      publication_verified: Schema.Boolean,
      state: Schema.Literals(['invalid', 'revoked', 'current', 'historical']),
    }),
  ).check(Schema.isMaxLength(256)),
}).check(
  Schema.makeFilter((history) =>
    history.records.every((row) => {
      if (row.state === 'current' && (!row.publication_verified || !row.author || row.revocation)) return false;
      if (row.state === 'revoked' && (!row.revocation || !row.publication_verified)) return false;
      const roles = [
        ['author', row.author],
        ['second_review', row.second_review],
        ['revoke', row.revocation],
      ] as const;
      return (
        roles.every(
          ([action, role]) =>
            !role ||
            (role.action === action && role.scope === history.scope && role.record_sha256 === row.record_sha256),
        ) &&
        (!row.second_review || (!!row.author && row.second_review.identity_id !== row.author.identity_id))
      );
    }),
  ),
);
export type ReviewPeopleData = typeof ReviewPeopleState.Type;
