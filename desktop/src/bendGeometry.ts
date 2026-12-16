import * as THREE from 'three';
import { solidGeometry, type ViewData } from './plateGeometry.ts';
import { physicalUVs } from './metalRendering.ts';
import { bendSetup, bendRotation, mapBendPoint, type BendSpec, type BendSetup } from './workshopBendingModel.ts';

type Vertex = [number, number, number];
export type PreparedBend = {
  geometry: THREE.BufferGeometry;
  flatPositions: Float32Array;
  flatNormals: Float32Array;
  flatTangents: Float32Array;
  setup: BendSetup;
  spec: BendSpec;
  data: ViewData;
};
export function bendEnvelope(data: ViewData, spec: BendSpec): THREE.Box3 {
  const setup = bendSetup(data, spec);
  if (!setup.valid) throw Error(setup.errors[0]);
  const box = new THREE.Box3(),
    vertical = spec.axis === 'vertical',
    other = (vertical ? data.height_mm : data.width_mm) / 2;
  // Bound the full rectangular stock, including intermediate angles. This remains
  // independent of hole density and avoids reframing during playback.
  for (let step = 0; step <= 32; step++) {
    const progress = step / 32,
      angle = ((Math.abs(spec.angleDeg) * Math.PI) / 180) * progress;
    const along = [-setup.extent / 2, setup.extent / 2, setup.start - setup.extent / 2, setup.end - setup.extent / 2];
    if (angle > Math.PI / 2) along.push(setup.start - setup.extent / 2 + (setup.length * (Math.PI / 2)) / angle);
    for (const u of along)
      for (const v of [-other, other])
        for (const z of [-data.thickness_mm / 2, data.thickness_mm / 2]) {
          const p: Vertex = vertical ? [u, v, z] : [v, u, z];
          box.expandByPoint(new THREE.Vector3(...mapBendPoint(p, spec, setup, data, progress)));
        }
  }
  return box.expandByScalar(Math.max(data.width_mm, data.height_mm) * 0.02);
}
function clip(poly: Vertex[], axis: number, cut: number, keepLow: boolean): Vertex[] {
  const output: Vertex[] = [];
  for (let i = 0; i < poly.length; i++) {
    const a = poly[i],
      b = poly[(i + 1) % poly.length],
      da = a[axis] - cut,
      db = b[axis] - cut;
    const ina = keepLow ? da <= 0 : da >= 0,
      inb = keepLow ? db <= 0 : db >= 0;
    if (ina) output.push(a);
    if (ina !== inb) {
      const t = da / (da - db);
      output.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]);
    }
  }
  return output;
}
export function prepareBendGeometry(data: ViewData, spec: BendSpec, tileMm = 100): PreparedBend {
  const setup = bendSetup(data, spec);
  if (!setup.valid) throw Error(setup.errors[0]);
  // Tiled solids share vertices; the bend cuts and moves each triangle on its own.
  const built = solidGeometry(data),
    source = built.index ? built.toNonIndexed() : built;
  if (source !== built) built.dispose();
  const position = source.getAttribute('position'),
    normal = source.getAttribute('normal');
  const axis = spec.axis === 'vertical' ? 0 : 1,
    segments = Math.max(1, Math.ceil(Math.abs(spec.angleDeg) / 5));
  const cuts = setup.length
    ? [...Array(segments + 1)].map((_, i) => setup.start - setup.extent / 2 + (i * setup.length) / segments)
    : [];
  const positions: number[] = [],
    normals: number[] = [],
    groups: { start: number; count: number; materialIndex: number }[] = [];
  try {
    for (const group of source.groups) {
      const start = positions.length / 3;
      for (let i = group.start; i < group.start + group.count; i += 3) {
        const triangle = [0, 1, 2].map(
          (j) => [position.getX(i + j), position.getY(i + j), position.getZ(i + j)] as Vertex,
        );
        let pieces: Vertex[][] = [triangle];
        for (const cut of cuts) {
          const next: Vertex[][] = [];
          for (const poly of pieces) {
            const low = Math.min(...poly.map((p) => p[axis])),
              high = Math.max(...poly.map((p) => p[axis]));
            if (low >= cut || high <= cut) next.push(poly);
            else next.push(clip(poly, axis, cut, true), clip(poly, axis, cut, false));
          }
          pieces = next;
        }
        const n = [normal.getX(i), normal.getY(i), normal.getZ(i)];
        for (const poly of pieces)
          for (let j = 1; j + 1 < poly.length; j++) {
            const [a, b, c] = [poly[0], poly[j], poly[j + 1]];
            const cross = new THREE.Vector3()
              .subVectors(new THREE.Vector3(...b), new THREE.Vector3(...a))
              .cross(new THREE.Vector3().subVectors(new THREE.Vector3(...c), new THREE.Vector3(...a)));
            if (cross.lengthSq() < 1e-16) continue;
            positions.push(...a, ...b, ...c);
            normals.push(...n, ...n, ...n);
            if (positions.length / 3 > 300000)
              throw Error('Motif trop complexe pour cet aperçu de pliage ; simplifiez le contour.');
          }
      }
      groups.push({ start, count: positions.length / 3 - start, materialIndex: group.materialIndex ?? 0 });
    }
  } finally {
    source.dispose();
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  for (const group of groups) geometry.addGroup(group.start, group.count, group.materialIndex);
  physicalUVs(geometry, tileMm);
  const prepared = {
    geometry,
    flatPositions: new Float32Array(positions),
    flatNormals: new Float32Array(normals),
    flatTangents: new Float32Array(geometry.getAttribute('tangent').array),
    setup,
    spec: { ...spec },
    data,
  };
  deformBendGeometry(prepared, 0);
  return prepared;
}
function rotate(x: number, y: number, z: number, angle: number, vertical: boolean): Vertex {
  const c = Math.cos(angle),
    s = Math.sin(angle);
  return vertical ? [x * c - z * s, y, x * s + z * c] : [x, y * c - z * s, y * s + z * c];
}
export function deformBendGeometry(prepared: PreparedBend, progress: number): void {
  if (!Number.isFinite(progress) || progress < 0 || progress > 1) throw Error('Progression géométrique invalide.');
  const { geometry, flatPositions, flatNormals, flatTangents, setup, spec, data } = prepared;
  const position = geometry.getAttribute('position'),
    normal = geometry.getAttribute('normal'),
    tangent = geometry.getAttribute('tangent'),
    vertical = spec.axis === 'vertical';
  for (let i = 0; i < position.count; i++) {
    const p = flatPositions.slice(i * 3, i * 3 + 3) as unknown as Vertex;
    position.setXYZ(i, ...mapBendPoint(p, spec, setup, data, progress));
    const angle = bendRotation(p[vertical ? 0 : 1], setup, spec, progress);
    normal.setXYZ(i, ...rotate(flatNormals[i * 3], flatNormals[i * 3 + 1], flatNormals[i * 3 + 2], angle, vertical));
    tangent.setXYZW(
      i,
      ...rotate(flatTangents[i * 4], flatTangents[i * 4 + 1], flatTangents[i * 4 + 2], angle, vertical),
      flatTangents[i * 4 + 3],
    );
  }
  position.needsUpdate = normal.needsUpdate = tangent.needsUpdate = true;
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
}
