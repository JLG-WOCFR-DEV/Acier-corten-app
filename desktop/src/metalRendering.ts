import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import {
  cortenExposure,
  materialPreset,
  type CortenExposure,
  type MaterialAppearance,
  type MaterialPreset,
} from './materialAppearance.ts';
import {
  clamp01,
  dataTexture as texture,
  hexRgb,
  mix,
  mixRgb,
  noise,
  normalBytes,
  smoothstep,
  writeRgb,
  type Rgb,
} from './view3d/procedural.ts';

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
// glTF ORM packing, read by three.js: G = roughness, B = metalness; R (occlusion) unused.
function writeOrm(bytes: Uint8Array, offset: number, roughness: number, metalness: number) {
  bytes[offset] = 255;
  bytes[offset + 1] = Math.round(roughness * 255);
  bytes[offset + 2] = Math.round(metalness * 255);
  bytes[offset + 3] = 255;
}
/** Share of brightness the macro field moves, ± half of it, by finish. Rust patinas the most. */
export const MACRO_VARIATION: Record<MaterialPreset['finish'], number> = {
  weathering: 0.34,
  raw: 0.18,
  zinc: 0.14,
  brushed: 0.05,
  polished: 0.03,
  paint: 0.03,
};
const MACRO_GLSL = `uniform float macroTile, macroAmount, macroHue;
float macroHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float macroNoise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(macroHash(i), macroHash(i + vec2(1, 0)), f.x), mix(macroHash(i + vec2(0, 1)), macroHash(i + 1.0), f.x), f.y);
}`;
/** Non-repeating, low-frequency variation in millimetres on top of the tiled maps: a 3 m panel no longer shows
 * the tile period. Mean preserving, so the measured average tints do not move. */
function applyMacroVariation(face: THREE.MeshPhysicalMaterial, preset: MaterialPreset) {
  const amount = MACRO_VARIATION[preset.finish],
    hue = preset.finish === 'weathering' ? 0.1 : 0;
  face.onBeforeCompile = (shader) => {
    shader.uniforms.macroTile = { value: preset.tileMm };
    shader.uniforms.macroAmount = { value: amount };
    shader.uniforms.macroHue = { value: hue };
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n${MACRO_GLSL}`)
      .replace(
        '#include <map_fragment>',
        `#include <map_fragment>
vec2 macroMm = vMapUv * macroTile;
float macroField = macroNoise(macroMm / 170.0) * 0.5 + macroNoise(macroMm / 460.0 + 7.3) * 0.33 + macroNoise(macroMm / 1300.0 + 3.1) * 0.17;
float macroTint = macroNoise(macroMm / 640.0 + 11.7);
diffuseColor.rgb *= 1.0 + (macroField - 0.5) * macroAmount;
// Warmer and cooler areas of the patina.
diffuseColor.rgb *= 1.0 + vec3(0.5, -0.3, -0.8) * (macroTint - 0.5) * 2.0 * macroHue;`,
      )
      .replace(
        '#include <roughnessmap_fragment>',
        `#include <roughnessmap_fragment>\nroughnessFactor = clamp(roughnessFactor * (1.0 - (macroField - 0.5) * macroAmount * 0.5), 0.03, 1.0);`,
      );
  };
  face.customProgramCacheKey = () => `macro-${amount}-${hue}`;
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
    heights = new Float32Array(size * size);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const sample = surfaceSample(preset.id, x / size, y / size, appearance.grain, appearance.exposure),
        offset = (y * size + x) * 4;
      writeRgb(color, offset, sample.rgb);
      writeOrm(orm, offset, sample.roughness, sample.metalness);
      heights[y * size + x] = sample.height;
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
    normal: texture(normalBytes(heights, size), size),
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
  applyMacroVariation(face, preset);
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
