import * as THREE from 'three';
import type { LoadContext } from './loadOverlay';
import type { ModelAssessment } from './ModelAssessment';
import { hasTiles, tiledSolidBuffers, type Rings, type SolidBuffers, type SolidInput } from './tiledSolid.ts';
export type Point3 = [number, number, number];
export type ViewData = {
  schema_version: number;
  kind: 'geometry' | 'result';
  panel: number;
  current: boolean;
  width_mm: number;
  height_mm: number;
  thickness_mm: number;
  mass_kg: number;
  weight_N: number;
  weight_reference_m_s2: number;
  polygons?: Rings[];
  tiles?: SolidInput['tiles'];
  positions_mm?: Point3[];
  triangles?: number[][];
  displacements_mm?: Point3[];
  stress?: {
    location: 'node_faces' | 'element_envelope';
    top_MPa?: number[];
    bottom_MPa?: number[];
    element_MPa?: number[];
    max_MPa: number;
    display_method: string;
    units: string;
  };
  solver?: string;
  run_id?: string;
  revision_id?: string;
  study_level?: number | null;
  numerical_status?: string;
  max_displacement_mm?: number;
  self_weight_force_N?: number[];
  model_assessment?: ModelAssessment;
  load_context?: LoadContext;
};
// Sequential blue → cyan → yellow → red, with no strength threshold implied.
const stops = ['#2443a2', '#1786ba', '#54c7b7', '#f1d45d', '#df6e32', '#a91d39'].map((c) => new THREE.Color(c));
export function stressColor(value: number, maximum: number) {
  const x = Math.max(0, Math.min(1, maximum > 0 ? value / maximum : 0)) * (stops.length - 1),
    i = Math.min(stops.length - 2, Math.floor(x));
  return stops[i].clone().lerp(stops[i + 1], x - i);
}
export const legendGradient = 'linear-gradient(90deg,#2443a2,#1786ba,#54c7b7,#f1d45d,#df6e32,#a91d39)';
const ratioStops = ['#397092', '#ddd1a1', '#f1ad46', '#b43242'].map((c) => new THREE.Color(c));
export const ratioGradient = 'linear-gradient(90deg,#397092,#ddd1a1,#f1ad46,#b43242)';
export function ratioColor(ratio: number) {
  const x = (Math.max(0, Math.min(2, ratio)) / 2) * 3,
    i = Math.min(2, Math.floor(x));
  return ratioStops[i].clone().lerp(ratioStops[i + 1], x - i);
}
export function solidFromBuffers(buffers: SolidBuffers) {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(buffers.positions, 3));
  geometry.setAttribute('normal', new THREE.BufferAttribute(buffers.normals, 3));
  geometry.setIndex(new THREE.BufferAttribute(buffers.index, 1));
  // Same material groups as the extrusion: faces, then walls.
  geometry.addGroup(0, buffers.faceIndexCount, 0);
  geometry.addGroup(buffers.faceIndexCount, buffers.index.length - buffers.faceIndexCount, 1);
  return geometry;
}
function extrudedGeometry(data: ViewData) {
  const shapes = (data.polygons ?? []).map((poly) => {
    const shape = new THREE.Shape(poly.outer.map((p) => new THREE.Vector2(p[0], p[1])));
    shape.holes = poly.holes.map((ring) => new THREE.Path(ring.map((p) => new THREE.Vector2(p[0], p[1]))));
    return shape;
  });
  const geometry = new THREE.ExtrudeGeometry(shapes, {
    depth: data.thickness_mm,
    bevelEnabled: false,
    steps: 1,
    curveSegments: 1,
  });
  geometry.translate(-data.width_mm / 2, -data.height_mm / 2, -data.thickness_mm / 2);
  return geometry;
}
/** Tiled faces when the scene carries tiles; one extrusion for scenes written before them. */
export function solidGeometry(data: ViewData) {
  return hasTiles(data) ? solidFromBuffers(tiledSolidBuffers(data)) : extrudedGeometry(data);
}
export function resultGeometry(data: ViewData, scale = 0, ratioField = false, colorMaximum?: number | null) {
  const nodes = data.positions_mm!,
    triangles = data.triangles!,
    displacement = data.displacements_mm!,
    stress = data.stress!;
  const pos: number[] = [],
    colors: number[] = [],
    scalar: number[] = [],
    sides: number[] = [],
    disp: number[] = [],
    physical: number[] = [],
    nodeIndex: number[] = [],
    elementId: number[] = [],
    faceSign: number[] = [];
  const boundaries = new Map<string, { a: number; b: number; count: number }>();
  function point(n: number, face: number): Point3 {
    const p = nodes[n],
      u = displacement[n];
    return [
      p[0] - data.width_mm / 2 + u[0] * scale,
      p[1] - data.height_mm / 2 + u[1] * scale,
      p[2] + (face * data.thickness_mm) / 2 + u[2] * scale,
    ];
  }
  function value(n: number, e: number, face: number) {
    return stress.location === 'node_faces'
      ? (face > 0 ? stress.top_MPa! : stress.bottom_MPa!)[n]
      : stress.element_MPa![e];
  }
  triangles.forEach((tri, e) => {
    // Preserve physical element numbering while correcting rendering winding.
    let [a, b, c] = tri;
    const p = nodes[a],
      q = nodes[b],
      r = nodes[c];
    if ((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]) < 0) [b, c] = [c, b];
    const legendMax = colorMaximum == null ? stress.max_MPa : colorMaximum;
    for (const face of [1, -1])
      for (const n of face > 0 ? [a, b, c] : [c, b, a]) {
        const v = value(n, e, face);
        const u = displacement[n];
        pos.push(...point(n, face));
        disp.push(u[0], u[1], u[2]);
        physical.push(nodes[n][0], nodes[n][1], nodes[n][2] + (face * data.thickness_mm) / 2);
        nodeIndex.push(n);
        elementId.push(e + 1);
        faceSign.push(face);
        scalar.push(v);
        const fy = data.model_assessment?.yield.strength_MPa;
        const color =
          ratioField && data.model_assessment?.yield.ratio != null && fy
            ? ratioColor(v / fy)
            : stressColor(v, legendMax);
        colors.push(...color.toArray());
      }
    for (const [a, b] of [
      [tri[0], tri[1]],
      [tri[1], tri[2]],
      [tri[2], tri[0]],
    ]) {
      const key = a < b ? `${a}:${b}` : `${b}:${a}`,
        old = boundaries.get(key);
      if (old) old.count++;
      else boundaries.set(key, { a, b, count: 1 });
    }
  });
  for (const { a, b, count } of boundaries.values())
    if (count === 1) {
      const at = point(a, 1),
        bt = point(b, 1),
        ab = point(a, -1),
        bb = point(b, -1);
      sides.push(...at, ...ab, ...bt, ...bt, ...ab, ...bb);
    }
  const faces = new THREE.BufferGeometry();
  faces.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  faces.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  faces.setAttribute('stress', new THREE.Float32BufferAttribute(scalar, 1));
  faces.setAttribute('displacement', new THREE.Float32BufferAttribute(disp, 3));
  faces.setAttribute('physical', new THREE.Float32BufferAttribute(physical, 3));
  faces.setAttribute('node', new THREE.Float32BufferAttribute(nodeIndex, 1));
  faces.setAttribute('element', new THREE.Float32BufferAttribute(elementId, 1));
  faces.setAttribute('faceSign', new THREE.Float32BufferAttribute(faceSign, 1));
  faces.computeVertexNormals();
  const walls = new THREE.BufferGeometry();
  walls.setAttribute('position', new THREE.Float32BufferAttribute(sides, 3));
  walls.computeVertexNormals();
  return { faces, walls };
}
const solidCache = new Map<string, THREE.BufferGeometry>();
// View data is never mutated in place, so the exact ring text of one polygons
// array can be kept: a re-render no longer serialises every contour again.
const ringKeys = new WeakMap<object, string>();
function ringsKey(polygons: ViewData['polygons']) {
  if (!polygons) return '[]';
  let key = ringKeys.get(polygons);
  if (key === undefined) {
    key = JSON.stringify(polygons.map((poly) => [poly.outer, poly.holes]));
    ringKeys.set(polygons, key);
  }
  return key;
}
export function solidKey(data: ViewData) {
  // Exact physical inputs and ring boundaries: neither rounding nor a hash
  // alone can establish that two cached solids are the same shape.
  return JSON.stringify([data.width_mm, data.height_mm, data.thickness_mm]) + ringsKey(data.polygons);
}
function remember(key: string, geometry: THREE.BufferGeometry) {
  if (solidCache.size >= 3) {
    const oldest = solidCache.keys().next().value!;
    solidCache.get(oldest)?.dispose();
    solidCache.delete(oldest);
  }
  solidCache.set(key, geometry);
}
export function cachedSolidGeometry(data: ViewData) {
  const key = solidKey(data);
  let cached = solidCache.get(key);
  if (!cached) {
    cached = solidGeometry(data);
    remember(key, cached);
  }
  return cached.clone();
}
const pendingSolids = new Map<string, Promise<THREE.BufferGeometry>>();
/**
 * Same cache, with tiled faces built off the main thread by `build` (a worker).
 * A failed build falls back to building here, so the plate is never missing.
 */
export async function cachedSolidGeometryAsync(data: ViewData, build: (input: SolidInput) => Promise<SolidBuffers>) {
  const key = solidKey(data);
  const cached = solidCache.get(key);
  if (cached) return cached.clone();
  let job = pendingSolids.get(key);
  if (!job) {
    job = (
      hasTiles(data)
        ? build(data).then(solidFromBuffers, () => solidGeometry(data))
        : Promise.resolve(data).then(solidGeometry)
    )
      .then((geometry) => {
        remember(key, geometry);
        return geometry;
      })
      .finally(() => pendingSolids.delete(key));
    pendingSolids.set(key, job);
  }
  return (await job).clone();
}
