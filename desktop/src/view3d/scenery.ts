import * as THREE from 'three';
import { cells, clamp01, hexRgb, mix, mixRgb, noise, smoothstep, surfaceMaps, type Rgb } from './procedural.ts';

// Procedural set dressing: no downloaded assets. Everything here is illustrative and outside the physics.

/** Horizon haze, shared by the sky, the fog and the far lawn so that the ground melts into the sky. */
export const GARDEN_HAZE = '#d9e3e6';
/** Directions towards the key light. From the left while the 3/4 camera looks from the right, so the cast
 * shadow falls beside the plate, in view, and grazing light shows the surface relief. */
export const SUN_DIRECTION = new THREE.Vector3(-0.8, 1.3, 0.9).normalize();
export const STUDIO_KEY_DIRECTION = new THREE.Vector3(-1, 1.2, 1.1).normalize();
/** Twelve degrees off the face: relief and cut edges stand out, and light still crosses the openings. */
export const RAKING_KEY_DIRECTION = new THREE.Vector3(-1, 0.75, 0.28).normalize();

/** Sky dome that follows the camera: zenith blue, pale horizon, glow around the sun. */
export function createSky(radius: number) {
  const material = new THREE.ShaderMaterial({
    uniforms: {
      zenith: { value: new THREE.Color('#79a6d6') },
      horizon: { value: new THREE.Color(GARDEN_HAZE) },
      sun: { value: SUN_DIRECTION.clone() },
    },
    vertexShader: `varying vec3 vDirection;
void main() {
  vec4 world = modelMatrix * vec4(position, 1.0);
  vDirection = world.xyz - cameraPosition;
  gl_Position = projectionMatrix * viewMatrix * world;
  gl_Position.z = gl_Position.w;
}`,
    fragmentShader: `uniform vec3 zenith, horizon, sun;
varying vec3 vDirection;
void main() {
  vec3 d = normalize(vDirection);
  float up = max(d.y, 0.0);
  vec3 sky = mix(horizon, zenith, pow(up, 0.55));
  float glow = max(dot(d, sun), 0.0);
  sky += vec3(1.0, 0.93, 0.8) * (pow(glow, 8.0) * 0.25 + pow(glow, 400.0) * 1.5);
  gl_FragColor = vec4(sky, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`,
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    // Fog is blended after tone mapping: an untoned sky meets the fogged lawn without a visible edge.
    toneMapped: false,
  });
  const sky = new THREE.Mesh(new THREE.SphereGeometry(radius, 32, 16), material);
  sky.renderOrder = -1;
  sky.frustumCulled = false;
  sky.onBeforeRender = (_renderer, _scene, camera) => {
    sky.position.copy(camera.position);
    sky.updateMatrixWorld();
  };
  return sky;
}

/** Photographic paper sweep: floor under the plate, a cove behind it, then a wall. Faces +Z and +Y. Its outer
 * edges fade out (vertex alpha), so no paper edge cuts the background when the camera looks along the plate. */
export function coveGeometry(width: number, front: number, back: number, radius: number, wall: number) {
  // z, y, then the normal's angle from the vertical: exact normals, as averaged ones band the flat parts.
  const profile: [number, number, number][] = [
    [front, 0, 0],
    [front * 0.5, 0, 0],
  ];
  for (let i = 0; i <= 24; i++) {
    const a = (i / 24) * (Math.PI / 2);
    profile.push([-back - Math.sin(a) * radius, radius - Math.cos(a) * radius, a]);
  }
  profile.push([-back - radius, wall * 0.6, Math.PI / 2], [-back - radius, wall, Math.PI / 2]);
  const columns = [-0.5, -0.4, 0.4, 0.5],
    positions: number[] = [],
    normals: number[] = [],
    colors: number[] = [],
    index: number[] = [];
  profile.forEach(([z, y, angle], row) =>
    columns.forEach((x, column) => {
      positions.push(x * width, y, z);
      normals.push(0, Math.cos(angle), Math.sin(angle));
      const outer = row === 0 || row === profile.length - 1 || column === 0 || column === columns.length - 1;
      colors.push(1, 1, 1, outer ? 0 : 1);
    }),
  );
  for (let row = 0; row < profile.length - 1; row++)
    for (let column = 0; column < columns.length - 1; column++) {
      const a = row * columns.length + column,
        b = a + columns.length;
      index.push(a, a + 1, b, a + 1, b + 1, b);
    }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 4));
  geometry.setIndex(index);
  return geometry;
}

