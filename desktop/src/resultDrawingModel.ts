import type { ViewData } from './plateGeometry';
/** Reconstruct boundary rings from the recorded mesh, preserving holes and the mechanical Y-up frame. */
export function resultOutline(data: ViewData): string | null {
  if (data.kind !== 'result' || !data.positions_mm?.length || !data.triangles?.length) return null;
  const nodes = data.positions_mm,
    edges = new Map<string, { a: number; b: number; count: number }>();
  for (const triangle of data.triangles) {
    if (triangle.length !== 3 || new Set(triangle).size !== 3) return null;
    for (let i = 0; i < 3; i++) {
      const a = triangle[i],
        b = triangle[(i + 1) % 3];
      if (!Number.isInteger(a) || !nodes[a] || !nodes[a].every(Number.isFinite)) return null;
      const key = a < b ? `${a}:${b}` : `${b}:${a}`,
        edge = edges.get(key);
      if (edge) {
        if (++edge.count > 2) return null;
      } else edges.set(key, { a, b, count: 1 });
    }
  }
  const adjacent = new Map<number, number[]>();
  for (const { a, b, count } of edges.values())
    if (count === 1) {
      adjacent.set(a, [...(adjacent.get(a) ?? []), b]);
      adjacent.set(b, [...(adjacent.get(b) ?? []), a]);
    }
  if (!adjacent.size || [...adjacent.values()].some((neighbors) => neighbors.length !== 2)) return null;
  const unvisited = new Set(adjacent.keys()),
    rings: string[] = [];
  while (unvisited.size) {
    const start = unvisited.values().next().value!;
    let previous = -1,
      current = start;
    const ring: number[] = [];
    do {
      if (!unvisited.delete(current)) return null;
      ring.push(current);
      const neighbors = adjacent.get(current)!;
      const next = neighbors[0] === previous ? neighbors[1] : neighbors[0];
      previous = current;
      current = next;
    } while (current !== start);
    if (ring.length < 3) return null;
    rings.push(
      ring.map((node, index) => `${index ? 'L' : 'M'}${nodes[node][0]},${data.height_mm - nodes[node][1]}`).join(' ') +
        'Z',
    );
  }
  return rings.join(' ');
}
