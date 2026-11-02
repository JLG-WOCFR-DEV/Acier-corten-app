import * as THREE from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { readMaterialAsset } from '../services/materialAssets.ts';

/** Photographed CC0 environments (public/materials/SOURCES.md): a softbox studio and an overcast field. */
export type EnvironmentName = 'studio' | 'overcast';
// Mean luminance each environment is scaled to, so swapping it in keeps the exposure the procedural
// environment it replaces was tuned for.
export const ENVIRONMENT_MEAN: Record<EnvironmentName, number> = { studio: 0.8, overcast: 0.45 };
const environments = new WeakMap<THREE.WebGLRenderer, Map<EnvironmentName, Promise<THREE.WebGLRenderTarget>>>();
/** Scales linear RGBA pixels in place to a mean luminance; returns the factor. */
export function normaliseLuminance(data: Float32Array, mean: number) {
  let sum = 0;
  for (let i = 0; i < data.length; i += 4) sum += data[i] * 0.2126 + data[i + 1] * 0.7152 + data[i + 2] * 0.0722;
  const factor = sum > 0 ? mean / (sum / (data.length / 4)) : 1;
  for (let i = 0; i < data.length; i++) if (i % 4 !== 3) data[i] *= factor;
  return factor;
}
/** Prefiltered once per renderer; it lives as long as the renderer's context, like the garden sky. */
export function hdrEnvironment(renderer: THREE.WebGLRenderer, name: EnvironmentName) {
  let byName = environments.get(renderer);
  if (!byName) environments.set(renderer, (byName = new Map()));
  let target = byName.get(name);
  if (!target) {
    target = readMaterialAsset(`${name}.hdr`)
      .then((file) => {
        const parsed = new HDRLoader().setDataType(THREE.FloatType).parse(file) as {
          data: Float32Array;
          width: number;
          height: number;
        };
        const hdr = new THREE.DataTexture(parsed.data, parsed.width, parsed.height, THREE.RGBAFormat, THREE.FloatType);
        hdr.colorSpace = THREE.LinearSRGBColorSpace;
        hdr.flipY = true;
        return hdr;
      })
      .then((hdr) => {
        normaliseLuminance(hdr.image.data as Float32Array, ENVIRONMENT_MEAN[name]);
        hdr.mapping = THREE.EquirectangularReflectionMapping;
        hdr.needsUpdate = true;
        const generator = new THREE.PMREMGenerator(renderer),
          result = generator.fromEquirectangular(hdr);
        generator.dispose();
        hdr.dispose();
        return result;
      });
    const cache = byName;
    cache.set(name, target);
    target.catch(() => cache.delete(name));
  }
  return target;
}