const LAWN: readonly Rgb[] = [hexRgb('#3f5a26'), hexRgb('#5f7d34'), hexRgb('#8f9a52')];
/** Lawn seen from standing height: dense blades, darker gaps, a few dry tips. Period 300 mm. */
export function lawnSample(u: number, v: number) {
  const blades = noise(u, v, 96, 40) * 0.55 + noise(u, v, 160) * 0.45,
    clumps = noise(u, v, 9) * 0.6 + noise(u, v, 23) * 0.4,
    dry = smoothstep(0.72, 0.9, noise(u, v, 51, 30));
  const green = mixRgb(LAWN[0], LAWN[1], clamp01(blades * 0.8 + clumps * 0.4 - 0.1));
  return { rgb: mixRgb(green, LAWN[2], dry * 0.7), height: blades * 0.8 + clumps * 0.2 };
}
const PEBBLES: readonly Rgb[] = [hexRgb('#b8ad9b'), hexRgb('#9d9282'), hexRgb('#c9bfad'), hexRgb('#8a8174')];
/** Washed gravel, 8 to 20 mm stones with dark gaps between them. Period 160 mm. */
export function gravelSample(u: number, v: number) {
  const { d1, d2, id } = cells(u, v, 14),
    stone = PEBBLES[Math.floor(id * PEBBLES.length) % PEBBLES.length],
    dome = clamp01(1 - d1 * 1.6),
    gap = smoothstep(0, 0.12, d2 - d1),
    speck = 0.9 + noise(u, v, 128) * 0.2;
  return { rgb: stone.map((c) => c * speck * mix(0.55, 1, gap) * (0.85 + dome * 0.2)) as Rgb, height: dome * gap };
}
/** Clipped evergreen foliage: small leaves, shadowed gaps. Period: one turn of the shrub. */
export function foliageSample(u: number, v: number) {
  const { d1, d2, id } = cells(u, v, 40),
    leaf = smoothstep(0, 0.18, d2 - d1),
    shade = 0.55 + id * 0.45;
  return {
    rgb: mixRgb([0.08, 0.12, 0.05], mixRgb(hexRgb('#2f4a22'), hexRgb('#5c7a3a'), id), leaf * shade) as Rgb,
    height: leaf * (1 - d1),
  };
}

/** Lumpy, roughly spherical shrub of radius 1 with spherical UVs. */
export function shrubGeometry(seed: number) {
  const geometry = new THREE.SphereGeometry(1, 48, 32),
    position = geometry.getAttribute('position'),
    p = new THREE.Vector3();
  const lobes = Array.from({ length: 7 }, (_, i) =>
    new THREE.Vector3(Math.sin(seed * 7.1 + i * 2.3), Math.cos(seed * 3.7 + i * 1.7), Math.sin(seed + i * 4.1))
      .normalize()
      .multiplyScalar(2.5 + i * 0.6),
  );
  for (let i = 0; i < position.count; i++) {
    p.fromBufferAttribute(position, i);
    let r = 1;
    lobes.forEach((k, j) => (r += Math.sin(p.dot(k) + seed * 5 + j) * 0.06));
    // Flat underside where the shrub meets the ground.
    p.multiplyScalar(r);
    if (p.y < -0.55) p.y = -0.55 + (p.y + 0.55) * 0.2;
    position.setXYZ(i, p.x, p.y, p.z);
  }
  geometry.computeVertexNormals();
  return geometry;
}

let gardenSources: Record<'lawn' | 'gravel' | 'foliage', ReturnType<typeof surfaceMaps>> | undefined;
/** Procedural garden textures. The pixels are computed once per session; each call returns clones that share them
 * (and their GPU upload) with their own repeat, released together. */
export function gardenTextures(maxAnisotropy = 1) {
  gardenSources ??= {
    lawn: surfaceMaps(256, lawnSample, 1.5),
    gravel: surfaceMaps(256, gravelSample, 3),
    foliage: surfaceMaps(128, foliageSample, 3),
  };
  const all: THREE.Texture[] = [],
    copy = (set: ReturnType<typeof surfaceMaps>) => {
      const maps = { map: set.map.clone(), normalMap: set.normalMap.clone() };
      for (const map of Object.values(maps)) {
        map.anisotropy = Math.min(8, maxAnisotropy);
        all.push(map);
      }
      return maps;
    };
  const textures = {
    lawn: copy(gardenSources.lawn),
    gravel: copy(gardenSources.gravel),
    foliage: copy(gardenSources.foliage),
  };
  textures.foliage.map.repeat.set(4, 2);
  textures.foliage.normalMap.repeat.set(4, 2);
  return { ...textures, dispose: () => all.forEach((map) => map.dispose()) };
}

const skyEnvironments = new WeakMap<THREE.WebGLRenderer, THREE.WebGLRenderTarget>();
/** Prefiltered environment of the garden sky over a sunlit lawn tone, once per renderer. It lives as long as the
 * renderer's context, which Plate3D loses on purpose when it closes. */
export function skyEnvironment(renderer: THREE.WebGLRenderer, sky: THREE.Mesh) {
  let target = skyEnvironments.get(renderer);
  if (!target) {
    const generator = new THREE.PMREMGenerator(renderer),
      world = new THREE.Scene(),
      ground = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshBasicMaterial({ color: '#7a8a52' }));
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -2;
    world.add(new THREE.Mesh(sky.geometry, sky.material), ground);
    target = generator.fromScene(world, 0.02);
    ground.geometry.dispose();
    ground.material.dispose();
    generator.dispose();
    skyEnvironments.set(renderer, target);
  }
  return target.texture;
}

/** Large-scale lawn colour drift as vertex colours: no 300 mm period visible from a distance. */
export function lawnVariation(geometry: THREE.BufferGeometry, size: number) {
  const position = geometry.getAttribute('position'),
    colors = new Float32Array(position.count * 3);
  for (let i = 0; i < position.count; i++) {
    const u = position.getX(i) / size + 0.5,
      v = position.getY(i) / size + 0.5,
      f = noise(u, v, 40) * 0.6 + noise(u, v, 11) * 0.4;
    colors.set([0.82 + f * 0.3, 0.84 + f * 0.26, 0.8 + f * 0.24], i * 3);
  }
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return geometry;
}
