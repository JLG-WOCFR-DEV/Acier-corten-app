import { Schema } from 'effect';
import { text, sha256, natural, nullable } from './primitives.ts';
const id = text.check(Schema.makeFilter((value) => /^export-[a-f0-9]{32}$/.test(value)));
const state = Schema.Literals(['preparing', 'prepared', 'publishing', 'published', 'cancelled']);
const identity = Schema.Struct({
  device: text.check(Schema.makeFilter((v) => /^[0-9]{1,30}$/.test(v))),
  inode: text.check(Schema.makeFilter((v) => /^[0-9]{1,30}$/.test(v))),
});
export const WorkshopExport = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('WorkshopExport'),
  purpose: Schema.Literal('preindustrial_validated_by_user'),
  id,
  directory: text,
  state,
  frozen_id: text.check(Schema.makeFilter((v) => /^frozen-[a-f0-9]{32}$/.test(v))),
  frozen_manifest_sha256: sha256,
  approval_sha256: sha256,
  revision: text,
  context: Schema.Struct({
    journal_id: text.check(Schema.makeFilter((v) => /^journal-[a-f0-9]{32}$/.test(v))),
    epochs: Schema.Struct({ cutting: natural, dossier: natural }),
    relevance_sha256: sha256,
    decisions_sha256: sha256,
    profile_sha256: sha256,
  }),
  prepare_request_id: nullable(text.check(Schema.makeFilter((v) => /^[A-Za-z0-9_-]{1,128}$/.test(v)))),
  created_utc: text,
  prepared_utc: nullable(text),
  published_utc: nullable(text),
  cancelled_utc: nullable(text),
  archive_sha256: nullable(sha256),
  destination: nullable(text),
  publication_token: nullable(text.check(Schema.makeFilter((v) => /^[a-f0-9]{32}$/.test(v)))),
  destination_identity: nullable(identity),
}).check(
  Schema.makeFilter(
    (v) =>
      v.directory === `workshop-exports/${v.id}` &&
      (v.destination === null) === (v.publication_token === null) &&
      (v.state !== 'preparing' || [v.archive_sha256, v.prepared_utc, v.destination].every((x) => x === null)) &&
      (!['prepared', 'publishing', 'published'].includes(v.state) ||
        (v.archive_sha256 !== null && v.prepared_utc !== null)) &&
      (v.state !== 'prepared' || v.destination === null) &&
      (!['publishing', 'published'].includes(v.state) || v.destination !== null) &&
      (v.state === 'published') === (v.published_utc !== null && v.destination_identity !== null) &&
      (v.state === 'cancelled') === (v.cancelled_utc !== null) &&
      (v.state === 'published' || (v.published_utc === null && v.destination_identity === null)),
  ),
);
export const WorkshopExportRecords = Schema.Array(WorkshopExport).check(
  Schema.isMaxLength(32),
  Schema.makeFilter((rows) => new Set(rows.map((r) => r.id)).size === rows.length),
);
export const WorkshopExports = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('WorkshopExports'),
  entries: Schema.Array(
    Schema.Struct({
      id,
      state,
      record_sha256: sha256,
      revision: text,
      archive_sha256: nullable(sha256),
      destination: nullable(text),
      current: Schema.Boolean,
      issue: nullable(text),
    }).check(
      Schema.makeFilter(
        (row) =>
          !row.current ||
          (['prepared', 'published'].includes(row.state) && row.issue === null && row.archive_sha256 !== null),
      ),
    ),
  ).check(
    Schema.isMaxLength(32),
    Schema.makeFilter((rows) => new Set(rows.map((r) => r.id)).size === rows.length),
  ),
  authorizes_export: Schema.Literal(false),
});
