import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import {
  cortenExposure,
  materialPreset,
  ZINC_DULL,
  zincDulling,
  type CortenExposure,
  type MaterialAppearance,
  type MaterialPreset,
} from './materialAppearance.ts';
import { MILL_DIFFUSE, weatheringField } from './view3d/weathering.ts';
import {
  clamp01,
  dataTexture as texture,
  hexRgb,
  mix,
  mixRgb,
  noise,
  normalBytes,
  releasePixels,
  writeRgb,
  type Rgb,
} from './view3d/procedural.ts';

// Rust hue from fresh flash rust to the stabilised violet-brown patina (sRGB, estimated).
const RUST: readonly Rgb[] = [hexRgb('#693204'), hexRgb('#562b0f'), hexRgb('#2b0f05')];
const rustTone = (age: number) =>
  age < 0.5 ? mixRgb(RUST[0], RUST[1], age * 2) : mixRgb(RUST[1], RUST[2], (age - 0.5) * 2);
function weathering(preset: MaterialPreset, exposure: CortenExposure, u: number, v: number) {
  const { patches, mid, fine, streak, rust, age } = weatheringField(exposure, u, v);
  const mill = mixRgb(hexRgb(preset.colors[0]), hexRgb(preset.colors[1]), patches * 0.7 + fine * 0.3),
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
  const fine = noise(u, v, 119),
    dulling = preset.finish === 'zinc' ? zincDulling(exposure) : 0;
  // The brushing is a microscopic relief; its reflection comes mainly from anisotropy.
  // Large normal perturbations at this frequency cause speckled highlights when zoomed out.
  return {
    rgb: mixRgb(
      mixRgb(hexRgb(preset.colors[0]), hexRgb(preset.colors[1]), grainValue),
      hexRgb(ZINC_DULL.color),
      dulling,
    ),
    metalness: mix(preset.metalness, ZINC_DULL.metalness, dulling),
    height:
      preset.finish === 'polished'
        ? fine * 0.03
        : preset.finish === 'brushed'
          ? brushed * 0.12
          : preset.finish === 'paint'
            ? noise(u, v, 29) * 0.55 + fine * 0.45
            : macro * 0.6 + fine * 0.4,
    roughness: Math.max(
      0.03,
      Math.min(1, mix(preset.roughness, ZINC_DULL.roughness, dulling) + (grainValue - 0.5) * 0.08),
    ),
    rust: 0,
  };
}
/** Edge texture period: u runs along the cut, v through the thickness. */
export const EDGE_TILE_MM = 8;
/** `oxide`: mean colour of the face's rust, when it comes from scans, so the edges rust in the same tone. */
export function edgeSample(id: string, u: number, v: number, exposure: CortenExposure = '1y', oxide?: Rgb | null) {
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
    const tone = oxide ? (oxide.map((c) => c * 0.85) as Rgb) : rustTone(Math.min(1, stage.age + 0.1));
    rgb = mixRgb(rgb, tone.map((c) => c * (0.78 + striation * 0.18)) as Rgb, rust);
    metalness = mix(metalness, 0.02, rust);
    roughness = mix(roughness, 0.85, rust);
  }
  return { rgb, metalness, roughness: clamp01(roughness), rust };
}
// glTF ORM layout, read by three.js: G = roughness, B = metalness. R, the occlusion slot (no aoMap here), carries
// the diffuse roughness: rough oxide where the face has rusted, smoother mill scale elsewhere.
function writeOrm(bytes: Uint8Array, offset: number, roughness: number, metalness: number, diffuse = 1) {
  bytes[offset] = Math.round(diffuse * 255);
  bytes[offset + 1] = Math.round(roughness * 255);
  bytes[offset + 2] = Math.round(metalness * 255);
  bytes[offset + 3] = 255;
}
/** Diffuse roughness by finish (three r187, EON rough diffuse): powdery rust and mill scale scatter light back
 * towards the viewer instead of the Lambertian falloff; bare metals have no diffuse layer. Scaled by ORM.R. */
