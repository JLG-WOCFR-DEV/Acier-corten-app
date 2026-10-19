import type { ViewData } from './plateGeometry';

/** Closed interval along one axis, in mm. */
export type Interval = [number, number];
type Ring = number[][];

/** A-A cuts along X at a height; B-B cuts along Y at an abscissa. */
export type Axis = 'horizontal' | 'vertical';

export type SectionCut = {
  axis: Axis;
  /** Height (horizontal cut) or abscissa (vertical cut) of the cut line, in mm from the bottom-left corner (Y up, as in ViewData). */
  at_mm: number;
  /** Metal crossed by the cut: along X left to right, or along Y bottom to top. */
  metal: Interval[];
  /** Narrowest metal interval of the cut: the bridge most likely to bend. */
  narrowest: Interval | null;
  /** Metal under the targeted finding when the cut goes through it. */
  target: Interval | null;
};

export type DetailWindow = {
  axis: Axis;
  x0: number;
  x1: number;
  /** Metal of the section, clipped to the window. */
  metal: Interval[];
  /** The bridge the window frames. */
  bridge: Interval;
};

/** A finding the cuts aim at, in ViewData coordinates. */
export type CutTarget = { code: string; x_mm: number; y_mm: number; axis: Axis };

export type Cuts = {
  /** Height of A-A. */
  a_mm: number;
  /** Abscissa of B-B, or null when A-A already shows the thinnest metal. */
  b_mm: number | null;
  target: CutTarget | null;
};

export type ViewSheet = {
  width_mm: number;
  height_mm: number;
  thickness_mm: number;
  /** Front face, Y down for SVG, even-odd fill. */
  front: string;
  /** Back face: the front mirrored about the vertical axis. */
  back: string;
  /** Metal seen from above (projection on X) and from the side (projection on Y). */
  top: Interval[];
  side: Interval[];
  /** A-A, then B-B when there is one. */
  sections: SectionCut[];
  detail: DetailWindow | null;
};

function rings(data: ViewData): Ring[] {
  return (data.polygons ?? []).flatMap((polygon) => [polygon.outer, ...polygon.holes]);
}

function path(data: ViewData, mirror: boolean): string {
  const x = (value: number) => (mirror ? data.width_mm - value : value);
  return rings(data)
    .filter((ring) => ring.length >= 3)
    .map((ring) => 'M' + ring.map(([px, py]) => `${round(x(px))},${round(data.height_mm - py)}`).join('L') + 'Z')
    .join('');
}

function round(value: number) {
  return Math.round(value * 1000) / 1000;
}

/** Union of closed intervals, sorted. */
export function mergeIntervals(intervals: Interval[]): Interval[] {
  const sorted = intervals.filter(([a, b]) => b > a).sort((p, q) => p[0] - q[0]);
  const merged: Interval[] = [];
  for (const [a, b] of sorted) {
    const last = merged[merged.length - 1];
    if (last && a <= last[1]) last[1] = Math.max(last[1], b);
    else merged.push([a, b]);
  }
  return merged;
}

/**
 * Each polygon is connected, so its shadow on an axis is one interval:
 * the union of those shadows is what an edge view shows.
 */
function projection(data: ViewData, axis: 0 | 1): Interval[] {
  return mergeIntervals(
    (data.polygons ?? [])
      .filter((polygon) => polygon.outer.length)
      .map((polygon) => {
        const values = polygon.outer.map((point) => point[axis]);
        return [Math.min(...values), Math.max(...values)] as Interval;
      }),
  );
}

/**
 * Metal crossed by the horizontal line at height `at` (or the vertical line at
 * abscissa `at`). Outer rings and holes of a valid panel never overlap, so
 * even-odd pairing of the crossings is exact. A vertex exactly on the line
 * counts once (half-open rule on each edge).
 */
export function sectionAt(data: ViewData, at: number, axis: Axis = 'horizontal'): Interval[] {
  const [u, v] = axis === 'horizontal' ? [0, 1] : [1, 0];
  const crossings: number[] = [];
  for (const ring of rings(data)) {
    for (let index = 0; index < ring.length; index++) {
      const p = ring[index],
        q = ring[(index + 1) % ring.length];
      if (p[v] > at !== q[v] > at) crossings.push(p[u] + ((at - p[v]) * (q[u] - p[u])) / (q[v] - p[v]));
    }
  }
  crossings.sort((a, b) => a - b);
  const metal: Interval[] = [];
  for (let index = 0; index + 1 < crossings.length; index += 2) metal.push([crossings[index], crossings[index + 1]]);
  return mergeIntervals(metal);
}

