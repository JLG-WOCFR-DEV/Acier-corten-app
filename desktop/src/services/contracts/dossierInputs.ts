import { hasControlChars } from '../../textGuards.ts';
import { Schema } from 'effect';
import { parseMaterialCurve } from '../../materialCurve.ts';
import { parseBendingStudy } from '../../bendingStudy.ts';
import { boundedText, finite, integer, nullable, panel, positive, sha256, text } from './primitives.ts';

const declaration = boundedText(2000).check(Schema.makeFilter((value) => !hasControlChars(value, { del: true })));
export const MonotonicCurve = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('MonotonicMaterialCurve'),
  units: Schema.Struct({ stress: Schema.Literal('MPa'), strain: Schema.Literal('1') }),
  stress_measure: Schema.Literal('cauchy'),
  strain_measure: Schema.Literal('equivalent_plastic_logarithmic'),
  grade: declaration,
  delivery_state: declaration,
  source: declaration,
  provenance: Schema.Literals(['synthetic', 'declared_external']),
  E_MPa: positive,
  poisson: finite,
  thickness_range_mm: Schema.Tuple([positive, positive]),
  test_orientation: Schema.Literals(['longitudinal', 'transverse', 'unknown']),
  temperature_C: nullable(finite),
  points: Schema.Array(Schema.Tuple([finite, positive])).check(Schema.isMinLength(2), Schema.isMaxLength(512)),
}).check(
  Schema.makeFilter((value) => {
    try {
      parseMaterialCurve(value);
      return true;
    } catch {
      return false;
    }
  }),
);
export const BendingDeclaration = Schema.Struct({
  grade: declaration,
  deliveryState: declaration,
  certificate: declaration,
  edges: declaration,
  curveSource: declaration,
  cyclicSource: declaration,
  damageSource: declaration,
  toolSource: declaration,
  limitSource: declaration,
  dieOpeningMm: nullable(positive),
  punchRadiusMm: nullable(finite.check(Schema.isGreaterThanOrEqualTo(0))),
  minRadiusMm: nullable(positive),
  minFlangeMm: nullable(positive),
  rolling: Schema.Literals(['unknown', 'X', 'Y']),
  method: Schema.Literals(['unknown', 'air', 'bottoming', 'coining']),
  limitsApplicable: Schema.Boolean,
  materialCurve: nullable(MonotonicCurve),
}).check(
  Schema.makeFilter((value) => {
    try {
      parseBendingStudy(value);
      return (
        !value.limitsApplicable ||
        (value.limitSource.trim().length > 0 && (value.minRadiusMm !== null || value.minFlangeMm !== null))
      );
    } catch {
      return false;
    }
  }),
);
export const BendingInput = Schema.Struct({
  panel,
  revision_id: text,
  geometry_sha256: sha256,
  dimensions: Schema.Struct({
    width_mm: positive,
    height_mm: positive,
    thickness_mm: positive,
    unit: Schema.Literal('mm'),
  }),
  spec: Schema.Struct({
    axis: Schema.Literals(['vertical', 'horizontal']),
    positionMm: positive,
    angleDeg: finite.check(Schema.isBetween({ minimum: -150, maximum: 150 })),
    radiusMm: positive,
  }),
  repeat: Schema.Boolean,
  study: BendingDeclaration,
}).check(
  Schema.makeFilter((row) => {
    const extent = row.spec.axis === 'vertical' ? row.dimensions.width_mm : row.dimensions.height_mm;
    const length =
      ((row.spec.radiusMm + row.dimensions.thickness_mm / 2) * Math.abs(row.spec.angleDeg) * Math.PI) / 180;
    return (
      Number.isFinite(length) &&
      row.spec.positionMm < extent &&
      row.spec.positionMm - length / 2 >= 0 &&
      row.spec.positionMm + length / 2 <= extent
    );
  }),
);
export const DossierInputs = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('DossierInputs'),
  quantities: nullable(
    Schema.Struct({
      panel_count: panel,
      unit: Schema.Literal('piece'),
      values: Schema.Array(integer.check(Schema.isLessThanOrEqualTo(10000))).check(
        Schema.isMinLength(1),
        Schema.isMaxLength(3),
      ),
    }).check(Schema.makeFilter((value) => value.values.length === value.panel_count)),
  ),
  bending: Schema.Array(BendingInput).check(
    Schema.isMaxLength(100),
    Schema.makeFilter(
      (rows) => new Set(rows.map((row) => JSON.stringify([row.revision_id, row.panel]))).size === rows.length,
    ),
  ),
  imports: Schema.Array(
    Schema.Struct({
      kind: Schema.Literals(['quantity', 'bending']),
      key: text.check(Schema.isMaxLength(2048)),
      raw: boundedText(100000).check(Schema.makeFilter((value) => new TextEncoder().encode(value).length <= 100000)),
      raw_sha256: sha256,
    }),
  ).check(Schema.isMaxLength(32)),
});
export const dossierInputFields = {
  inputs: DossierInputs,
  etag: sha256,
  quantity_state: Schema.Literals(['missing', 'current', 'stale']),
  qualification_status: Schema.Literal('not_evaluated'),
};
export const DossierInputState = Schema.Struct(dossierInputFields).check(
  Schema.makeFilter((state) => (state.quantity_state === 'missing') === (state.inputs.quantities === null)),
);
export type DossierInputData = typeof DossierInputState.Type;
