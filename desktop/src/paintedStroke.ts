import { polygonArea, type PaintedZone } from './protectedZones.ts';

const MAX_STROKE_VERTICES = 48;
type Pt = [number, number];

function pointSegmentDistance(p: Pt, a: Pt, b: Pt): number {
  const dx = b[0] - a[0],
    dy = b[1] - a[1];
  const len2 = dx * dx + dy * dy;
  if (!len2) return Math.hypot(p[0] - a[0], p[1] - a[1]);
  const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len2));
  return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
}

function rdpSimplify(pts: Pt[], epsilon: number): Pt[] {
  if (pts.length <= 3) return pts;
  let maxDist = 0,
    index = 0;
  const first = pts[0],
    last = pts[pts.length - 1];
  for (let i = 1; i < pts.length - 1; i++) {
    const d = pointSegmentDistance(pts[i], first, last);
    if (d > maxDist) {
      maxDist = d;
      index = i;
    }
  }
  if (maxDist <= epsilon) return [first, last];
  const left = rdpSimplify(pts.slice(0, index + 1), epsilon);
  const right = rdpSimplify(pts.slice(index), epsilon);
  return [...left.slice(0, -1), ...right];
}

function cross(o: Pt, a: Pt, b: Pt): number {
  return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
}

function segmentsIntersect(a: Pt, b: Pt, c: Pt, d: Pt): boolean {
  const d1 = cross(a, b, c),
    d2 = cross(a, b, d),
    d3 = cross(c, d, a),
    d4 = cross(c, d, b);
  if (((d1 > 0 && d2 < 0) || (d1 < 0 && d2 > 0)) && ((d3 > 0 && d4 < 0) || (d3 < 0 && d4 > 0))) return true;
  const on = (p: Pt, q: Pt, r: Pt) =>
    Math.min(p[0], r[0]) <= q[0] + 1e-9 &&
    q[0] <= Math.max(p[0], r[0]) + 1e-9 &&
    Math.min(p[1], r[1]) <= q[1] + 1e-9 &&
    q[1] <= Math.max(p[1], r[1]) + 1e-9;
  return (
    (Math.abs(d1) < 1e-9 && on(a, c, b)) ||
    (Math.abs(d2) < 1e-9 && on(a, d, b)) ||
    (Math.abs(d3) < 1e-9 && on(c, a, d)) ||
    (Math.abs(d4) < 1e-9 && on(c, b, d))
  );
}

function hasSelfIntersection(pts: Pt[]): boolean {
  const n = pts.length;
  for (let i = 0; i < n; i++) {
    const a = pts[i],
      b = pts[(i + 1) % n];
    for (let j = i + 2; j < n; j++) {
      if (i === 0 && j === n - 1) continue;
      if (segmentsIntersect(a, b, pts[j], pts[(j + 1) % n])) return true;
    }
  }
  return false;
}

function convexHull(pts: Pt[]): Pt[] {
  const sorted = [...pts].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const lower: Pt[] = [];
  for (const p of sorted) {
    while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], p) <= 0) lower.pop();
    lower.push(p);
  }
  const upper: Pt[] = [];
  for (let i = sorted.length - 1; i >= 0; i--) {
    const p = sorted[i];
    while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], p) <= 0) upper.pop();
    upper.push(p);
  }
  lower.pop();
  upper.pop();
  return [...lower, ...upper];
}

/** Turn a freehand pointer stroke into a simple valid painted polygon clamped to panel bounds. */
export function paintedPolygonFromStroke(
  raw: readonly { x: number; y: number }[],
  widthMm: number,
  heightMm: number,
): PaintedZone | null {
  if (!(widthMm > 0 && heightMm > 0) || raw.length < 3) return null;
  const round = (v: number, max: number) => Math.round(Math.max(0, Math.min(max, v)) * 10) / 10;
  const deduped: Pt[] = [];
  for (const p of raw) {
    const pt: Pt = [round(p.x, widthMm), round(p.y, heightMm)];
    const prev = deduped[deduped.length - 1];
    if (!prev || Math.hypot(pt[0] - prev[0], pt[1] - prev[1]) >= 0.5) deduped.push(pt);
  }
  if (deduped.length >= 2) {
    const first = deduped[0],
      last = deduped[deduped.length - 1];
    if (Math.hypot(first[0] - last[0], first[1] - last[1]) < 0.5) deduped.pop();
  }
  if (deduped.length < 3) return null;

  let epsilon = Math.max(0.8, Math.min(widthMm, heightMm) * 0.008);
  let pts = rdpSimplify([...deduped, deduped[0]], epsilon).slice(0, -1);
  while (pts.length > MAX_STROKE_VERTICES) {
    epsilon *= 1.4;
    pts = rdpSimplify([...deduped, deduped[0]], epsilon).slice(0, -1);
  }
  if (pts.length < 3) pts = deduped.slice(0, MAX_STROKE_VERTICES);
  if (hasSelfIntersection(pts)) pts = convexHull(pts);
  if (pts.length < 3 || polygonArea(pts) <= 1e-2) return null;
  return pts;
}
