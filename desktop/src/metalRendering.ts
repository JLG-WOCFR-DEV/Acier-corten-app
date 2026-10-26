import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import {
  cortenExposure,
  materialPreset,
  type CortenExposure,
  type MaterialAppearance,
  type MaterialPreset,
} from './materialAppearance.ts';

// Repeatable periodic noise: no downloaded assets and no baked lighting in the color map.
const fract = (n: number) => n - Math.floor(n);
const hash = (x: number, y: number) => fract(Math.sin(x * 127.1 + y * 311.7 + 41.7) * 43758.5453);
function noise(u: number, v: number, cells: number, rows = cells): number {
  const x = fract(u) * cells,
    y = fract(v) * rows,
    i = Math.floor(x),
    j = Math.floor(y);
  const smooth = (n: number) => n * n * (3 - 2 * n),
    a = smooth(x - i),
    b = smooth(y - j);
  const get = (dx: number, dy: number) => hash((i + dx + cells) % cells, (j + dy + rows) % rows);
  return (get(0, 0) * (1 - a) + get(1, 0) * a) * (1 - b) + (get(0, 1) * (1 - a) + get(1, 1) * a) * b;
}
type Rgb = [number, number, number];
const hexRgb = (hex: string): Rgb => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255) as Rgb;
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const mixRgb = (a: Rgb, b: Rgb, t: number): Rgb => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)];
const clamp01 = (n: number) => Math.max(0, Math.min(1, n));
const smoothstep = (e0: number, e1: number, n: number) => {
  const t = clamp01((n - e0) / (e1 - e0));
  return t * t * (3 - 2 * t);
};
// Rust hue from fresh flash rust to the stabilised violet-brown patina (sRGB, estimated).
const RUST: readonly Rgb[] = [hexRgb('#693204'), hexRgb('#562b0f'), hexRgb('#2b0f05')];
const rustTone = (age: number) =>
  age < 0.5 ? mixRgb(RUST[0], RUST[1], age * 2) : mixRgb(RUST[1], RUST[2], (age - 0.5) * 2);
