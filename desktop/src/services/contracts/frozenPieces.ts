import { Schema } from 'effect';
import { integer, nullable, sha256, text } from './primitives.ts';
const purpose = Schema.Literal('preindustrial_validated_by_user');
const id = text.check(Schema.makeFilter((value) => /^frozen-[a-f0-9]{32}$/.test(value)));
export const FrozenPiecesReference = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('FrozenWorkshopPiecesReference'),
  purpose,
  id,
  directory: text,
  manifest_sha256: sha256,
  approval_sha256: sha256,
  revision: text,
  created_utc: text,
  authorizes_export: Schema.Literal(false),
}).check(Schema.makeFilter((value) => value.directory === `frozen-pieces/${value.id}`));
export const FrozenPiecesReferences = Schema.Array(FrozenPiecesReference).check(
  Schema.isMaxLength(16),
  Schema.makeFilter((rows) => new Set(rows.map((row) => row.id)).size === rows.length),
);
export const WorkshopPreparation = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('WorkshopPreparation'),
  purpose,
  state: Schema.Literals(['ready', 'blocked']),
  revision: nullable(text),
  approval_sha256: nullable(sha256),
  reason: nullable(text),
  authorizes_export: Schema.Literal(false),
}).check(
  Schema.makeFilter((value) =>
    value.state === 'ready'
      ? value.revision !== null && value.approval_sha256 !== null && value.reason === null
      : value.approval_sha256 === null && value.reason !== null,
  ),
);
export const FrozenPiecesInspection = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('FrozenWorkshopPieces'),
  purpose,
  manifest_sha256: sha256,
  approval_sha256: sha256,
  revision: text,
  panels: integer.check(Schema.isLessThanOrEqualTo(3)),
  files: integer.check(Schema.isLessThanOrEqualTo(100)),
  authorizes_export: Schema.Literal(false),
});

export const FrozenCuttingPlan = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('FrozenCuttingPlan'),
  purpose,
  source_manifest_sha256: sha256,
  revision: text,
  file: text,
  sha256,
  panels: integer.check(Schema.isLessThanOrEqualTo(3)),
  pages: integer,
  views_per_panel: Schema.Literal(2),
  unit: Schema.Literal('mm'),
  paper: Schema.Literal('A4_landscape'),
  scale_denominators: Schema.Array(integer),
  authorizes_export: Schema.Literal(false),
}).check(
  Schema.makeFilter((value) => value.pages === value.panels && value.scale_denominators.length === value.panels),
);

export const WorkshopPackageInspection = Schema.Struct({
  schema_version: Schema.Literal(2),
  kind: Schema.Literal('CuttingReviewPackage'),
  purpose,
  file: text,
  sha256,
  revision: text,
  panels: integer.check(Schema.isLessThanOrEqualTo(3)),
  quantities_by_panel: Schema.Array(integer.check(Schema.isLessThanOrEqualTo(10000))),
  pages: integer,
  bending_panels: Schema.Array(integer),
  frozen_manifest_sha256: sha256,
  approval_sha256: sha256,
  archive_verified: Schema.Literal(true),
  authorizes_export: Schema.Literal(false),
}).check(
  Schema.makeFilter(
    (value) =>
      value.pages === value.panels &&
      value.quantities_by_panel.length === value.panels &&
      value.bending_panels.every((p, i) => p <= value.panels && (i === 0 || p > value.bending_panels[i - 1])),
  ),
);
