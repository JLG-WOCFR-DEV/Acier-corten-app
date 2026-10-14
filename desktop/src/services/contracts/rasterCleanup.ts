import { Schema } from 'effect';
import { nonnegative, natural, positive, sha256 } from './primitives.ts';

const bounded = (max: number) => nonnegative.check(Schema.isLessThanOrEqualTo(max));
const Metrics = Schema.Struct({ area_mm2: nonnegative, components: natural, holes: natural, vertices: natural });
const measured = { before: Metrics, after: Metrics };
const change = { ...measured, boundary_deviation_mm: nonnegative, difference_area_mm2: nonnegative };
const near = (a: number, b: number) => Math.abs(a - b) <= 1e-8 * Math.max(1, Math.abs(a), Math.abs(b));
export const RasterCleanup = Schema.Struct({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('RasterCleanup'),
  source_sha256: sha256,
  units: Schema.Literal('mm'),
  position: Schema.Literal('after_framing_before_panel_gaps'),
  recovery: Schema.Literal('input'),
  options: Schema.Struct({ dust_area_mm2: bounded(100), smoothing_mm: bounded(0.15), simplify_mm: bounded(0.15) }),
  limits: Schema.Struct({
    dust_area_mm2: Schema.Literal(100),
    smoothing_mm: Schema.Literal(0.15),
    simplify_mm: Schema.Literal(0.15),
    area_fraction: Schema.Literal(0.001),
    boundary_deviation_mm: positive,
  }),
  ...measured,
  stages: Schema.Tuple([
    Schema.Struct({ ...measured, operation: Schema.Literal('remove_metal_islands'), removed_area_mm2: nonnegative }),
    Schema.Struct({ ...change, operation: Schema.Literal('smooth') }),
    Schema.Struct({ ...change, operation: Schema.Literal('simplify') }),
  ]),
  boundary_deviation_mm: nonnegative,
  difference_area_mm2_after_dust: nonnegative,
}).check(
  Schema.makeFilter((v) => {
    const [dust, smooth, simplify] = v.stages;
    const same = (a: typeof v.before, b: typeof v.before) =>
      Object.entries(a).every(([k, n]) => near(n, b[k as keyof typeof b]));
    return (
      same(v.before, dust.before) &&
      same(dust.after, smooth.before) &&
      same(smooth.after, simplify.before) &&
      same(v.after, simplify.after) &&
      dust.after.components <= dust.before.components &&
      dust.after.holes <= dust.before.holes &&
      near(dust.removed_area_mm2, dust.before.area_mm2 - dust.after.area_mm2) &&
      (v.options.dust_area_mm2 > 0 || same(dust.before, dust.after)) &&
      [smooth, simplify].every((s) => s.before.components === s.after.components && s.before.holes === s.after.holes) &&
      smooth.boundary_deviation_mm <= v.options.smoothing_mm + 1e-8 &&
      simplify.boundary_deviation_mm <= v.options.simplify_mm + 1e-8 &&
      (v.options.smoothing_mm > 0 || (same(smooth.before, smooth.after) && smooth.difference_area_mm2 === 0)) &&
      (v.options.simplify_mm > 0 || (same(simplify.before, simplify.after) && simplify.difference_area_mm2 === 0)) &&
      v.boundary_deviation_mm <= v.limits.boundary_deviation_mm + 1e-8 &&
      v.difference_area_mm2_after_dust <= dust.after.area_mm2 * v.limits.area_fraction + 1e-8
    );
  }),
);
