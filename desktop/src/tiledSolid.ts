// The bare earcut, without three's Vector2 wrappers or the rest of the library.
import { Earcut } from 'three/src/extras/Earcut.js';

// Plain data so the same code runs in the page and in a worker: only typed
// arrays cross the boundary, and they are transferred rather than copied.
export type Rings = { outer: number[][]; holes: number[][][] };
export type SolidInput = {
  width_mm: number;
  height_mm: number;
  thickness_mm: number;
  polygons?: Rings[];
  tiles?: { size_mm: number; x_mm: number[]; y_mm: number[]; polygons: Rings[] };
};
export type SolidBuffers = {
  positions: Float32Array;
  normals: Float32Array;
  index: Uint32Array;
  /** Index count of the top and bottom faces; the walls follow them. */
  faceIndexCount: number;
};

// Rings arrive closed (first point repeated); triangulation and walls want them open.
function openLength(ring: number[][]) {
  const last = ring.length - 1;
  return last > 0 && ring[0][0] === ring[last][0] && ring[0][1] === ring[last][1] ? last : ring.length;
}
function open(ring: number[][]) {
  const length = openLength(ring);
  return length < ring.length ? ring.slice(0, length) : ring;
}
function signedArea(ring: number[][]) {
  let area = 0;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++)
    area += (ring[j][0] - ring[i][0]) * (ring[j][1] + ring[i][1]);
  return area / 2;
}
// Material on the left of every edge: outer rings counter-clockwise, holes clockwise.
function oriented(ring: number[][], outer: boolean) {
  const points = open(ring);
  return signedArea(points) > 0 === outer ? points : [...points].reverse();
}
// Interior grid lines strictly between a and b, as edge parameters.
function crossings(lines: number[], a: number, b: number, out: number[]) {
  const low = Math.min(a, b),
    high = Math.max(a, b);
  for (let i = 1; i < lines.length - 1; i++) {
    const line = lines[i];
    if (line > low && line < high) out.push((line - a) / (b - a));
  }
}

export function hasTiles(data: SolidInput) {
  return !!data.tiles && data.tiles.polygons.length > 0;
}

/**
 * Plate faces triangulated tile by tile, walls only along the original contours.
 * Each tile piece is small, so the earcut cost stays linear in the hole count;
 * the joints between tiles carry no wall, since walls never read the tiles.
 */
export function tiledSolidBuffers(data: SolidInput): SolidBuffers {
  const tiles = data.tiles!;
  const dx = -data.width_mm / 2,
    dy = -data.height_mm / 2,
    top = data.thickness_mm / 2;
  // Sizes first, so every vertex goes straight into its typed array.
  const rings: number[][][] = [],
    ts: number[] = [];
  for (const polygon of data.polygons ?? []) {
    rings.push(oriented(polygon.outer, true));
    for (const hole of polygon.holes) rings.push(oriented(hole, false));
  }
  let faceVertices = 0,
    faceBound = 0,
    segments = 0;
  for (const piece of tiles.polygons) {
    let points = 0;
    points += openLength(piece.outer);
    for (const hole of piece.holes) points += openLength(hole);
    faceVertices += points;
    // Earcut gives at most n + 2h - 2 triangles for n points and h holes.
    faceBound += 6 * (points + 2 * piece.holes.length);
  }
  for (const points of rings)
    for (let e = 0; e < points.length; e++) {
      const [ax, ay] = points[e],
        [bx, by] = points[(e + 1) % points.length];
      if (!(Math.hypot(bx - ax, by - ay) > 0)) continue;
      ts.length = 0;
      crossings(tiles.x_mm, ax, bx, ts);
      crossings(tiles.y_mm, ay, by, ts);
      segments += ts.length + 1;
    }
  const positions = new Float32Array((2 * faceVertices + 4 * segments) * 3),
    normals = new Float32Array(positions.length),
    index = new Uint32Array(faceBound + 6 * segments);
  let vertex = 0,
    used = 0;
  const flat: number[] = [],
    holeStarts: number[] = [];
  for (const piece of tiles.polygons) {
    flat.length = 0;
    holeStarts.length = 0;
    for (let r = 0; r <= piece.holes.length; r++) {
      const ring = r ? piece.holes[r - 1] : piece.outer,
        length = openLength(ring);
      if (r) holeStarts.push(flat.length / 2);
      for (let i = 0; i < length; i++) flat.push(ring[i][0], ring[i][1]);
    }
    const base = vertex,
      count = flat.length / 2;
    for (const z of [top, -top])
      for (let i = 0; i < count; i++, vertex++) {
        positions[vertex * 3] = flat[i * 2] + dx;
        positions[vertex * 3 + 1] = flat[i * 2 + 1] + dy;
        positions[vertex * 3 + 2] = z;
        normals[vertex * 3 + 2] = Math.sign(z);
      }
    const triangles = Earcut.triangulate(flat, holeStarts);
    for (let t = 0; t < triangles.length; t += 3) {
      const a = triangles[t],
        b = triangles[t + 1],
        c = triangles[t + 2];
      // Top faces wind counter-clockwise seen from +Z, bottom faces the other way.
      const cross =
        (flat[b * 2] - flat[a * 2]) * (flat[c * 2 + 1] - flat[a * 2 + 1]) -
        (flat[b * 2 + 1] - flat[a * 2 + 1]) * (flat[c * 2] - flat[a * 2]);
      const j = cross > 0 ? b : c,
        k = cross > 0 ? c : b;
      index[used++] = base + a;
      index[used++] = base + j;
      index[used++] = base + k;
      index[used++] = base + count + a;
      index[used++] = base + count + k;
      index[used++] = base + count + j;
    }
  }
  const faceIndexCount = used;
  for (const points of rings)
    for (let e = 0; e < points.length; e++) {
      const [ax, ay] = points[e],
        [bx, by] = points[(e + 1) % points.length];
      const length = Math.hypot(bx - ax, by - ay);
      if (!(length > 0)) continue;
      const nx = (by - ay) / length,
        ny = -(bx - ax) / length;
      // Split at the grid lines, where the tile faces have their own vertices.
      ts.length = 0;
      crossings(tiles.x_mm, ax, bx, ts);
      crossings(tiles.y_mm, ay, by, ts);
      ts.sort((u, v) => u - v);
      ts.push(1);
      let px = ax,
        py = ay;
      for (const t of ts) {
        const qx = ax + (bx - ax) * t,
          qy = ay + (by - ay) * t,
          base = vertex;
        positions.set(
          [px + dx, py + dy, -top, qx + dx, qy + dy, -top, qx + dx, qy + dy, top, px + dx, py + dy, top],
          vertex * 3,
        );
        for (let v = 0; v < 4; v++, vertex++) {
          normals[vertex * 3] = nx;
          normals[vertex * 3 + 1] = ny;
        }
        index[used++] = base;
        index[used++] = base + 1;
        index[used++] = base + 2;
        index[used++] = base;
        index[used++] = base + 2;
        index[used++] = base + 3;
        px = qx;
        py = qy;
      }
    }
  return { positions, normals, index: used < index.length ? index.slice(0, used) : index, faceIndexCount };
}