// The patch field is concentrated around 0.5. Thresholds follow its deciles (measured on a 256 px tile),
// so `rust` is the share of the face covered.
const PATCH_DECILES = [0, 0.355, 0.398, 0.429, 0.455, 0.48, 0.505, 0.531, 0.561, 0.601, 1];
function rustCover(rust: number, patches: number) {
  if (rust <= 0) return 0;
  if (rust >= 1) return 1;
  const k = (1 - rust) * (PATCH_DECILES.length - 1),
    i = Math.floor(k),
    threshold = mix(PATCH_DECILES[i], PATCH_DECILES[i + 1], k - i);
  return smoothstep(threshold - 0.05, threshold + 0.05, patches);
}
function weathering(preset: MaterialPreset, exposure: CortenExposure, u: number, v: number) {
  const stage = cortenExposure(exposure),
    patches = noise(u, v, 3) * 0.5 + noise(u, v, 7) * 0.3 + noise(u, v, 17) * 0.2,
    mid = noise(u, v, 29) * 0.6 + noise(u, v, 61) * 0.4,
    fine = noise(u, v, 97),
    // Few rows along v (the panel's vertical): run-off streaks follow gravity.
    streak = smoothstep(0.58, 0.78, noise(u, v, 96, 3)) * stage.streaks;
  const mill = mixRgb(hexRgb(preset.colors[0]), hexRgb(preset.colors[1]), patches * 0.7 + fine * 0.3),
    rust = rustCover(stage.rust, patches * 0.55 + mid * 0.45),
    age = clamp01(stage.age + (mid - 0.5) * 0.28 - streak * 0.15),
    tone = 0.82 + 0.32 * fine;
  const oxide = mixRgb(
    rustTone(age).map((c) => c * tone) as Rgb,
    age < 0.4 ? hexRgb('#794107') : hexRgb('#220b02'),
    streak * 0.5,
  );
  return {
    rgb: mixRgb(mill, oxide, rust),
    // Mill scale stays metallic; rust is a dielectric oxide.
    metalness: mix(preset.metalness, 0.02, rust),
    roughness: clamp01(mix(preset.roughness - 0.05 + fine * 0.1, 0.9 + fine * 0.08 - age * 0.06, rust)),
    height: mix(fine * 0.2, 0.25 + mid * 0.45 + fine * 0.3 * (1 - age * 0.5), rust),
    rust,
  };
}
export function surfaceSample(
  id: string,
  u: number,
  v: number,
  grain: MaterialAppearance['grain'] = 'vertical',
  exposure: CortenExposure = '1y',
) {
  const preset = materialPreset(id);
  if (preset.finish === 'weathering') return weathering(preset, exposure, u, v);
  const macro = noise(u, v, 5) * 0.55 + noise(u, v, 13) * 0.3 + noise(u, v, 43) * 0.15;
  const across = grain === 'vertical' ? u : v;
  const brushed = noise(across, grain === 'vertical' ? v : u, 128, 4);
  const grainValue = preset.finish === 'brushed' ? brushed * 0.8 + macro * 0.2 : macro;
  const fine = noise(u, v, 119);
  // The brushing is a microscopic relief; its reflection comes mainly from anisotropy.
  // Large normal perturbations at this frequency cause speckled highlights when zoomed out.
  return {
    rgb: mixRgb(hexRgb(preset.colors[0]), hexRgb(preset.colors[1]), grainValue),
    metalness: preset.metalness,
    height:
      preset.finish === 'polished'
        ? fine * 0.03
        : preset.finish === 'brushed'
          ? brushed * 0.12
          : macro * 0.6 + fine * 0.4,
    roughness: Math.max(0.03, Math.min(1, preset.roughness + (grainValue - 0.5) * 0.08)),
    rust: 0,
  };
}
/** Edge texture period: u runs along the cut, v through the thickness. */
export const EDGE_TILE_MM = 8;
export function edgeSample(id: string, u: number, v: number, exposure: CortenExposure = '1y') {
  const preset = materialPreset(id),
    // Laser striations cross the thickness: they vary along the cut only.
    striation = noise(u, v, 16, 1) * 0.7 + noise(u, v, 47, 1) * 0.3,
    grain = noise(u, v, 23, 5);
  let rgb: Rgb, metalness: number, roughness: number;
  if (preset.cut === 'coated') {
    rgb = hexRgb(preset.edgeColor).map((c) => c * (0.96 + striation * 0.08)) as Rgb;
    metalness = preset.metalness;
    roughness = preset.roughness;
  } else if (preset.cut === 'oxygen') {
    rgb = hexRgb(preset.edgeColor).map((c) => c * (0.8 + striation * 0.4)) as Rgb;
    metalness = 0.55;
    roughness = 0.5 + (1 - striation) * 0.15;
  } else {
    rgb = hexRgb(preset.edgeColor).map((c) => c * (0.92 + striation * 0.12)) as Rgb;
    metalness = 1;
    roughness = 0.25 + striation * 0.12;
  }
  let rust = 0;
  if (preset.finish === 'weathering') {
    // Sharp cut edges rust ahead of the face; the oxide is a little darker there.
    const stage = cortenExposure(exposure);
    rust = stage.rust > 0 ? clamp01(stage.rust * 1.5 + (grain - 0.5) * 0.4) : 0;
    const oxide = rustTone(Math.min(1, stage.age + 0.1)).map((c) => c * (0.78 + striation * 0.18)) as Rgb;
    rgb = mixRgb(rgb, oxide, rust);
    metalness = mix(metalness, 0.02, rust);
    roughness = mix(roughness, 0.85, rust);
  }
  return { rgb, metalness, roughness: clamp01(roughness), rust };
}
function texture(bytes: Uint8Array, size: number, color = false): THREE.DataTexture {
  const map = new THREE.DataTexture(bytes, size, size, THREE.RGBAFormat);
  map.wrapS = map.wrapT = THREE.RepeatWrapping;
  map.magFilter = THREE.LinearFilter;
  map.minFilter = THREE.LinearMipmapLinearFilter;
  map.generateMipmaps = true;
  map.colorSpace = color ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  map.needsUpdate = true;
  return map;
}
// glTF ORM packing, read by three.js: G = roughness, B = metalness; R (occlusion) unused.
function writeOrm(bytes: Uint8Array, offset: number, roughness: number, metalness: number) {
  bytes[offset] = 255;
  bytes[offset + 1] = Math.round(roughness * 255);
  bytes[offset + 2] = Math.round(metalness * 255);
  bytes[offset + 3] = 255;
}
function writeRgb(bytes: Uint8Array, offset: number, rgb: Rgb) {
  for (let i = 0; i < 3; i++) bytes[offset + i] = Math.round(clamp01(rgb[i]) * 255);
  bytes[offset + 3] = 255;
}
export function createMetalMaterials(
  appearance: MaterialAppearance,
  clipPlane: THREE.Plane,
  maxAnisotropy = 1,
  size = 256,
) {
  if (!Number.isInteger(size) || size < 8 || size > 512) throw Error('Résolution de texture invalide.');
  const preset = materialPreset(appearance.preset),
    color = new Uint8Array(size * size * 4),
    orm = new Uint8Array(color.length),
    normal = new Uint8Array(color.length),
    heights = new Float32Array(size * size);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const sample = surfaceSample(preset.id, x / size, y / size, appearance.grain, appearance.exposure),
        offset = (y * size + x) * 4;
      writeRgb(color, offset, sample.rgb);
      writeOrm(orm, offset, sample.roughness, sample.metalness);
      heights[y * size + x] = sample.height;
    }
  const height = (x: number, y: number) => heights[((y + size) % size) * size + ((x + size) % size)];
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const offset = (y * size + x) * 4,
        dx = height(x + 1, y) - height(x - 1, y),
        dy = height(x, y + 1) - height(x, y - 1);
      const n = new THREE.Vector3(-dx * 2, -dy * 2, 1).normalize();
      normal[offset] = Math.round((n.x * 0.5 + 0.5) * 255);
      normal[offset + 1] = Math.round((n.y * 0.5 + 0.5) * 255);
      normal[offset + 2] = Math.round((n.z * 0.5 + 0.5) * 255);
      normal[offset + 3] = 255;
    }
  const edgeSize = Math.min(64, size),
    edgeColor = new Uint8Array(edgeSize * edgeSize * 4),
    edgeOrm = new Uint8Array(edgeColor.length);
  for (let y = 0; y < edgeSize; y++)
    for (let x = 0; x < edgeSize; x++) {
      const sample = edgeSample(preset.id, x / edgeSize, y / edgeSize, appearance.exposure),
        offset = (y * edgeSize + x) * 4;
      writeRgb(edgeColor, offset, sample.rgb);
      writeOrm(edgeOrm, offset, sample.roughness, sample.metalness);
    }
  const maps = {
    color: texture(color, size, true),
    orm: texture(orm, size),
    normal: texture(normal, size),
    edgeColor: texture(edgeColor, edgeSize, true),
    edgeOrm: texture(edgeOrm, edgeSize),
  };
  for (const map of Object.values(maps)) map.anisotropy = Math.min(4, maxAnisotropy);
  // Edges share the face UVs (millimetres / tileMm); their maps repeat every EDGE_TILE_MM.
  for (const map of [maps.edgeColor, maps.edgeOrm]) map.repeat.setScalar(preset.tileMm / EDGE_TILE_MM);
  const face = new THREE.MeshPhysicalMaterial({
    color: '#ffffff',
    map: maps.color,
    roughness: 1,
    roughnessMap: maps.orm,
    metalness: 1,
    metalnessMap: maps.orm,
    normalMap: maps.normal,
    normalScale: new THREE.Vector2(preset.relief, preset.relief),
    anisotropy: preset.anisotropy,
    anisotropyRotation: appearance.grain === 'vertical' ? Math.PI / 2 : 0,
    side: THREE.DoubleSide,
    clippingPlanes: [clipPlane],
  });
  const edge = new THREE.MeshStandardMaterial({
    color: '#ffffff',
    map: maps.edgeColor,
    roughness: 1,
    roughnessMap: maps.edgeOrm,
    metalness: 1,
    metalnessMap: maps.edgeOrm,
    side: THREE.DoubleSide,
    clippingPlanes: [clipPlane],
  });
  return {
    face,
    edge,
    maps,
    tileMm: preset.tileMm,
    dispose: () => {
      face.dispose();
      edge.dispose();
      Object.values(maps).forEach((map) => map.dispose());
    },
  };
}
export function physicalUVs(geometry: THREE.BufferGeometry, tileMm: number): THREE.BufferGeometry {
  if (!Number.isFinite(tileMm) || tileMm <= 0) throw Error('Échelle de texture invalide.');
  const position = geometry.getAttribute('physical') ?? geometry.getAttribute('position'),
    normal = geometry.getAttribute('normal'),
    uv = new Float32Array(position.count * 2),
    tangents = new Float32Array(position.count * 4);
  // Reused vectors: dense plates have hundreds of thousands of vertices.
  const face = geometry.hasAttribute('faceSign'),
    n = new THREE.Vector3(),
    tangent = new THREE.Vector3();
  for (let i = 0; i < position.count; i++) {
    // Face textures stay anchored to the undeformed coordinates when displacement is amplified.
    const nx = Math.abs(normal?.getX(i) ?? 0),
      ny = Math.abs(normal?.getY(i) ?? 0),
      nz = Math.abs(normal?.getZ(i) ?? 1);
    const flat = face || nz >= Math.max(nx, ny),
      yz = !flat && nx >= ny;
    uv[i * 2] = (flat ? position.getX(i) : yz ? position.getY(i) : position.getX(i)) / tileMm;
    uv[i * 2 + 1] = (flat ? position.getY(i) : position.getZ(i)) / tileMm;
    // Explicit tangents avoid unstable screen-space derivatives on small/thin triangles.
    n.set(normal?.getX(i) ?? 0, normal?.getY(i) ?? 0, normal?.getZ(i) ?? 1).normalize();
    tangent.set(yz ? 0 : 1, yz ? 1 : 0, 0);
    tangent.addScaledVector(n, -tangent.dot(n));
    if (tangent.lengthSq() < 1e-12) {
      tangent.set(0, 1, 0);
      tangent.addScaledVector(n, -tangent.dot(n));
    }
    tangent.normalize();
    const sign = flat ? Math.sign(n.z) : yz ? Math.sign(n.x) : -Math.sign(n.y);
    tangents[i * 4] = tangent.x;
    tangents[i * 4 + 1] = tangent.y;
    tangents[i * 4 + 2] = tangent.z;
    tangents[i * 4 + 3] = sign || 1;
  }
  geometry.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  geometry.setAttribute('tangent', new THREE.BufferAttribute(tangents, 4));
  return geometry;
}
export function createStudioEnvironment(renderer: THREE.WebGLRenderer, scene: THREE.Scene) {
  const room = new RoomEnvironment(),
    generator = new THREE.PMREMGenerator(renderer),
    target = generator.fromScene(room, 0.04);
  scene.environment = target.texture;
  scene.environmentIntensity = 0.8;
  room.dispose();
  generator.dispose();
  return () => {
    scene.environment = null;
    target.dispose();
  };
}
/** Height of the garden figure, for scale only. */
export const HUMAN_HEIGHT_MM = 1750;
const HUMAN_SCALE_FROM_MM = 400,
  POST_MM = 60,
  FIGURE_GAP_MM = 650,
  FIGURE_Z_MM = -400;