function narrowest(metal: Interval[]): Interval | null {
  return metal.reduce<Interval | null>(
    (best, interval) => (!best || interval[1] - interval[0] < best[1] - best[0] ? interval : best),
    null,
  );
}

/** Length of the panel across the cut lines of an axis: the range of `at`. */
function across(data: ViewData, axis: Axis) {
  return axis === 'horizontal' ? data.height_mm : data.width_mm;
}

/**
 * The most informative cut along an axis: the one through the thinnest metal
 * (the bridge or tongue most likely to bend), the number of bridges crossed
 * breaking ties. Equivalent cuts form bands; the middle of the band nearest to
 * the middle of the panel is returned, so the cut never grazes an outline.
 */
function scan(data: ViewData, axis: Axis, samples: number) {
  const span = across(data, axis);
  const scores = Array.from({ length: samples - 1 }, (_, index) => {
    const at = (span * (index + 1)) / samples;
    const metal = sectionAt(data, at, axis);
    const thin = narrowest(metal);
    return { at, count: metal.length, thinnest: thin ? thin[1] - thin[0] : Infinity };
  });
  const thinnest = Math.min(...scores.map((score) => score.thinnest));
  if (!Number.isFinite(thinnest)) return { at: span / 2, thinnest };
  const thin = (score: (typeof scores)[number]) => Math.abs(score.thinnest - thinnest) <= 1e-9;
  const count = Math.max(...scores.filter(thin).map((score) => score.count));
  const best = scores.map((score) => thin(score) && score.count === count);
  let choice = span / 2,
    distance = Infinity;
  for (let start = 0; start < best.length; start++) {
    if (!best[start] || (start > 0 && best[start - 1])) continue;
    let end = start;
    while (end + 1 < best.length && best[end + 1]) end++;
    const middle = (scores[start].at + scores[end].at) / 2;
    if (Math.abs(middle - span / 2) < distance) {
      choice = middle;
      distance = Math.abs(middle - span / 2);
    }
  }
  return { at: choice, thinnest };
}

/** Height of the best horizontal cut, or abscissa of the best vertical one. */
export function chooseSection(data: ViewData, samples = 360, axis: Axis = 'horizontal'): number {
  return scan(data, axis, samples).at;
}

/** Findings worth a cut: metal that may bend, by how far it is past its limit. */
const TARGET_CODES = ['THIN_METAL', 'CLOSE_CUTS', 'CANTILEVER'];

type FindingLike = { code?: unknown; position_mm?: unknown; evidence?: unknown };

function ratio(value: unknown, limit: unknown) {
  return typeof value === 'number' && typeof limit === 'number' && value > 0 && limit > 0 ? value / limit : null;
}

/**
 * How far a finding is past its limit (> 1 is past it), comparable across
 * codes: threshold over measured width or gap, stress over yield strength.
 */
export function findingSeverity(finding: FindingLike): number {
  const evidence = (finding.evidence ?? {}) as Record<string, unknown>;
  const value =
    finding.code === 'THIN_METAL'
      ? ratio(evidence.threshold_mm, evidence.mean_width_mm)
      : finding.code === 'CLOSE_CUTS'
        ? ratio(evidence.threshold_mm, evidence.measured_gap_mm ?? evidence.min_gap_mm)
        : finding.code === 'CANTILEVER'
          ? ratio(evidence.stress_MPa, evidence.yield_MPa)
          : null;
  return value ?? 0;
}

/** The metal interval at `point` along a section, or the nearest one. */
function intervalAt(metal: Interval[], point: number): Interval | null {
  let best: Interval | null = null,
    distance = Infinity;
  for (const interval of metal) {
    const gap = Math.max(interval[0] - point, point - interval[1], 0);
    if (gap < distance) [best, distance] = [interval, gap];
  }
  return best;
}

/**
 * The most severe finding on metal that may bend, placed in ViewData
 * coordinates (findings are Y down), with the cut direction that crosses its
 * metal most narrowly.
 */
