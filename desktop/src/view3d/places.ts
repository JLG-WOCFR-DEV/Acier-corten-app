import * as THREE from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { readMaterialAsset } from '../services/materialAssets.ts';
import type { Place } from '../situation.ts';
import { releasePixels } from './procedural.ts';

// Photographed places (public/materials/SOURCES.md, scripts/build_site_assets.py): a 360° picture laid on the ground and
// around the panel, and the light measured in that same picture. Decor: none of it describes the user's site.

type Sun = {
  direction: THREE.Vector3;
  /** Irradiance facing the sun, in the units of the place's lighting. */
  intensity: number;
  color: THREE.Color;
};
export type PlaceSetting = {
  /** Degrees of the panorama behind the panel for someone looking at its front face. */
  heading: number;
  /** How far the surroundings stand (mm): where the picture leaves the ground. */
  radius: number;
  exposure: number;
  sun: Sun;
  /** Blur of its shadow, in texels of the shadow map. */
  softness: number;
  /** Share of the ground's light left where the sun is hidden. */
  shaded: number;
};
/** The photographer's camera stood on a tripod at about this height. */
export const CAPTURE_MM = 1600;
/** Values printed by the build script, with the framing chosen here. */
const place = (
  heading: number,
  radius: number,
  exposure: number,
  shaded: number,
  sun: { azimuth: number; elevation: number; intensity: number; color: [number, number, number] },
  softness = 2,
): PlaceSetting => ({
  heading,
  radius,
  exposure,
  shaded,
  softness,
  sun: {
    direction: placeDirection(sun.azimuth - heading, sun.elevation),
    intensity: sun.intensity,
    color: new THREE.Color(...sun.color),
  },
});
/** Scene direction of a point of the panorama, `offset` degrees right of what stands behind the panel (−Z). */
function placeDirection(offset: number, elevation: number) {
  const turn = THREE.MathUtils.degToRad(offset - 90),
    up = THREE.MathUtils.degToRad(elevation);
  return new THREE.Vector3(Math.cos(turn) * Math.cos(up), Math.sin(up), Math.sin(turn) * Math.cos(up));
}
export const PLACES: Record<Place, PlaceSetting> = {
  garden: place(75, 15_000, 2.1, 0.092, {
    azimuth: 216,
    elevation: 64.2,
    intensity: 4.95,
    color: [0.92, 0.936, 1],
  }),
  // Overcast: no sun, but the sky overhead leaves a soft shade under whatever stands there.
  terrace: place(265, 16_000, 2.0, 0.28, { azimuth: 140, elevation: 78, intensity: 0.4, color: [1, 1, 1] }, 9),
  courtyard: place(270, 20_000, 2.4, 0.258, {
    azimuth: 215.9,
    elevation: 58.7,
    intensity: 4.7,
    color: [1, 0.979, 0.863],
  }),
};

export type LoadedPlace = { picture: THREE.Texture; environment: THREE.Texture };
type Entry = { id: Place; ready?: LoadedPlace; loading: Promise<LoadedPlace>; dropped: boolean };
// One place per renderer: its picture takes 130 MB on the graphics card.
const shown = new WeakMap<THREE.WebGLRenderer, Entry>();

async function load(renderer: THREE.WebGLRenderer, id: Place): Promise<LoadedPlace> {
  const [bytes, light] = await Promise.all([
    readMaterialAsset(`place-${id}.webp`),
    readMaterialAsset(`place-${id}.hdr`),
  ]);
  const limit = Math.min(renderer.capabilities.maxTextureSize, 8192),
    options: ImageBitmapOptions = { colorSpaceConversion: 'none', premultiplyAlpha: 'none' },
    bitmap = await createImageBitmap(
      new Blob([bytes], { type: 'image/webp' }),
      limit < 8192 ? { ...options, resizeWidth: limit, resizeHeight: limit / 2, resizeQuality: 'high' } : options,
    );
  const picture = new THREE.Texture(bitmap);
  picture.colorSpace = THREE.SRGBColorSpace;
  picture.flipY = false;
  picture.wrapS = THREE.RepeatWrapping;
  // Shown at about its own resolution: mipmaps would only blur it, and mark the seam of the panorama.
  picture.generateMipmaps = false;
  picture.minFilter = THREE.LinearFilter;
  picture.onUpdate = () => bitmap.close();
  picture.needsUpdate = true;
  const hdr = new HDRLoader().setDataType(THREE.FloatType).createDataTexture(light);
  hdr.mapping = THREE.EquirectangularReflectionMapping;
  hdr.needsUpdate = true;
  const generator = new THREE.PMREMGenerator(renderer),
    target = generator.fromEquirectangular(hdr);
  generator.dispose();
  hdr.dispose();
  releasePixels(hdr);
  target.texture.addEventListener('dispose', () => target.dispose());
  // The canvas would wait for this on its first frame otherwise, in the middle of a gesture.
  renderer.initTexture(picture);
  return { picture, environment: target.texture };
}
const release = ({ picture, environment }: LoadedPlace) => {
  picture.dispose();
  environment.dispose();
};
/** The place, at once when it is already there. The previous one is released when another is asked for. */
export function photographedPlace(renderer: THREE.WebGLRenderer, id: Place): Entry {
  const current = shown.get(renderer);
  if (current?.id === id) return current;
  if (current) {
    current.dropped = true;
    if (current.ready) release(current.ready);
  }
  const entry: Entry = { id, dropped: false, loading: load(renderer, id) };
  shown.set(renderer, entry);
  entry.loading.then(
    (ready) => {
      if (entry.dropped) release(ready);
      else entry.ready = ready;
    },
    () => {
      if (shown.get(renderer) === entry) shown.delete(renderer);
    },
  );
  return entry;
}

