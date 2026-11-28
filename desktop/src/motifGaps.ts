import type { FrameDimensions } from './importFraming.ts';

/** `motif_gaps` response for a vector source: gaps measured once, in the units of the source. */
export type MotifGapsTable = {
  motif: 'metal' | 'cut';
  reach: number;
  truncated: boolean;
  islands: number;
  /** Metal pieces of the whole motif: more than one means detached metal, which the analysis rejects. */
  pieces: number;
  cutouts: {
    count: number;
    bounds: readonly number[];
    width: readonly number[];
    outline_gap: readonly number[] | null;
    outline_point: readonly number[] | null;
  };
  pairs: {
    count: number;
    first: readonly number[];
    second: readonly number[];
    gap: readonly number[];
    point: readonly number[];
  };
};
/** Where the framing puts the source box on the plate: mm = scale × unit + (x, y). */
export type MotifPlacement = { scale: number; x: number; y: number };
export type GapThresholds = { bridge_mm: number; border_mm: number; hole_mm?: number | null };
type Position = [number, number];
export type GapEstimate = {
  inside: number;
  clipped: number;
  outside: number;
  /** False when the placement is so small that pairs beyond the table's reach could fall under the thresholds. */
  covered: boolean;
  between: { cutouts: [number, number]; panel: number; gap_mm: number; position_mm: Position }[];
  border: { cutout: number; panel: number; gap_mm: number; position_mm: Position }[];
  small: { cutout: number; panel: number; width_mm: number }[];
};

/** Reach to ask the worker for, in source units, so that a placement at `scale` is covered. */
export const neededReach = (thresholds: GapThresholds, scale: number) =>
  Math.max(thresholds.bridge_mm, thresholds.border_mm) / scale;

/**
 * Gaps under the thresholds for one placement, without measuring any distance: a gap between two cutouts is
 * its source gap times the scale, and the gap to the plate edge is read on the cutout's bounding box.
 *
 * Mirror of `motif_gaps.estimate` (Python), which is checked against the analysis. An estimate of close
 * cuts and small cutouts only: the analysis keeps the verdict. A cutout crossed by a panel edge merges
 * into that edge; a neighbour's gap to it is then a lower bound of the real one.
 *
 * Positions are in mm in each panel's own frame, like the findings of the analysis.
 */
