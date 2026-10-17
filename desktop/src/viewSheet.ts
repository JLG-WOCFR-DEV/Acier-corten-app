import type { ViewData } from './plateGeometry';

/** Closed interval along one axis, in mm. */
export type Interval = [number, number];
type Ring = number[][];

export type SectionCut = {
  /** Height of the cut line, in mm from the bottom edge (Y up, as in ViewData). */
  y_mm: number;
  /** Metal crossed by the cut, left to right. */
  metal: Interval[];
  /** Narrowest metal interval of the cut: the bridge most likely to bend. */
  narrowest: Interval | null;
};

export type DetailWindow = {
  x0: number;
  x1: number;
  /** Metal of the section, clipped to the window. */
  metal: Interval[];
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
  section: SectionCut;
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
 * Metal crossed by the horizontal line at y. Outer rings and holes of a valid
 * panel never overlap, so even-odd pairing of the crossings is exact. A vertex
 * exactly on the line counts once (half-open rule on each edge).
 */
export function sectionAt(data: ViewData, y: number): Interval[] {
  const crossings: number[] = [];
  for (const ring of rings(data)) {
    for (let index = 0; index < ring.length; index++) {
      const [x1, y1] = ring[index];
      const [x2, y2] = ring[(index + 1) % ring.length];
      if (y1 > y !== y2 > y) crossings.push(x1 + ((y - y1) * (x2 - x1)) / (y2 - y1));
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

/**
 * The most informative horizontal cut: the one through the thinnest metal (the
 * bridge or tongue most likely to bend), the number of bridges crossed breaking
 * ties. Equivalent cuts form bands; the middle of the band nearest to
 * mid-height is returned, so the cut never grazes an outline.
 */
export function chooseSection(data: ViewData, samples = 360): number {
  const scores = Array.from({ length: samples - 1 }, (_, index) => {
    const y = (data.height_mm * (index + 1)) / samples;
    const metal = sectionAt(data, y);
    const thin = narrowest(metal);
    return { y, count: metal.length, thinnest: thin ? thin[1] - thin[0] : Infinity };
  });
  const thinnest = Math.min(...scores.map((score) => score.thinnest));
  if (!Number.isFinite(thinnest)) return data.height_mm / 2;
  const thin = (score: (typeof scores)[number]) => Math.abs(score.thinnest - thinnest) <= 1e-9;
  const count = Math.max(...scores.filter(thin).map((score) => score.count));
  const best = scores.map((score) => thin(score) && score.count === count);
  let choice = data.height_mm / 2,
    distance = Infinity;
  for (let start = 0; start < best.length; start++) {
    if (!best[start] || (start > 0 && best[start - 1])) continue;
    let end = start;
    while (end + 1 < best.length && best[end + 1]) end++;
    const middle = (scores[start].y + scores[end].y) / 2;
    if (Math.abs(middle - data.height_mm / 2) < distance) {
      choice = middle;
      distance = Math.abs(middle - data.height_mm / 2);
    }
  }
  return choice;
}

/**
 * Window of the section around its thinnest bridge, at true proportions. It is
 * at most 40 thicknesses wide so the thickness stays readable; a bridge wider
 * than the window is framed on the edge where it meets a cut.
 */
export function detailWindow(section: SectionCut, width: number, thickness: number): DetailWindow | null {
  if (!section.narrowest) return null;
  const [a, b] = section.narrowest;
  const span = Math.min(width, Math.max(40 * thickness, 30), Math.max(2.5 * (b - a), 12 * thickness, 20));
  const fits = b - a <= 0.8 * span;
  // A wide bridge is framed where it meets a cut, not on the plate's outer edge.
  const center = fits ? (a + b) / 2 : a > 1e-9 ? a : b;
  const x0 = Math.max(0, Math.min(width - span, center - span / 2));
  const x1 = x0 + span;
  const metal = section.metal.map(([p, q]) => [Math.max(p, x0), Math.min(q, x1)] as Interval).filter(([p, q]) => q > p);
  return { x0, x1, metal };
}

export function viewSheet(data: ViewData, sectionY?: number): ViewSheet {
  const y = sectionY ?? chooseSection(data);
  const metal = sectionAt(data, y);
  const section = { y_mm: y, metal, narrowest: narrowest(metal) };
  return {
    width_mm: data.width_mm,
    height_mm: data.height_mm,
    thickness_mm: data.thickness_mm,
    front: path(data, false),
    back: path(data, true),
    top: projection(data, 0),
    side: projection(data, 1),
    section,
    detail: detailWindow(section, data.width_mm, data.thickness_mm),
  };
}

/** Readable millimetre values for dimensions: 0.1 mm below 100 mm, whole mm above. */
export function formatMm(value: number) {
  const digits = Math.abs(value) < 100 ? 1 : 0;
  return value.toLocaleString('fr-FR', { maximumFractionDigits: digits, minimumFractionDigits: 0 });
}