/** Box of the garden scale references (posts and figure) around a centred plate, `null` below panel size. */
export function scaleReferenceBounds(width: number, height: number, thickness: number) {
  if (Math.max(width, height, 1) < HUMAN_SCALE_FROM_MM) return null;
  const figure = width / 2 + POST_MM + FIGURE_GAP_MM;
  return {
    min: [-(figure + 300), -height / 2, FIGURE_Z_MM - 150] as [number, number, number],
    max: [width / 2 + POST_MM, -height / 2 + HUMAN_HEIGHT_MM, thickness / 2] as [number, number, number],
  };
}
type Box = { min: [number, number, number]; max: [number, number, number] };
/** The plate's box widened to the garden's scale references, with a margin that keeps the nearest
 * edge inside perspective views; the plate's own box elsewhere. */
export function gardenBounds(
  plate: Box,
  size: { width_mm: number; height_mm: number; thickness_mm: number },
  garden: boolean,
): Box {
  const extra = garden ? scaleReferenceBounds(size.width_mm, size.height_mm, size.thickness_mm) : null;
  if (!extra) return plate;
  const min = plate.min.map((v, i) => Math.min(v, extra.min[i])),
    max = plate.max.map((v, i) => Math.max(v, extra.max[i])),
    pad = 0.1 * Math.max(...max.map((v, i) => v - min[i]));
  return { min: min.map((v) => v - pad) as Box['min'], max: max.map((v) => v + pad) as Box['max'] };
}
export function createPresentation(
  scene: THREE.Scene,
  width: number,
  height: number,
  thickness: number,
  garden: boolean,
) {
  const span = Math.max(width, height, 1),
    group = new THREE.Group();
  group.userData.role = 'presentation';
  const receive = (mesh: THREE.Mesh) => {
    mesh.receiveShadow = true;
    group.add(mesh);
  };
  if (garden) {
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(span * 12, span * 12),
      new THREE.MeshStandardMaterial({ color: '#b4b19e', roughness: 1 }),
    );
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -height / 2 - 0.1;
    receive(ground);
    for (let i = 0; i < 7; i++) {
      const shrub = new THREE.Mesh(
        new THREE.SphereGeometry(1, 12, 8),
        new THREE.MeshStandardMaterial({ color: i % 2 ? '#536747' : '#6a7956', roughness: 1 }),
      );
      shrub.scale.set(span * 0.22, span * (0.22 + (i % 3) * 0.035), span * 0.13);
      shrub.position.set((i - 3) * span * 0.28, -height / 2 + shrub.scale.y * 0.72, -span * 0.5);
      shrub.castShadow = true;
      receive(shrub);
    }
    // Scale references at panel size only: next to a small part they would fill the view.
    if (span >= HUMAN_SCALE_FROM_MM) {
      const floor = -height / 2 - 0.1,
        matte = (color: string) => new THREE.MeshStandardMaterial({ color, roughness: 0.9 });
      const add = (geometry: THREE.BufferGeometry, color: string, x: number, y: number, z = 0) => {
        const mesh = new THREE.Mesh(geometry, matte(color));
        mesh.position.set(x, y, z);
        mesh.castShadow = true;
        mesh.userData.role = 'scale-reference';
        receive(mesh);
        return mesh;
      };
      // Two illustrative square posts against the side edges; no fixing is drawn or implied.
      for (const side of [-1, 1])
        add(
          new THREE.BoxGeometry(POST_MM, height, POST_MM),
          '#4a4a48',
          side * (width / 2 + POST_MM / 2),
          0,
          -thickness / 2 - POST_MM / 2,
        );
      // A 1.75 m standing figure on the left, feet on the ground, set back: the 3/4 camera looks from the right.
      const x = -(width / 2 + POST_MM + FIGURE_GAP_MM),
        z = FIGURE_Z_MM,
        figure = '#7d8a92';
      for (const leg of [-1, 1]) add(new THREE.CapsuleGeometry(65, 760, 4, 12), figure, x + leg * 85, floor + 445, z);
      for (const arm of [-1, 1]) add(new THREE.CapsuleGeometry(45, 560, 4, 12), figure, x + arm * 245, floor + 1130, z);
      add(new THREE.CapsuleGeometry(150, 400, 4, 16), figure, x, floor + 1180, z).scale.set(1.15, 1, 0.65);
      add(new THREE.SphereGeometry(105, 20, 14), figure, x, floor + HUMAN_HEIGHT_MM - 105, z);
    }
  } else {
    const backing = new THREE.Mesh(
      new THREE.PlaneGeometry(span * 12, span * 12),
      new THREE.MeshStandardMaterial({ color: '#e4e4e2', roughness: 1 }),
    );
    backing.position.z = -Math.max(thickness * 3, span * 0.035);
    receive(backing);
  }
  scene.add(group);
  return {
    group,
    dispose: () => {
      scene.remove(group);
      group.traverse((item) => {
        if (item instanceof THREE.Mesh) {
          item.geometry.dispose();
          const materials = Array.isArray(item.material) ? item.material : [item.material];
          materials.forEach((m) => m.dispose());
        }
      });
    },
  };
}
