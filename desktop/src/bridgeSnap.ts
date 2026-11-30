import type { MillimetrePoint } from './correctionGesture';

type Ring = MillimetrePoint[];

/** Read the closed M/L/Z rings emitted by oxypanel.svg.write_svg, in drawing millimetres. */
export function bridgeContours(preview: string): Ring[] {
  const rings: Ring[] = [];
  for (const path of preview.matchAll(/<path\b[^>]*\sd="([^"]*)"/g)) {
    for (const part of path[1].split(' Z').slice(0, -1)) {
      const commands = part.trim().split(' L ');
      if (!commands[0].startsWith('M ') || commands.length < 3) continue;
      commands[0] = commands[0].slice(2);
      const points = commands.map((pair) => {
        const [x, y] = pair.split(',').map(Number);
        return { x, y };
      });
      if (points.every(({ x, y }) => Number.isFinite(x) && Number.isFinite(y))) rings.push(points);
    }
  }
  return rings;
}

/** Project onto the nearest segment, including the closing edge. A distant endpoint stays free. */
export function snapBridgePoint(point: MillimetrePoint, rings: Ring[], reach: number) {
  let nearest: MillimetrePoint & { snapped?: boolean } = point;
  let best = reach * reach;
  for (const ring of rings) {
    let a = ring[ring.length - 1];
    for (const b of ring) {
      if (
        point.x >= Math.min(a.x, b.x) - reach &&
        point.x <= Math.max(a.x, b.x) + reach &&
        point.y >= Math.min(a.y, b.y) - reach &&
        point.y <= Math.max(a.y, b.y) + reach
      ) {
        const dx = b.x - a.x,
          dy = b.y - a.y;
        const length2 = dx * dx + dy * dy;
        const t = length2 ? Math.min(1, Math.max(0, ((point.x - a.x) * dx + (point.y - a.y) * dy) / length2)) : 0;
        const x = a.x + t * dx,
          y = a.y + t * dy;
        const distance = (point.x - x) ** 2 + (point.y - y) ** 2;
        if (distance <= best) {
          best = distance;
          nearest = { x, y, snapped: true };
        }
      }
      a = b;
    }
  }
  return nearest;
}
