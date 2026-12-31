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
  peak_normal?: { signed_mm: number; position_mm: Point3; displacement_mm?: Point3 };
  max_displacement_mm?: number;
  self_weight_force_N?: number[];
  model_assessment?: ModelAssessment;
  load_context?: LoadContext;
};
// Sequential blue → cyan → yellow → red, with no strength threshold implied.
export const stressStops = ['#2443a2', '#1786ba', '#54c7b7', '#f1d45d', '#df6e32', '#a91d39'].map(
  (c) => new THREE.Color(c),
);
export function stressColor(value: number, maximum: number, sqrt = false) {
  const norm = Math.max(0, Math.min(1, maximum > 0 ? value / maximum : 0));
  const x = (sqrt ? Math.sqrt(norm) : norm) * (stressStops.length - 1),
    i = Math.min(stressStops.length - 2, Math.floor(x));
  return stressStops[i].clone().lerp(stressStops[i + 1], x - i);
}
export const legendGradient = 'linear-gradient(90deg,#2443a2,#1786ba,#54c7b7,#f1d45d,#df6e32,#a91d39)';
export const ratioStops = ['#397092', '#ddd1a1', '#f1ad46', '#b43242'].map((c) => new THREE.Color(c));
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
/** Morph influences that amplify a result mesh's displacement by `scale` on the GPU, see `deformable`. */
export const deformationInfluences = (scale: number) => [scale, scale * scale];
/**
 * Non-indexed triangles whose displacement is a relative morph target, so a mesh amplifies it on the GPU and its
 * raycasts follow. A triangle with edges e1 + t·f1, e2 + t·f2 has the normal e1×e2 + t(e1×f2 + f1×e2) + t²(f1×f2):
 * two normal targets with influences [t, t²] keep the deformed shading exact. Normals stay unnormalised, as
 * three normalises them in the shaders.
 */
function deformable(geometry: THREE.BufferGeometry, position: Float32Array, displacement: Float32Array) {
  const linear = new Float32Array(position.length),
    quadratic = new Float32Array(position.length),
    normal = new Float32Array(position.length);
  for (let v = 0; v < position.length; v += 9) {
    const e1x = position[v + 3] - position[v],
      e1y = position[v + 4] - position[v + 1],
      e1z = position[v + 5] - position[v + 2],
      e2x = position[v + 6] - position[v],
      e2y = position[v + 7] - position[v + 1],
      e2z = position[v + 8] - position[v + 2],
      f1x = displacement[v + 3] - displacement[v],
      f1y = displacement[v + 4] - displacement[v + 1],
      f1z = displacement[v + 5] - displacement[v + 2],
      f2x = displacement[v + 6] - displacement[v],
      f2y = displacement[v + 7] - displacement[v + 1],
      f2z = displacement[v + 8] - displacement[v + 2];
    const n0 = [e1y * e2z - e1z * e2y, e1z * e2x - e1x * e2z, e1x * e2y - e1y * e2x],
      n1 = [
        e1y * f2z - e1z * f2y + f1y * e2z - f1z * e2y,
        e1z * f2x - e1x * f2z + f1z * e2x - f1x * e2z,
        e1x * f2y - e1y * f2x + f1x * e2y - f1y * e2x,
      ],
      n2 = [f1y * f2z - f1z * f2y, f1z * f2x - f1x * f2z, f1x * f2y - f1y * f2x];
    for (let corner = 0; corner < 9; corner += 3) {
      normal.set(n0, v + corner);
      linear.set(n1, v + corner);
      quadratic.set(n2, v + corner);
    }
  }
  geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
  geometry.setAttribute('normal', new THREE.BufferAttribute(normal, 3));
  geometry.morphAttributes.position = [
    new THREE.BufferAttribute(displacement, 3),
    new THREE.BufferAttribute(new Float32Array(position.length), 3),
  ];
  geometry.morphAttributes.normal = [new THREE.BufferAttribute(linear, 3), new THREE.BufferAttribute(quadratic, 3)];
  geometry.morphTargetsRelative = true;
  return geometry;
}
/**
 * Result faces and walls, placed with the displacement amplified by `scale`. They carry the stress and the
 * displacement, not colours: the field, its scale and any further amplification are applied on the GPU
 * (`createFieldMaterial`, `deformationInfluences`) without rebuilding them.
 */