/** The picture projected from where it was taken: flat ground up to `radius`, then a dome. */
export function placeDome(picture: THREE.Texture, heading: number) {
  const profile: THREE.Vector2[] = [];
  // Unit radius: scaled with the place. The ground is one capture height below the centre whatever the scale.
  for (let i = 0; i <= 12; i++) profile.push(new THREE.Vector2(i / 12, -1));
  for (let i = 1; i <= 40; i++) {
    const angle = (i / 40) * (Math.PI / 2);
    profile.push(new THREE.Vector2(Math.cos(angle), Math.sin(angle)));
  }
  const material = new THREE.ShaderMaterial({
    uniforms: {
      picture: { value: picture },
      heading: { value: heading / 360 },
      radius: { value: 1 },
      eye: { value: CAPTURE_MM },
      // The hour asked for, on a picture taken in full daylight.
      tint: { value: new THREE.Color(1, 1, 1) },
    },
    vertexShader: `uniform float radius, eye;
varying vec3 seen;
void main() {
  // Below the horizon the profile is the ground plane, above it the dome.
  seen = vec3(position.x * radius, position.y < 0.0 ? -eye : position.y * radius, position.z * radius);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(seen, 1.0);
}`,
    fragmentShader: `uniform sampler2D picture;
uniform float heading;
uniform vec3 tint;
varying vec3 seen;
void main() {
  vec3 ray = normalize(seen);
  vec2 at = vec2(atan(ray.z, ray.x) / 6.28318531 + 0.25 + heading, 0.5 - asin(clamp(ray.y, -1.0, 1.0)) / 3.14159265);
  gl_FragColor = vec4(texture2D(picture, at).rgb * tint, 1.0);
  #include <colorspace_fragment>
}`,
    // Seen from inside only: from under the ground, the panel stays in view.
    side: THREE.BackSide,
    // Drawn first and behind everything: what lies on the ground needs no gap above it.
    depthWrite: false,
    toneMapped: false,
    fog: false,
  });
  const dome = new THREE.Mesh(new THREE.LatheGeometry(profile, 128), material);
  dome.frustumCulled = false;
  dome.renderOrder = -2;
  dome.userData.role = 'place';
  return dome;
}

/** Light a wall takes from the ground at its foot: the share of the sky it hides from each point (view factor of an
 * upright rectangle), drawn as a darkening of the picture. */
export function groundShade(width: number, height: number, bottom: number, solidity: number, strength: number) {
  const reach = Math.max(width, height) * 2,
    shade = new THREE.Mesh(
      new THREE.PlaneGeometry(width + 2 * reach, 2 * reach),
      new THREE.ShaderMaterial({
        uniforms: {
          size: { value: new THREE.Vector3(width / 2, bottom, bottom + height) },
          amount: { value: solidity * strength },
          reach: { value: reach },
        },
        vertexShader: `varying vec2 at;
void main() {
  at = position.xy;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`,
        fragmentShader: `uniform vec3 size;
uniform float amount, reach;
varying vec2 at;
// Rectangle standing at distance d, from the point's own abscissa to w, up to h.
float part(float d, float w, float h) {
  float slant = sqrt(d * d + h * h);
  return (atan(w, d) - d / slant * atan(w, slant)) / 6.28318531;
}
float wall(float d, float h) {
  return part(d, size.x - at.x, h) + part(d, size.x + at.x, h);
}
void main() {
  float d = max(abs(at.y), 1.0),
    hidden = max(wall(d, size.z) - wall(d, size.y), 0.0) * amount,
    fade = 1.0 - smoothstep(0.5, 1.0, max(abs(at.y), abs(at.x) - size.x) / reach);
  // The canvas blends encoded colours.
  gl_FragColor = vec4(0.0, 0.0, 0.0, (1.0 - pow(1.0 - hidden, 1.0 / 2.2)) * fade);
}`,
        transparent: true,
        depthWrite: false,
        fog: false,
      }),
    );
  shade.rotation.x = -Math.PI / 2;
  shade.renderOrder = -1;
  shade.userData.role = 'shade';
  return shade;
}

/** Soft darkness where a figure and its furniture meet the ground: ellipses `[x, z, half width, half depth, strength]`. */
export function contactShade(spots: readonly (readonly [number, number, number, number, number])[]) {
  const group = new THREE.Group();
  for (const [x, z, across, along, strength] of spots) {
    const spot = new THREE.Mesh(
      new THREE.PlaneGeometry(2, 2),
      new THREE.ShaderMaterial({
        uniforms: { strength: { value: strength } },
        vertexShader: `varying vec2 at;
void main() {
  at = position.xy;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`,
        fragmentShader: `uniform float strength;
varying vec2 at;
void main() {
  float near = max(1.0 - dot(at, at), 0.0);
  gl_FragColor = vec4(0.0, 0.0, 0.0, strength * near * near);
}`,
        transparent: true,
        depthWrite: false,
        fog: false,
      }),
    );
    spot.rotation.x = -Math.PI / 2;
    spot.scale.set(across, along, 1);
    spot.position.set(x, 0, z);
    spot.renderOrder = -1;
    group.add(spot);
  }
  group.userData.role = 'shade';
  return group;
}
