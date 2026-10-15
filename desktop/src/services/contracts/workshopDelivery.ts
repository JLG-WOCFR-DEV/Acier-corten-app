import { Schema } from 'effect';
import { text, sha256, nullable } from './primitives.ts';
const exportId = text.check(Schema.makeFilter((v) => /^export-[a-f0-9]{32}$/.test(v)));
export const ConnectorReceipt = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('WorkshopConnectorReceipt'),
  state: Schema.Literal('sent_confirmed'),
  connector_id: text,
  receipt_id: text,
  export_id: exportId,
  archive_sha256: sha256,
  recipient: text,
  confirmed_utc: text,
  received: Schema.Literal('not_confirmed'),
  accepted: Schema.Literal('not_confirmed'),
});
// Reserved connector contract; there is no command that trusts one supplied by the client.
export const TransmissionDeclaration = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('WorkshopTransmissionDeclaration'),
  id: text.check(Schema.makeFilter((v) => /^transmission-[a-f0-9]{32}$/.test(v))),
  state: Schema.Literal('sent_declared'),
  source: Schema.Literal('local_declaration'),
  export_id: exportId,
  archive_sha256: sha256,
  recipient: text.check(
    Schema.isMaxLength(240),
    Schema.makeFilter((v) => !/\p{Cc}/u.test(v)),
  ),
  channel: Schema.Literals(['email', 'manual']),
  declared_utc: text,
  connector_receipt: Schema.Null,
  received: Schema.Literal('not_confirmed'),
  accepted: Schema.Literal('not_confirmed'),
});
export const TransmissionDeclarations = Schema.Array(TransmissionDeclaration).check(
  Schema.isMaxLength(128),
  Schema.makeFilter((rows) => new Set(rows.map((r) => r.id)).size === rows.length),
);
export const WorkshopDelivery = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('WorkshopDelivery'),
  entries: Schema.Array(
    Schema.Struct({
      export_id: exportId,
      archive_sha256: nullable(sha256),
      current: Schema.Boolean,
      state: Schema.Literals(['prepared', 'sent_declared']),
      declaration: nullable(TransmissionDeclaration),
      connector_receipt: Schema.Null,
      received: Schema.Literal('not_confirmed'),
      accepted: Schema.Literal('not_confirmed'),
    }).check(
      Schema.makeFilter(
        (r) =>
          (r.state === 'sent_declared') === (r.declaration !== null) &&
          (!r.declaration ||
            (r.declaration.export_id === r.export_id && r.declaration.archive_sha256 === r.archive_sha256)),
      ),
    ),
  ).check(
    Schema.isMaxLength(32),
    Schema.makeFilter((rows) => new Set(rows.map((r) => r.export_id)).size === rows.length),
  ),
  authorizes_export: Schema.Literal(false),
});
export const WorkshopDeliverySummary = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('WorkshopDeliverySummary'),
  export_id: exportId,
  archive_sha256: sha256,
  text: text,
  received: Schema.Literal('not_confirmed'),
  accepted: Schema.Literal('not_confirmed'),
  authorizes_export: Schema.Literal(false),
});