export function estimateGaps(
  table: MotifGapsTable,
  placement: MotifPlacement,
  dimensions: FrameDimensions,
  thresholds: GapThresholds,
): GapEstimate {
  const { cutouts, pairs } = table,
    { scale, x: dx, y: dy } = placement,
    count = cutouts.count,
    bounds = cutouts.bounds;
  const step = dimensions.panel_width_mm + dimensions.gap_mm,
    height = dimensions.panel_height_mm;
  const home = new Int8Array(count).fill(-1), // panel that holds the whole cutout
    edge = new Float64Array(count).fill(Infinity), // gap to the edge of that panel
    spot = new Float64Array(2 * count),
    crossed = new Uint8Array(count); // bit p: the edge of panel p crosses the cutout
  let inside = 0,
    clipped = 0;
  for (let k = 0; k < count; k++) {
    const x0 = bounds[4 * k] * scale + dx,
      y0 = bounds[4 * k + 1] * scale + dy,
      x1 = bounds[4 * k + 2] * scale + dx,
      y1 = bounds[4 * k + 3] * scale + dy;
    for (let panel = 0; panel < dimensions.panels; panel++) {
      const left = panel * step,
        right = left + dimensions.panel_width_mm;
      const sides = [x0 - left, right - x1, y0, height - y1];
      if (sides.every((side) => side > 0)) {
        let nearest = 0;
        for (let side = 1; side < 4; side++) if (sides[side] < sides[nearest]) nearest = side;
        const half = sides[nearest] / 2,
          mx = (x0 + x1) / 2 - left,
          my = (y0 + y1) / 2;
        home[k] = panel;
        edge[k] = sides[nearest];
        spot[2 * k] = nearest === 0 ? x0 - left - half : nearest === 1 ? x1 - left + half : mx;
        spot[2 * k + 1] = nearest === 2 ? y0 - half : nearest === 3 ? y1 + half : my;
      } else if (x1 >= left && x0 <= right && y1 >= 0 && y0 <= height) crossed[k] |= 1 << panel;
    }
    if (home[k] >= 0) inside++;
    if (crossed[k]) clipped++;
  }
  const { outline_gap: outline, outline_point: outlinePoint } = cutouts;
  if (outline && outlinePoint)
    for (let k = 0; k < count; k++) {
      // Metal motif: the outline of the piece is part of the edge, and scales with the motif.
      if (home[k] < 0 || !(outline[k] * scale < edge[k])) continue;
      edge[k] = outline[k] * scale;
      spot[2 * k] = outlinePoint[2 * k] * scale + dx - home[k] * step;
      spot[2 * k + 1] = outlinePoint[2 * k + 1] * scale + dy;
    }
  const between: GapEstimate['between'] = [];
  for (let p = 0; p < pairs.count; p++) {
    const i = pairs.first[p],
      j = pairs.second[p],
      gap = pairs.gap[p] * scale;
    const px = pairs.point[2 * p] * scale + dx,
      py = pairs.point[2 * p + 1] * scale + dy;
    if (home[i] >= 0 && home[i] === home[j]) {
      if (gap < thresholds.bridge_mm)
        between.push({ cutouts: [i, j], panel: home[i], gap_mm: gap, position_mm: [px - home[i] * step, py] });
      continue;
    }
    for (const [inner, other] of [
      [i, j],
      [j, i],
    ]) {
      if (home[inner] < 0 || !(crossed[other] & (1 << home[inner])) || !(gap < edge[inner])) continue;
      edge[inner] = gap;
      spot[2 * inner] = px - home[inner] * step;
      spot[2 * inner + 1] = py;
    }
  }
  const border: GapEstimate['border'] = [],
    small: GapEstimate['small'] = [];
  const hole = thresholds.hole_mm;
  for (let k = 0; k < count; k++) {
    if (home[k] < 0) continue;
    if (edge[k] < thresholds.border_mm)
      border.push({ cutout: k, panel: home[k], gap_mm: edge[k], position_mm: [spot[2 * k], spot[2 * k + 1]] });
    if (hole != null && cutouts.width[k] * scale < hole)
      small.push({ cutout: k, panel: home[k], width_mm: cutouts.width[k] * scale });
  }
  return {
    inside,
    clipped,
    outside: count - inside - clipped,
    // Use the same comparison in source units as reachToRequest to avoid a rounding mismatch.
    covered: scale > 0 && Number.isFinite(scale) && table.reach >= neededReach(thresholds, scale),
    between,
    border,
    small,
  };
}

export type GapSummary = {
  between: number;
  border: number;
  small: number;
  clipped: number;
  /** Narrowest gap under a threshold, between cutouts or to an edge; null when there is none. */
  tightest_mm: number | null;
  covered: boolean;
};
export function summarizeGaps(estimate: GapEstimate): GapSummary {
  let tightest = Infinity;
  for (const row of estimate.between) if (row.gap_mm < tightest) tightest = row.gap_mm;
  for (const row of estimate.border) if (row.gap_mm < tightest) tightest = row.gap_mm;
  return {
    between: estimate.between.length,
    border: estimate.border.length,
    small: estimate.small.length,
    clipped: estimate.clipped,
    tightest_mm: Number.isFinite(tightest) ? tightest : null,
    covered: estimate.covered,
  };
}

