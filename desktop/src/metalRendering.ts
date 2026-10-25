import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { materialPreset, type MaterialAppearance } from './materialAppearance.ts';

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
export function surfaceSample(id: string, u: number, v: number, grain: MaterialAppearance['grain'] = 'vertical') {
  const preset = materialPreset(id),
    macro = noise(u, v, 5) * 0.55 + noise(u, v, 13) * 0.3 + noise(u, v, 43) * 0.15;
  const across = grain === 'vertical' ? u : v;
  const brushed = noise(across, grain === 'vertical' ? v : u, 128, 4);
  const grainValue = preset.finish === 'brushed' ? brushed * 0.8 + macro * 0.2 : macro;
  const fine = noise(u, v, 119);
  // The brushing is a microscopic relief; its reflection comes mainly from anisotropy.
  // Large normal perturbations at this frequency cause speckled highlights when zoomed out.
  return {
    color: grainValue,
    height:
      preset.finish === 'polished'
        ? fine * 0.03
        : preset.finish === 'brushed'
          ? brushed * 0.12
          : macro * 0.6 + fine * 0.4,
    roughness: Math.max(
      0.03,
      Math.min(1, preset.roughness + (grainValue - 0.5) * (preset.finish === 'oxide' ? 0.22 : 0.08)),
    ),
  };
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
export function createMetalMaterials(
  appearance: MaterialAppearance,
  clipPlane: THREE.Plane,
  maxAnisotropy = 1,
  size = 256,
) {
  if (!Number.isInteger(size) || size < 8 || size > 512) throw Error('Résolution de texture invalide.');
  const preset = materialPreset(appearance.preset),
    color = new Uint8Array(size * size * 4),
    rough = new Uint8Array(color.length),
    normal = new Uint8Array(color.length),
    heights = new Float32Array(size * size);
  const c0 = new THREE.Color(preset.colors[0]).convertLinearToSRGB(),
    c1 = new THREE.Color(preset.colors[1]).convertLinearToSRGB();
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const u = x / size,
        v = y / size,
        sample = surfaceSample(preset.id, u, v, appearance.grain),
        offset = (y * size + x) * 4;
      for (let i = 0; i < 3; i++) {
        const key = (['r', 'g', 'b'] as const)[i];
        color[offset + i] = Math.round((c0[key] * (1 - sample.color) + c1[key] * sample.color) * 255);
        rough[offset + i] = Math.round(sample.roughness * 255);
      }
      heights[y * size + x] = sample.height;
      color[offset + 3] = rough[offset + 3] = 255;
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
      color[offset + 3] = rough[offset + 3] = normal[offset + 3] = 255;
    }
  const maps = { color: texture(color, size, true), roughness: texture(rough, size), normal: texture(normal, size) };
  for (const map of Object.values(maps)) map.anisotropy = Math.min(4, maxAnisotropy);
  const face = new THREE.MeshPhysicalMaterial({
    color: '#ffffff',
    map: maps.color,
    roughness: 1,
    roughnessMap: maps.roughness,
    normalMap: maps.normal,
    normalScale: new THREE.Vector2(preset.relief, preset.relief),
    metalness: preset.metalness,
    anisotropy: preset.anisotropy,
    anisotropyRotation: appearance.grain === 'vertical' ? Math.PI / 2 : 0,
    side: THREE.DoubleSide,
    clippingPlanes: [clipPlane],
  });
  const edge = new THREE.MeshStandardMaterial({
    color: preset.edgeColor,
    metalness: preset.finish === 'paint' ? 0 : 0.85,
    roughness: 0.5,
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