// Thousands of small [x, y] arrays are slow to clone into a worker; flat
// typed arrays are packed in one pass and transferred without a copy.
export type PackedRings = { coords: Float64Array; ringEnds: Uint32Array; polygonEnds: Uint32Array };
export type PackedSolidInput = Omit<SolidInput, 'polygons' | 'tiles'> & {
  polygons: PackedRings;
  tiles: Omit<NonNullable<SolidInput['tiles']>, 'polygons'> & { polygons: PackedRings };
};
export function packRings(polygons: Rings[]): PackedRings {
  let points = 0,
    rings = 0;
  for (const polygon of polygons) {
    rings += 1 + polygon.holes.length;
    points += polygon.outer.length;
    for (const hole of polygon.holes) points += hole.length;
  }
  const coords = new Float64Array(points * 2),
    ringEnds = new Uint32Array(rings),
    polygonEnds = new Uint32Array(polygons.length);
  let point = 0,
    ring = 0;
  polygons.forEach((polygon, index) => {
    for (const path of [polygon.outer, ...polygon.holes]) {
      for (const [x, y] of path) {
        coords[point * 2] = x;
        coords[point * 2 + 1] = y;
        point++;
      }
      ringEnds[ring++] = point;
    }
    polygonEnds[index] = ring;
  });
  return { coords, ringEnds, polygonEnds };
}
export function unpackRings({ coords, ringEnds, polygonEnds }: PackedRings): Rings[] {
  const polygons: Rings[] = [];
  let ring = 0,
    point = 0;
  for (const end of polygonEnds) {
    const paths: number[][][] = [];
    for (; ring < end; ring++) {
      const path: number[][] = [];
      for (; point < ringEnds[ring]; point++) path.push([coords[point * 2], coords[point * 2 + 1]]);
      paths.push(path);
    }
    polygons.push({ outer: paths[0], holes: paths.slice(1) });
  }
  return polygons;
}
export function packSolidInput(data: SolidInput): PackedSolidInput {
  const tiles = data.tiles!;
  return {
    width_mm: data.width_mm,
    height_mm: data.height_mm,
    thickness_mm: data.thickness_mm,
    polygons: packRings(data.polygons ?? []),
    tiles: { size_mm: tiles.size_mm, x_mm: tiles.x_mm, y_mm: tiles.y_mm, polygons: packRings(tiles.polygons) },
  };
}
export function unpackSolidInput(packed: PackedSolidInput): SolidInput {
  return {
    ...packed,
    polygons: unpackRings(packed.polygons),
    tiles: { ...packed.tiles, polygons: unpackRings(packed.tiles.polygons) },
  };
}
export function packedBuffers(packed: PackedSolidInput) {
  const { polygons, tiles } = packed;
  return [polygons, tiles.polygons].flatMap((p) => [p.coords.buffer, p.ringEnds.buffer, p.polygonEnds.buffer]);
}
