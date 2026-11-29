type XY = { x: number; y: number };
export type Segment = readonly [XY, XY];

/** The analyzed panel preview is emitted by write_svg as closed M/L rings in drawing mm. */
export function outlineSegments(svg: string): Segment[] {
  const segments: Segment[] = [];
  for (const ring of svg.matchAll(/\bM\s+([^"MZ]+?)\s*Z/g)) {
    const points = ring[1].split(/\s+L\s+/).map((pair) => {
      const [x, y] = pair.trim().split(',').map(Number);
      return { x, y };
    });
    if (points.length < 3 || !points.every((p) => Number.isFinite(p.x) && Number.isFinite(p.y))) continue;
    points.forEach((point, i) => segments.push([point, points[(i + 1) % points.length]]));
  }
  return segments;
}
export function snapToOutline(point: XY, edges: Segment[], radius: number): XY {
  let best = point,
    limit = radius * radius;
  for (const [a, b] of edges) {
    const dx = b.x - a.x,
      dy = b.y - a.y;
    const t = Math.max(0, Math.min(1, ((point.x - a.x) * dx + (point.y - a.y) * dy) / (dx * dx + dy * dy || 1)));
    const x = a.x + t * dx,
      y = a.y + t * dy,
      dist = (point.x - x) ** 2 + (point.y - y) ** 2;
    if (dist <= limit) {
      best = { x, y };
      limit = dist;
    }
  }
  return best;
}
