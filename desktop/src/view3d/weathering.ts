import { cortenExposure, type CortenExposure } from '../materialAppearance.ts';
import { clamp01, mix, noise, smoothstep } from './procedural.ts';

/** Diffuse roughness (ORM.R) of mill scale relative to rust on a Corten face, procedural or scanned. */
export const MILL_DIFFUSE = 0.3;
// The patch field is concentrated around 0.5. Thresholds follow its deciles (measured on a 256 px tile),
// so `rust` is the share of the face covered.
const PATCH_DECILES = [0, 0.355, 0.398, 0.429, 0.455, 0.48, 0.505, 0.531, 0.561, 0.601, 1];
/** `width`: half-width of the patch border in field units; narrow when detail is added before the threshold. */
export function rustCover(rust: number, patches: number, width = 0.05) {
  if (rust <= 0) return 0;
  if (rust >= 1) return 1;
  const k = (1 - rust) * (PATCH_DECILES.length - 1),
    i = Math.floor(k),
    threshold = mix(PATCH_DECILES[i], PATCH_DECILES[i + 1], k - i);
  return smoothstep(threshold - width, threshold + width, patches);
}
/** Where a Corten face has rusted at this exposure, how far each spot has aged, and the run-off streaks.
 * Periodic over the tile; drives both the procedural maps and the blend of scanned layers. */
export function weatheringField(exposure: CortenExposure, u: number, v: number) {
  const stage = cortenExposure(exposure),
    patches = noise(u, v, 3) * 0.5 + noise(u, v, 7) * 0.3 + noise(u, v, 17) * 0.2,
    mid = noise(u, v, 29) * 0.6 + noise(u, v, 61) * 0.4,
    fine = noise(u, v, 97),
    // Few rows along v (the panel's vertical): run-off streaks follow gravity.
    streak = smoothstep(0.58, 0.78, noise(u, v, 96, 3)) * stage.streaks,
    value = patches * 0.55 + mid * 0.45;
  return {
    patches,
    /** The field the rust threshold applies to. */
    value,
    mid,
    fine,
    streak,
    rust: rustCover(stage.rust, value),
    age: clamp01(stage.age + (mid - 0.5) * 0.28 - streak * 0.15),
  };
}
/** Large rust clouds over the photographed layers, at the same places at every stage: a cloud is born, spreads and
 * darkens where it is. `cloud` moves the local age, `deposit` gathers the loose golden grains and `scar` the last
 * mill scale. Warped, so their borders curl like run-off; periodic over the tile. */
export function rustClouds(u: number, v: number) {
  const wu = u + (noise(u + 0.31, v, 6) - 0.5) * 0.17 + (noise(u, v + 0.67, 17) - 0.5) * 0.05,
    wv = v + (noise(u, v + 0.13, 6) - 0.5) * 0.17 + (noise(u + 0.59, v, 17) - 0.5) * 0.05,
    layered = (du: number, dv: number, cells: number) =>
      noise(wu + du, wv + dv, cells) * 0.55 +
      noise(wu + du, wv + dv, cells * 2 + 1) * 0.28 +
      noise(wu + du, wv + dv, cells * 5 + 2) * 0.17;
  return { cloud: layered(0, 0, 3), deposit: layered(0.37, 0.71, 4), scar: layered(0.83, 0.19, 11) };
}