export const DIFFUSE_ROUGHNESS: Record<MaterialPreset['finish'], number> = {
  weathering: 1,
  raw: 0.6,
  zinc: 0.6,
  brushed: 0,
  polished: 0,
  paint: 0.6,
};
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
// Integers, so neighbouring cells agree exactly on their common corner. A sine times a large number does not: its
// rounding differs between two spellings of the same corner, which cut straight lines across the finish.
float macroHash(vec2 p) {
  uvec2 q = uvec2(ivec2(p));
  uint h = q.x * 0x9E3779B1u ^ q.y * 0x85EBCA77u;
  h = (h ^ (h >> 15)) * 0x2C1B3C6Du;
  h = (h ^ (h >> 12)) * 0x297A2D39u;
  return float((h ^ (h >> 15)) >> 8) / 16777216.0;
}
float macroNoise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(macroHash(i), macroHash(i + vec2(1, 0)), f.x), mix(macroHash(i + vec2(0, 1)), macroHash(i + 1.0), f.x), f.y);
}`;
// Tile repetition: each lookup blends two copies of the tile shifted by offsets that change over a slow noise
// (Quilez, "texture repetition", technique 3). Colour, ORM and normals share the offsets, so the
// layers stay registered. textureGrad keeps the mip level of the unshifted coordinates across offset changes.
// When noTileEnabled < 0.5 (light graphics mode), falls back to a single texture2D fetch per map.
const NO_TILE_GLSL = `uniform float noTileEnabled;
vec2 noTileA, noTileB, noTileDx, noTileDy;
float noTileBlend;
void noTileSetup(vec2 uv) {
  if (noTileEnabled < 0.5) return;
  float l = macroNoise(uv * 1.1) * 4.0, i = floor(l);
  noTileA = sin(vec2(3.0, 7.0) * i);
  noTileB = sin(vec2(3.0, 7.0) * (i + 1.0));
  noTileBlend = smoothstep(0.42, 0.58, fract(l));
  noTileDx = dFdx(uv);
  noTileDy = dFdy(uv);
}
vec4 noTile(sampler2D map, vec2 uv) {
  if (noTileEnabled < 0.5) return texture2D(map, uv);
  return mix(textureGrad(map, uv + noTileA, noTileDx, noTileDy), textureGrad(map, uv + noTileB, noTileDx, noTileDy), noTileBlend);
}`;
const noTileChunk = (chunk: string, map: string, uv: string) =>
  THREE.ShaderChunk[chunk as keyof typeof THREE.ShaderChunk].replaceAll(
    `texture2D( ${map}, ${uv} )`,
    `noTile( ${map}, ${uv} )`,
  );
const ormRoughnessChunk = () =>
  `vec4 ormSample = vec4( 1.0 );\n` +
  THREE.ShaderChunk.roughnessmap_fragment.replace(
    'vec4 texelRoughness = texture2D( roughnessMap, vRoughnessMapUv );',
    'ormSample = noTile( roughnessMap, vRoughnessMapUv );\n\tvec4 texelRoughness = ormSample;',
  );
const ormReuseChunk = (chunk: 'metalnessmap_fragment' | 'lights_physical_fragment', map: string, uv: string) =>
  THREE.ShaderChunk[chunk].replaceAll(`texture2D( ${map}, ${uv} )`, 'ormSample');
/** Non-repeating, low-frequency variation in millimetres on top of the tiled maps: a 3 m panel no longer shows
 * the tile period. Mean preserving, so the measured average tints do not move. */
function applyMacroVariation(
  face: THREE.MeshPhysicalMaterial,
  preset: MaterialPreset,
  noTileUniform: { value: number },
) {
  const amount = MACRO_VARIATION[preset.finish],
    hue = preset.finish === 'weathering' ? 0.1 : 0;
  face.onBeforeCompile = (shader) => {
    shader.uniforms.macroTile = { value: preset.tileMm };
    shader.uniforms.macroAmount = { value: amount };
    shader.uniforms.macroHue = { value: hue };
    shader.uniforms.noTileEnabled = noTileUniform;
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n${MACRO_GLSL}\n${NO_TILE_GLSL}`)
      .replace(
        '#include <map_fragment>',
        `noTileSetup(vMapUv);
${noTileChunk('map_fragment', 'map', 'vMapUv')}
vec2 macroMm = vMapUv * macroTile;
float macroField = macroNoise(macroMm / 170.0) * 0.5 + macroNoise(macroMm / 460.0 + 7.3) * 0.33 + macroNoise(macroMm / 1300.0 + 3.1) * 0.17;
float macroTint = macroNoise(macroMm / 640.0 + 11.7);
diffuseColor.rgb *= 1.0 + (macroField - 0.5) * macroAmount;
// Warmer and cooler areas of the patina.
diffuseColor.rgb *= 1.0 + vec3(0.5, -0.3, -0.8) * (macroTint - 0.5) * 2.0 * macroHue;`,
      )
      .replace(
        '#include <roughnessmap_fragment>',
        `${ormRoughnessChunk()}
roughnessFactor = clamp(roughnessFactor * (1.0 - (macroField - 0.5) * macroAmount * 0.5), 0.03, 1.0);`,
      )
      .replace(
        '#include <metalnessmap_fragment>',
        ormReuseChunk('metalnessmap_fragment', 'metalnessMap', 'vMetalnessMapUv'),
      )
      .replace('#include <normal_fragment_maps>', noTileChunk('normal_fragment_maps', 'normalMap', 'vNormalMapUv'))
      .replace(
        '#include <lights_physical_fragment>',
        ormReuseChunk('lights_physical_fragment', 'diffuseRoughnessMap', 'vDiffuseRoughnessMapUv'),
      );
  };
  // The amounts and noTileEnabled are uniforms of each material: every finish and quality mode shares one compiled program.
  face.customProgramCacheKey = () => 'macro-notile';
}
/** Width of the drawn arris, at most: the light a real cut edge catches where it meets the face. */
export const ARRIS_MM = 0.4;
/** Visual arris on the cut edges: near each face the normal turns towards it, so a coated or rusted edge no longer
 * melts into a face of the same colour. Shading only: no vertex moves and no dimension changes. It fades out once
 * thinner than a pixel. `halfThickness` 0 draws none. */