export function cutTarget(data: ViewData, findings: readonly FindingLike[] = []): CutTarget | null {
  const candidates = findings
    .filter((finding) => TARGET_CODES.includes(finding.code as string))
    .map((finding) => ({ finding, position: finding.position_mm, severity: findingSeverity(finding) }))
    .filter(
      ({ position }) =>
        Array.isArray(position) &&
        Number.isFinite(position[0]) &&
        Number.isFinite(position[1]) &&
        position[0] > 0 &&
        position[0] < data.width_mm &&
        position[1] > 0 &&
        position[1] < data.height_mm,
    );
  if (!candidates.length) return null;
  const { finding, position } = candidates.reduce((best, next) => (next.severity > best.severity ? next : best));
  const x = (position as number[])[0],
    y = data.height_mm - (position as number[])[1];
  const width = (interval: Interval | null) => (interval ? interval[1] - interval[0] : Infinity);
  const along = width(intervalAt(sectionAt(data, y, 'horizontal'), x));
  const up = width(intervalAt(sectionAt(data, x, 'vertical'), y));
  return { code: finding.code as string, x_mm: x, y_mm: y, axis: up < along ? 'vertical' : 'horizontal' };
}

/**
 * A-A through the targeted finding or the thinnest horizontal metal; B-B
 * through the targeted finding, or wherever a vertical cut finds thinner metal
 * than any horizontal one (a horizontal bridge).
 */
export function chooseCuts(data: ViewData, findings: readonly FindingLike[] = [], samples = 360): Cuts {
  const target = cutTarget(data, findings);
  const horizontal = scan(data, 'horizontal', samples),
    vertical = scan(data, 'vertical', samples);
  const a = target?.axis === 'horizontal' ? target.y_mm : horizontal.at;
  const b =
    target?.axis === 'vertical' ? target.x_mm : vertical.thinnest < horizontal.thinnest - 1e-9 ? vertical.at : null;
  return { a_mm: a, b_mm: b, target };
}

function section(data: ViewData, axis: Axis, at: number, target: CutTarget | null): SectionCut {
  const metal = sectionAt(data, at, axis);
  const [cut, along] = axis === 'horizontal' ? [target?.y_mm, target?.x_mm] : [target?.x_mm, target?.y_mm];
  const aimed = target?.axis === axis && Math.abs(cut! - at) <= 1e-6;
  return { axis, at_mm: at, metal, narrowest: narrowest(metal), target: aimed ? intervalAt(metal, along!) : null };
}

/**
 * Window of a section around its targeted or thinnest bridge, at true
 * proportions. It is at most 40 thicknesses wide so the thickness stays
 * readable; a bridge wider than the window is framed on the edge where it
 * meets a cut.
 */
export function detailWindow(section: SectionCut, length: number, thickness: number): DetailWindow | null {
  const bridge = section.target ?? section.narrowest;
  if (!bridge) return null;
  const [a, b] = bridge;
  const span = Math.min(length, Math.max(40 * thickness, 30), Math.max(2.5 * (b - a), 12 * thickness, 20));
  const fits = b - a <= 0.8 * span;
  // A wide bridge is framed where it meets a cut, not on the plate's outer edge.
  const center = fits ? (a + b) / 2 : a > 1e-9 ? a : b;
  const x0 = Math.max(0, Math.min(length - span, center - span / 2));
  const x1 = x0 + span;
  const metal = section.metal.map(([p, q]) => [Math.max(p, x0), Math.min(q, x1)] as Interval).filter(([p, q]) => q > p);
  return { axis: section.axis, x0, x1, metal, bridge };
}

export function viewSheet(data: ViewData, cuts: Cuts = chooseCuts(data)): ViewSheet {
  const sections = [section(data, 'horizontal', cuts.a_mm, cuts.target)];
  if (cuts.b_mm !== null) sections.push(section(data, 'vertical', cuts.b_mm, cuts.target));
  // The detail shows the targeted bridge, else the thinnest one of the sections drawn.
  const width = (cut: SectionCut) => (cut.narrowest ? cut.narrowest[1] - cut.narrowest[0] : Infinity);
  const focus =
    sections.find((cut) => cut.target) ?? sections.reduce((best, next) => (width(next) < width(best) ? next : best));
  return {
    width_mm: data.width_mm,
    height_mm: data.height_mm,
    thickness_mm: data.thickness_mm,
    front: path(data, false),
    back: path(data, true),
    top: projection(data, 0),
    side: projection(data, 1),
    sections,
    detail: detailWindow(focus, focus.axis === 'horizontal' ? data.width_mm : data.height_mm, data.thickness_mm),
  };
}

/** Readable millimetre values for dimensions: 0.1 mm below 100 mm, whole mm above. */
export function formatMm(value: number) {
  const digits = Math.abs(value) < 100 ? 1 : 0;
  return value.toLocaleString('fr-FR', { maximumFractionDigits: digits, minimumFractionDigits: 0 });
}
