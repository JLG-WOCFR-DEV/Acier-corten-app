import { Schema } from 'effect';
import { integer, natural, nonnegative, nullable, positive, sha256, text } from './primitives.ts';
import { ruleOrigin } from './laserZones.ts';

export const couponSeries = ['bridges', 'necks', 'slots', 'tips', 'radii', 'density', 'bamboo'] as const;
export const couponSteps = ['wide', 'narrow'] as const;
export const CouponChoices = Schema.Struct({
  series: Schema.NonEmptyArray(Schema.Literals(couponSeries)),
  step: Schema.Literals(couponSteps),
});
const pieceKey = Schema.Literals(['references', 'graded', 'density', 'bamboo']);
const point = Schema.Tuple([Schema.Number, Schema.Number]);
const side = nullable(Schema.Literals(['below', 'at', 'above']));
const specimenFields = { id: text, piece: pieceKey, quantity: text, nominal: positive, unit: text, side };
const seriesFields = {
  key: Schema.Literals(couponSeries),
  code: text,
  title: text,
  unit: text,
  threshold: positive,
  rule: ruleOrigin,
};
const scope = Schema.Struct({ grade: nullable(text), thickness_mm: positive, process: text });
/** The coupon as it would be written: nothing is saved, nothing is approved. */
export const TrialCoupon = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('TrialCoupon'),
  revision: text,
  scope,
  choices: CouponChoices,
  pieces: Schema.NonEmptyArray(
    Schema.Struct({
      key: pieceKey,
      title: text,
      role: Schema.Literals(['reference', 'trial']),
      width_mm: positive,
      height_mm: positive,
      cut_length_mm: positive,
      mass_kg: positive,
    }),
  ),
  series: Schema.Array(Schema.Struct({ ...seriesFields, quantity: text, piece: pieceKey })),
  specimens: Schema.Array(Schema.Struct({ ...specimenFields, position_mm: point, label_mm: point })),
  omitted: Schema.Array(
    Schema.Struct({ series: Schema.Literals(couponSeries), nominal: positive, unit: text, reason: text }),
  ),
  notes: Schema.Array(text),
  sheet_svg: text,
  authorizes_export: Schema.Literal(false),
});
export type TrialCouponData = typeof TrialCoupon.Type;

const day = text.check(Schema.makeFilter((v) => /^\d{4}-\d{2}-\d{2}$/.test(v)));
const couponId = text.check(Schema.makeFilter((v) => /^coupon-[a-f0-9]{32}$/.test(v)));
/** One dated reading of a cut coupon. A blank specimen is left out; a figure always carries its doubt. */
export const CouponReading = Schema.Struct({
  measured_on: day,
  person: text,
  instrument: text,
  rows: Schema.NonEmptyArray(
    Schema.Struct({
      id: text,
      value: nullable(nonnegative),
      uncertainty: nullable(positive),
      observation: Schema.String.check(Schema.isMaxLength(500)),
    }),
  ),
});
export const CouponRecord = Schema.Struct({
  id: couponId,
  created_utc: text,
  revision_id: text,
  scope,
  choices: CouponChoices,
  pieces: Schema.Array(
    Schema.Struct({
      key: pieceKey,
      title: text,
      width_mm: positive,
      height_mm: positive,
      dxf: text,
      dxf_sha256: sha256,
    }),
  ),
  series: Schema.Array(Schema.Struct(seriesFields)),
  specimens: Schema.Array(Schema.Struct(specimenFields)),
  archive_name: text,
  archive_sha256: sha256,
  readings: Schema.Array(Schema.Struct({ ...CouponReading.fields, recorded_utc: text })),
});
export type CouponRecordData = typeof CouponRecord.Type;
/** Who took a coupon's picture, who allowed it to be kept, and which specimens it shows: none means the whole coupon. */
export const CouponPhotoNote = Schema.Struct({
  specimens: Schema.Array(text),
  taken_on: day,
  person: text,
  permission: text,
  caption: Schema.String.check(Schema.isMaxLength(500)),
});
const CouponPhoto = Schema.Struct({
  ...CouponPhotoNote.fields,
  id: text,
  added_utc: text,
  coupon_id: couponId,
  archive_sha256: sha256,
  revision_id: text,
  file: text,
  original_name: text,
  sha256,
  pixels: Schema.Tuple([integer, integer]),
  has_location: Schema.Boolean,
  withdrawn_utc: nullable(text),
});
export type CouponPhotoData = typeof CouponPhoto.Type;
/** The pictures as their files are now: only an unchanged one is shown. */
export const CouponPhotos = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('CouponPhotos'),
  coupon_id: couponId,
  photos: Schema.Array(
    Schema.Struct({
      id: text,
      state: Schema.Literals(['ok', 'missing', 'changed']),
      image: nullable(text.check(Schema.makeFilter((value) => value.startsWith('data:image/jpeg;base64,')))),
    }),
  ),
});
export type CouponPhotosData = typeof CouponPhotos.Type;
export const couponExportFields = {
  file: text,
  sha256,
  coupon_id: couponId,
  authorizes_production: Schema.Literal(false),
};
export const couponReadingFields = { coupon_id: couponId, readings: integer, rules_changed: Schema.Literal(false) };
const couponRuleKey = Schema.Literals(['bridges', 'slots', 'inner_radius', 'cut_density']);
export const CouponProfileProposal = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('CouponProfileProposal'),
  coupon_id: couponId,
  archive_sha256: sha256,
  revision_id: text,
  scope,
  profile_etag: text,
  measured_on: nullable(day),
  reference_warnings: Schema.Array(text),
  series_status: Schema.Array(
    Schema.Struct({
      key: Schema.Literals(couponSeries),
      code: text,
      title: text,
      unit: text,
      measured_count: natural,
      total_count: natural,
      complete: Schema.Boolean,
      missing_ids: Schema.Array(text),
      rule_key: nullable(couponRuleKey),
      proposed_value: nullable(positive),
      max_uncertainty: nullable(positive),
      reason: Schema.String,
    }),
  ),
  proposals: Schema.Array(
    Schema.Struct({
      rule_key: couponRuleKey,
      rule_label: text,
      series_key: Schema.Literals(couponSeries),
      series_title: text,
      value: positive,
      unit: text,
      uncertainty: positive,
      measured_on: day,
      person: text,
      current_value: Schema.String,
      current_status: text,
      source_preview: text,
    }),
  ),
  rules_changed: Schema.Literal(false),
});
export type CouponProfileProposalData = typeof CouponProfileProposal.Type;
export const couponProfileApplyFields = {
  coupon_id: couponId,
  applied_rules: Schema.NonEmptyArray(couponRuleKey),
  profile_etag: text,
};