function applyArris(edge: THREE.MeshStandardMaterial, halfThickness: { value: number }) {
  edge.onBeforeCompile = (shader) => {
    shader.uniforms.halfThickness = halfThickness;
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nuniform float halfThickness;\nuniform mat3 normalMatrix;`)
      .replace(
        '#include <normal_fragment_maps>',
        `#include <normal_fragment_maps>
// The edge maps repeat every ${EDGE_TILE_MM} mm: v is the height through the thickness.
float arrisZ = vMapUv.y * ${EDGE_TILE_MM}.0, arrisWidth = min(${ARRIS_MM}, halfThickness * 0.3);
if (halfThickness > 0.0) {
  float arris = smoothstep(halfThickness - arrisWidth, halfThickness, abs(arrisZ)) * clamp(arrisWidth / max(fwidth(arrisZ), 1e-4), 0.0, 1.0);
  normal = normalize(normal + normalize(normalMatrix * vec3(0.0, 0.0, sign(arrisZ))) * arris);
}`,
      );
  };
  edge.customProgramCacheKey = () => 'arris';
}
function edgeMaps(preset: MaterialPreset, appearance: MaterialAppearance, size: number, oxide?: Rgb | null) {
  const color = new Uint8Array(size * size * 4),
    orm = new Uint8Array(color.length);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const sample = edgeSample(preset.id, x / size, y / size, appearance.exposure, oxide),
        offset = (y * size + x) * 4;
      writeRgb(color, offset, sample.rgb);
      writeOrm(orm, offset, sample.roughness, sample.metalness);
    }
  const maps = { edgeColor: texture(color, size, true), edgeOrm: texture(orm, size) };
  // Edges share the face UVs (millimetres / tileMm); their maps repeat every EDGE_TILE_MM.
  for (const map of Object.values(maps)) map.repeat.setScalar(preset.tileMm / EDGE_TILE_MM);
  return maps;
}
/** Normal strength of the scanned layers: their relief is photographed, not tuned. */
const SCAN_RELIEF = 1;
// The procedural face maps of the last finishes shown: going back to one of them recomputes nothing.
const SURFACE_CACHE_SIZE = 8;
const surfaces = new Map<string, { color: Uint8Array; orm: Uint8Array; normal: Uint8Array }>();
function proceduralSurface(preset: MaterialPreset, appearance: MaterialAppearance, size: number) {
  const key = `${preset.id}|${appearance.grain}|${appearance.exposure}|${size}`,
    cached = surfaces.get(key);
  if (cached) {
    surfaces.delete(key);
    surfaces.set(key, cached);
    return cached;
  }
  const color = new Uint8Array(size * size * 4),
    orm = new Uint8Array(color.length),
    heights = new Float32Array(size * size);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const sample = surfaceSample(preset.id, x / size, y / size, appearance.grain, appearance.exposure),
        offset = (y * size + x) * 4;
      writeRgb(color, offset, sample.rgb);
      writeOrm(
        orm,
        offset,
        sample.roughness,
        sample.metalness,
        preset.finish === 'zinc' ? zincDulling(appearance.exposure) : mix(MILL_DIFFUSE, 1, sample.rust),
      );
      heights[y * size + x] = sample.height;
    }
  const surface = { color, orm, normal: normalBytes(heights, size) };
  surfaces.set(key, surface);
  if (surfaces.size > SURFACE_CACHE_SIZE) surfaces.delete(surfaces.keys().next().value!);
  return surface;
}
export function createMetalMaterials(
  appearance: MaterialAppearance,
  clipPlane: THREE.Plane,
  maxAnisotropy = 1,
  size = 256,
  /** Called once the photographic maps replace the procedural ones, to draw them. */
  onScans?: () => void,
  noTile = true,
) {
  if (!Number.isInteger(size) || size < 8 || size > 512) throw Error('Résolution de texture invalide.');
  const preset = materialPreset(appearance.preset),
    surface = proceduralSurface(preset, appearance, size);
  const edgeSize = Math.min(64, size);
  const maps = {
    color: texture(surface.color, size, true),
    orm: texture(surface.orm, size),
    normal: texture(surface.normal, size),
    ...edgeMaps(preset, appearance, edgeSize),
  };
  for (const map of Object.values(maps)) map.anisotropy = Math.min(4, maxAnisotropy);
  const face = new THREE.MeshPhysicalMaterial({
    color: '#ffffff',
    map: maps.color,
    roughness: 1,
    roughnessMap: maps.orm,
    metalness: 1,
    metalnessMap: maps.orm,
    normalMap: maps.normal,
    normalScale: new THREE.Vector2(preset.relief, preset.relief),
    diffuseRoughness: DIFFUSE_ROUGHNESS[preset.finish],
    diffuseRoughnessMap: maps.orm,
    anisotropy: preset.anisotropy,
    anisotropyRotation: appearance.grain === 'vertical' ? Math.PI / 2 : 0,
    side: THREE.DoubleSide,
    clippingPlanes: [clipPlane],
  });
  const noTileUniform = { value: noTile ? 1 : 0 };
  applyMacroVariation(face, preset, noTileUniform);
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
  const arris = { value: 0 };
  applyArris(edge, arris);
  let disposed = false,
    photographs: THREE.DataTexture[] = [];
  // The procedural maps draw at once, and stay when the scans cannot load (tests, missing files). The scan
  // code loads on demand: the bending view and the first frame do not wait for it.
  const scanned: Promise<boolean> =
    typeof document !== 'undefined'
      ? import('./view3d/scanComposer.ts')
          .then(async ({ composeScannedAsync }) => {
            const out = await composeScannedAsync(appearance, () => disposed);
            if (!out || disposed) return false;
            const edges = edgeMaps(preset, appearance, edgeSize, out.oxideRgb),
              next = {
                color: texture(out.color, out.size, true),
                orm: texture(out.orm, out.size),
                normal: texture(out.normal, out.size),
                ...edges,
              };
            photographs = [next.color, next.orm, next.normal];
            for (const map of photographs) {
              map.anisotropy = Math.min(8, maxAnisotropy);
              // Composed for this finish alone, unlike the procedural maps, which stay in their cache.
              map.onUpdate = () => releasePixels(map);
            }
            for (const map of [next.edgeColor, next.edgeOrm]) map.anisotropy = Math.min(4, maxAnisotropy);
            Object.values(maps).forEach((map) => map.dispose());
            Object.assign(maps, next);
            face.map = maps.color;
            face.roughnessMap = face.metalnessMap = face.diffuseRoughnessMap = maps.orm;
            face.normalMap = maps.normal;
            face.normalScale.setScalar(SCAN_RELIEF);
            edge.map = maps.edgeColor;
            edge.roughnessMap = edge.metalnessMap = maps.edgeOrm;
            onScans?.();
            return true;
          })
          .catch((error) => {
            console.warn('Textures photographiques indisponibles, rendu calculé conservé.', error);
            return false;
          })
      : Promise.resolve(false);
  return {
    face,
    edge,
    maps,
    tileMm: preset.tileMm,
    /** Half the plate's thickness in millimetres, which places the visual arris. */
    arris,
    /** Resolves true once the photographic maps are shown. */
    scanned,
    setNoTile: (enabled: boolean) => {
      noTileUniform.value = enabled ? 1 : 0;
    },
    dispose: () => {
      disposed = true;
      face.dispose();
      edge.dispose();
      Object.values(maps).forEach((map) => map.dispose());
      photographs.forEach(releasePixels);
    },
  };
}
export function physicalUVs(geometry: THREE.BufferGeometry, tileMm: number): THREE.BufferGeometry {
  if (!Number.isFinite(tileMm) || tileMm <= 0) throw Error('Échelle de texture invalide.');
  const position = geometry.getAttribute('physical') ?? geometry.getAttribute('position'),
    normal = geometry.getAttribute('normal');
  // Rewritten in place when the tile changes: three frees an attribute's GPU buffer only with its geometry, so a
  // replaced attribute would stay on the graphics card.
  const attribute = (name: string, size: number) => {
    const existing = geometry.getAttribute(name);
    if (existing instanceof THREE.BufferAttribute && existing.array.length === position.count * size) {
      existing.needsUpdate = true;
      return existing.array;
    }
    const array = new Float32Array(position.count * size);
    geometry.setAttribute(name, new THREE.BufferAttribute(array, size));
    return array;
  };
  const uv = attribute('uv', 2),
    tangents = attribute('tangent', 4);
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
  return geometry;
}
/** The studio's reflected environment: a computed room at once, then the photographed softbox studio. Photographed
 * places restore `scene.userData.studioEnvironment` when they leave, whichever of the two it is by then. */
export function createStudioEnvironment(renderer: THREE.WebGLRenderer, scene: THREE.Scene, onChange?: () => void) {
  const room = new RoomEnvironment(),
    generator = new THREE.PMREMGenerator(renderer),
    target = generator.fromScene(room, 0.04);
  scene.environment = target.texture;
  scene.environmentIntensity = 0.8;
  scene.userData.studioEnvironment = target.texture;
  room.dispose();
  generator.dispose();
  let disposed = false;
  if (typeof document !== 'undefined')
    import('./view3d/environments.ts')
      .then(({ hdrEnvironment }) => hdrEnvironment(renderer, 'studio'))
      .then((studio) => {
        if (disposed) return;
        if (scene.environment === target.texture) scene.environment = studio.texture;
        scene.userData.studioEnvironment = studio.texture;
        onChange?.();
      })
      .catch((error) => console.warn('Environnement photographique indisponible, studio calculé conservé.', error));
  return () => {
    disposed = true;
    scene.environment = null;
    delete scene.userData.studioEnvironment;
    target.dispose();
  };
}