export function resultGeometry(data: ViewData, scale = 0) {
  const nodes = data.positions_mm!,
    triangles = data.triangles!,
    displacement = data.displacements_mm!,
    stress = data.stress!;
  const vertices = triangles.length * 6,
    pos = new Float32Array(vertices * 3),
    disp = new Float32Array(vertices * 3),
    physical = new Float32Array(vertices * 3),
    scalar = new Float32Array(vertices),
    nodeIndex = new Float32Array(vertices),
    elementId = new Float32Array(vertices),
    faceSign = new Float32Array(vertices);
  const boundaries = new Map<string, { a: number; b: number; count: number }>();
  const dx = -data.width_mm / 2,
    dy = -data.height_mm / 2,
    half = data.thickness_mm / 2;
  function place(target: Float32Array, at: number, n: number, face: number) {
    const p = nodes[n],
      u = displacement[n];
    target[at] = p[0] + dx + u[0] * scale;
    target[at + 1] = p[1] + dy + u[1] * scale;
    target[at + 2] = p[2] + face * half + u[2] * scale;
  }
  let vertex = 0;
  triangles.forEach((tri, e) => {
    // Preserve physical element numbering while correcting rendering winding.
    let [a, b, c] = tri;
    const p = nodes[a],
      q = nodes[b],
      r = nodes[c];
    if ((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]) < 0) [b, c] = [c, b];
    for (const face of [1, -1])
      for (const n of face > 0 ? [a, b, c] : [c, b, a]) {
        const u = displacement[n];
        place(pos, vertex * 3, n, face);
        disp.set(u, vertex * 3);
        physical[vertex * 3] = nodes[n][0];
        physical[vertex * 3 + 1] = nodes[n][1];
        physical[vertex * 3 + 2] = nodes[n][2] + face * half;
        scalar[vertex] =
          stress.location === 'node_faces'
            ? (face > 0 ? stress.top_MPa! : stress.bottom_MPa!)[n]
            : stress.element_MPa![e];
        nodeIndex[vertex] = n;
        elementId[vertex] = e + 1;
        faceSign[vertex] = face;
        vertex++;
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
  const edges = [...boundaries.values()].filter((edge) => edge.count === 1),
    sides = new Float32Array(edges.length * 18),
    sideDisp = new Float32Array(sides.length);
  edges.forEach(({ a, b }, i) => {
    // Two triangles per boundary edge: top a, bottom a, top b, then top b, bottom a, bottom b.
    const corners: [number, number][] = [
      [a, 1],
      [a, -1],
      [b, 1],
      [b, 1],
      [a, -1],
      [b, -1],
    ];
    corners.forEach(([n, face], k) => {
      place(sides, i * 18 + k * 3, n, face);
      sideDisp.set(displacement[n], i * 18 + k * 3);
    });
  });
  const faces = deformable(new THREE.BufferGeometry(), pos, disp);
  faces.setAttribute('stress', new THREE.BufferAttribute(scalar, 1));
  faces.setAttribute('displacement', new THREE.BufferAttribute(disp, 3));
  faces.setAttribute('physical', new THREE.BufferAttribute(physical, 3));
  faces.setAttribute('node', new THREE.BufferAttribute(nodeIndex, 1));
  faces.setAttribute('element', new THREE.BufferAttribute(elementId, 1));
  faces.setAttribute('faceSign', new THREE.BufferAttribute(faceSign, 1));
  const walls = deformable(new THREE.BufferGeometry(), sides, sideDisp);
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
