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
  coveGeometry,
  createSky,
  GARDEN_HAZE,
  gardenTextures,
  lawnVariation,
  shrubGeometry,
  skyEnvironment,
  STUDIO_KEY_DIRECTION,
  SUN_DIRECTION,
} from './view3d/scenery.ts';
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
/** Illustrative set around the plate, outside the physics: a photographic paper sweep in the studio, a lawn with
 * a gravel bed, shrubs and a sky in the garden. With a renderer, the garden sky also becomes the reflected
 * environment. The scene's lights are tuned for the set and restored on dispose. */
export function createPresentation(
  scene: THREE.Scene,
  width: number,
  height: number,
  thickness: number,
  garden: boolean,
  renderer?: THREE.WebGLRenderer,
) {
  const span = Math.max(width, height, 1),
    floor = -height / 2 - 0.1,
    group = new THREE.Group(),
    undo: (() => void)[] = [];
  group.userData.role = 'presentation';
  // The garden's sky dome, whose glow follows the sun.
  let sky: THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial> | undefined;
  const receive = (mesh: THREE.Mesh) => {
    mesh.receiveShadow = true;
    group.add(mesh);
    return mesh;
  };
  const sun = scene.children.find((item) => item instanceof THREE.DirectionalLight) as
      THREE.DirectionalLight | undefined,
    hemi = scene.children.find((item) => item instanceof THREE.HemisphereLight) as THREE.HemisphereLight | undefined;
  const tune = <T extends object>(target: T | undefined, values: Partial<T>) => {
    if (!target) return;
    const saved = Object.fromEntries(Object.keys(values).map((key) => [key, (target as any)[key]]));
    Object.assign(target, values);
    undo.push(() => Object.assign(target, saved));
  };
  const color = (target: THREE.Color | undefined, value: string) => {
    if (!target) return;
    const saved = target.clone();
    target.set(value);
    undo.push(() => target.copy(saved));
  };
  if (sun && sun.shadow.mapSize.x < 2048) {
    // Soft, detailed contact shadows; the map is reallocated at the new size.
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.map?.dispose();
    sun.shadow.map = null;
  }
  tune(sun?.shadow, { radius: garden ? 2 : 5 });
  // Plate3D places the key light along this direction at the scale of the framed scene.
  if (sun) sun.userData.direction = garden ? SUN_DIRECTION : STUDIO_KEY_DIRECTION;
  tune(scene, { fog: garden ? new THREE.Fog(GARDEN_HAZE, span * 4, span * 16) : null });
  if (garden) {
    const textures = gardenTextures(renderer?.capabilities.getMaxAnisotropy());
    undo.push(textures.dispose);
    color(sun?.color, '#fff0d8');
    tune(sun, { intensity: 4.5 });
    color(hemi?.color, '#b8cfe6');
    color(hemi?.groundColor, '#5e6b45');
    tune(hemi, { intensity: 0.7 });
    sky = createSky(span * 10);
    group.add(sky);
    // Metal reflects the sky above and the lawn below, not the studio room.
    if (renderer) {
      tune(scene, { environment: skyEnvironment(renderer, sky), environmentIntensity: 1.4 });
      // Daylight is brighter than the studio; the sky itself is not tone mapped and keeps its colour.
      tune(renderer, { toneMappingExposure: 1.2 });
    }
    const size = span * 44,
      lawn = receive(
        new THREE.Mesh(
          lawnVariation(new THREE.PlaneGeometry(size, size, 64, 64), size),
          new THREE.MeshStandardMaterial({
            map: textures.lawn.map,
            normalMap: textures.lawn.normalMap,
            normalScale: new THREE.Vector2(0.7, 0.7),
            vertexColors: true,
            roughness: 0.95,
          }),
        ),
      );
    for (const map of [textures.lawn.map, textures.lawn.normalMap]) map.repeat.setScalar(size / 300);
    lawn.rotation.x = -Math.PI / 2;
    lawn.position.y = floor;
    // Gravel bed under the panel, laid on the lawn.
    const bed = { width: width + span * 0.8, depth: span * 0.8 },
      gravel = receive(
        new THREE.Mesh(
          new THREE.PlaneGeometry(bed.width, bed.depth),
          new THREE.MeshStandardMaterial({
            map: textures.gravel.map,
            normalMap: textures.gravel.normalMap,
            roughness: 0.9,
            polygonOffset: true,
            polygonOffsetFactor: -1,
            polygonOffsetUnits: -4,
          }),
        ),
      );
    for (const map of [textures.gravel.map, textures.gravel.normalMap])
      map.repeat.set(bed.width / 160, bed.depth / 160);
    gravel.rotation.x = -Math.PI / 2;
    gravel.position.y = floor;
    for (let i = 0; i < 7; i++) {
      const shrub = receive(
        new THREE.Mesh(
          shrubGeometry(i + 1),
          new THREE.MeshStandardMaterial({
            color: i % 2 ? '#d8e2cf' : '#ffffff',
            map: textures.foliage.map,
            normalMap: textures.foliage.normalMap,
            roughness: 0.85,
          }),
        ),
      );
      shrub.scale.set(span * 0.22, span * (0.22 + (i % 3) * 0.035), span * 0.13);
      shrub.position.set((i - 3) * span * 0.28, floor + shrub.scale.y * 0.55, -span * 0.5);
      shrub.castShadow = true;
    }
    // Scale references at panel size only: next to a small part they would fill the view.
    if (span >= HUMAN_SCALE_FROM_MM) {
      const add = (geometry: THREE.BufferGeometry, material: THREE.Material, x: number, y: number, z = 0) => {
        const mesh = receive(new THREE.Mesh(geometry, material));
        mesh.position.set(x, y, z);
        mesh.castShadow = true;
        mesh.userData.role = 'scale-reference';
        return mesh;
      };
      // Two illustrative square posts against the side edges, painted steel; no fixing is drawn or implied.
      for (const side of [-1, 1])
        add(
          new THREE.BoxGeometry(POST_MM, height, POST_MM),
          new THREE.MeshStandardMaterial({ color: '#3b3d3e', metalness: 0.45, roughness: 0.5 }),
          side * (width / 2 + POST_MM / 2),
          0,
          -thickness / 2 - POST_MM / 2,
        );
      // A 1.75 m standing figure on the left, feet on the ground, set back: the 3/4 camera looks from the right.
      // A plain stone-like mannequin: a scale cue, not a portrait.
      const x = -(width / 2 + POST_MM + FIGURE_GAP_MM),
        z = FIGURE_Z_MM,
        figure = () => new THREE.MeshStandardMaterial({ color: '#8f8a82', roughness: 0.8 });
      for (const leg of [-1, 1]) add(new THREE.CapsuleGeometry(65, 760, 4, 12), figure(), x + leg * 85, floor + 445, z);
      for (const arm of [-1, 1])
        add(new THREE.CapsuleGeometry(45, 560, 4, 12), figure(), x + arm * 245, floor + 1130, z);
      add(new THREE.CapsuleGeometry(150, 400, 4, 16), figure(), x, floor + 1180, z).scale.set(1.15, 1, 0.65);
      add(new THREE.SphereGeometry(105, 20, 14), figure(), x, floor + HUMAN_HEIGHT_MM - 105, z);
    }
  } else {
    // Paper sweep: the plate stands on the floor and its shadow runs up the cove behind it.
    const back = Math.max(thickness * 3, span * 0.45),
      cove = receive(
        new THREE.Mesh(
          coveGeometry(span * 12, span * 6, back, span * 0.5, span * 6),
          new THREE.MeshStandardMaterial({ color: '#e6e5e2', roughness: 0.92 }),
        ),
      );
    cove.position.y = floor;
    // Rim light from behind: draws the cut edges and the holes' walls against the paper.
    const rim = new THREE.DirectionalLight('#ffffff', 0.8);
    rim.position.set(span * 1.6, span * 2, -span * 3);
    group.add(rim);
    undo.push(() => rim.dispose());
  }
  scene.add(group);
  return {
    group,
    sky,
    dispose: () => {
      scene.remove(group);
      group.traverse((item) => {
        if (item instanceof THREE.Mesh) {
          item.geometry.dispose();
          const materials = Array.isArray(item.material) ? item.material : [item.material];
          materials.forEach((m) => m.dispose());
        }
      });
      undo.reverse().forEach((step) => step());
    },
  };
}
