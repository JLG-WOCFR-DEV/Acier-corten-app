import { Schema } from 'effect';
import { text, sha256, nullable, integer, natural, positive } from './primitives.ts';
import { workshopKeysV7 } from './workshop.ts';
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
const questionStatus = Schema.Literals(['confirmed', 'reconfirm', 'assumed', 'published', 'missing']);
/** Questions to ask the workshop, with what the project assumes and where each value comes from. */
export const SupplierQuestions = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('SupplierQuestions'),
  prepared: text,
  supplier: text,
  project_name: text,
  panel: Schema.Struct({
    width_mm: positive,
    height_mm: positive,
    thickness_mm: positive,
    count: integer,
  }),
  scope: Schema.Struct({ grade: nullable(text), thickness_mm: positive, process: text }),
  scope_text: text,
  groups: Schema.Array(
    Schema.Struct({
      id: text,
      label: text,
      rows: Schema.Array(
        Schema.Struct({
          key: text,
          label: text,
          question: text,
          status: questionStatus,
          status_label: text,
          values: Schema.Array(
            Schema.Struct({
              status: Schema.Literals(['confirmed', 'reconfirm', 'assumed', 'published']),
              status_label: text,
              text,
              scope: text,
              source: text,
              date: Schema.String,
              confirmed_by: Schema.String,
              reason: Schema.String,
            }),
          ),
        }),
      ),
    }),
  ),
  counts: Schema.Struct({
    confirmed: natural,
    reconfirm: natural,
    assumed: natural,
    published: natural,
    missing: natural,
  }),
  authorizes_order: Schema.Literal(false),
  text,
});
export type SupplierQuestionsData = typeof SupplierQuestions.Type;
// Oxymax's dated reply to one declared transmission (supplier_response.py).
export const supplierDecisions = ['accepted', 'accepted_with_reservations', 'refused'] as const;
const workshopKey = Schema.Literals(workshopKeysV7);
export const ConfirmedRules = Schema.Record(
  Schema.String,
  Schema.Struct({ value: text, measurement: nullable(Schema.Record(Schema.String, Schema.Json)) }),
).check(
  Schema.makeFilter((rules) => Object.keys(rules).every((k) => (workshopKeysV7 as readonly string[]).includes(k))),
);
const supplierResponseFields = {
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('SupplierResponse'),
  id: text.check(Schema.makeFilter((v) => /^response-[a-f0-9]{32}$/.test(v))),
  transmission_id: text.check(Schema.makeFilter((v) => /^transmission-[a-f0-9]{32}$/.test(v))),
  export_id: exportId,
  archive_sha256: sha256,
  revision: text,
  recorded_utc: text,
  response_date: text.check(Schema.makeFilter((v) => /^\d{4}-\d{2}-\d{2}$/.test(v))),
  reference: text.check(Schema.isMaxLength(120)),
  quantity: integer.check(Schema.isLessThanOrEqualTo(100000)),
  decision: Schema.Literals(supplierDecisions),
  reservations: Schema.String.check(Schema.isMaxLength(2000)),
  confirmed_rules: ConfirmedRules,
};
const reasoned = Schema.makeFilter(
  (r: { decision: string; reservations: string }) => r.decision === 'accepted' || r.reservations.trim().length > 0,
);
export const SupplierResponseRecord = Schema.Struct(supplierResponseFields).check(reasoned);
export const SupplierResponseRecords = Schema.Array(SupplierResponseRecord).check(
  Schema.isMaxLength(64),
  Schema.makeFilter((rows) => new Set(rows.map((r) => r.id)).size === rows.length),
);
export const SupplierResponses = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('SupplierResponses'),
  entries: Schema.Array(
    Schema.Struct({
      ...supplierResponseFields,
      // Who the dossier was declared sent to: the reply speaks for no other workshop.
      supplier: text,
      current: Schema.Boolean,
      rules_applied: Schema.Array(workshopKey),
      rules_pending: Schema.Array(workshopKey),
    }).check(reasoned),
  ).check(Schema.isMaxLength(64)),
});