export type GapRules = { bridge_mm: number; border_mm: number; hole_mm: number; provisional: boolean };
/** Thresholds assumed before the worker has said which ones the analysis applies. */
const FIRST_THRESHOLD_MM = 20;
/**
 * The table is asked for wider than needed, so that shrinking the motif does not ask again at once. Not much
 * wider: on 6 669 cutouts 15 mm apart, a reach of 20 mm is 2.5 MB of pairs and one of 80 mm reaches the
 * worker's ceiling at 10 MB.
 */
const REACH_MARGIN = 2;

/** Reach to ask the worker for now, or null when the table at hand covers this scale or cannot do better. */
export function reachToRequest(table: (MotifGapsTable & { thresholds: GapRules }) | null, scale: number) {
  if (!(scale > 0) || !Number.isFinite(scale)) return null;
  if (!table) return FIRST_THRESHOLD_MM / scale;
  const needed = neededReach(table.thresholds, scale);
  return table.reach >= needed || table.truncated ? null : REACH_MARGIN * needed;
}

export type GapMarker = { x: number; y: number; kind: 'between' | 'border'; gap_mm: number };
/** The tightest gaps, in mm on the whole composition, narrowest first: what the placement preview draws. */
export function gapMarkers(estimate: GapEstimate, dimensions: FrameDimensions, limit: number): GapMarker[] {
  const step = dimensions.panel_width_mm + dimensions.gap_mm;
  const all: GapMarker[] = [];
  for (const [kind, rows] of [
    ['between', estimate.between],
    ['border', estimate.border],
  ] as const)
    for (const row of rows)
      all.push({ x: row.position_mm[0] + row.panel * step, y: row.position_mm[1], kind, gap_mm: row.gap_mm });
  return all.sort((a, b) => a.gap_mm - b.gap_mm).slice(0, Math.max(0, limit));
}

const mm = (value: number) => value.toLocaleString('fr-FR', { maximumFractionDigits: 1 });
const count = (n: number, one: string, many: string) => `${n.toLocaleString('fr-FR')} ${n === 1 ? one : many}`;
/** What the placement dialog says about an estimate. It never states a verdict: the analysis does. */
export function gapsReport(summary: GapSummary, rules: GapRules, table: { truncated: boolean; pieces: number }) {
  const truncated = table.truncated,
    detached = Math.max(0, table.pieces - 1);
  const origin = rules.provisional ? 'Seuils provisoires. ' : '';
  if (!summary.covered)
    return {
      tone: 'info' as const,
      text: truncated
        ? 'Motif trop réduit pour estimer ses ponts à cette taille.'
        : 'Estimation des ponts à cette taille en cours…',
    };
  const parts = [
    detached && `${count(detached, 'morceau de métal détaché', 'morceaux de métal détachés')} dans le motif`,
    summary.between && `${count(summary.between, 'pont', 'ponts')} sous ${mm(rules.bridge_mm)} mm entre découpes`,
    summary.border && `${count(summary.border, 'découpe', 'découpes')} à moins de ${mm(rules.border_mm)} mm du bord`,
    summary.small &&
      `${count(summary.small, 'ouverture plus étroite', 'ouvertures plus étroites')} que ${mm(rules.hole_mm)} mm`,
  ].filter((part): part is string => !!part);
  const cut = summary.clipped
    ? ` ${count(summary.clipped, 'découpe coupée', 'découpes coupées')} par le bord de la plaque.`
    : '';
  if (!parts.length)
    return {
      tone: 'ok' as const,
      text: `Estimation : aucun pont sous ${mm(rules.bridge_mm)} mm, aucune découpe à moins de ${mm(rules.border_mm)} mm du bord.${cut} ${origin}L’analyse garde le verdict.`,
    };
  const tightest = summary.tightest_mm === null ? '' : ` Le plus fin : ${mm(summary.tightest_mm)} mm.`;
  return {
    tone: 'warn' as const,
    text: `Estimation : ${parts.join(' · ')}.${tightest}${cut} ${origin}L’analyse garde le verdict.`,
  };
}
