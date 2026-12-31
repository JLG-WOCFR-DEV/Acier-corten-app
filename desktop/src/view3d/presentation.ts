import * as THREE from 'three';
import type { ResolvedGraphicsQuality } from './graphicsQuality.ts';
import { coveGeometry, RAKING_KEY_DIRECTION, STUDIO_KEY_DIRECTION } from './scenery.ts';
import type { SceneName } from '../materialAppearance.ts';
import { buildSite, SUPPORT_MM, type SiteSet } from './siteScenery.ts';
import { HUMAN_HEIGHT_MM } from './figures.ts';
import { PLINTH_MM } from './plinth.ts';

// The illustrative set and its scale references, used by the 3D view only. Kept apart from metalRendering,
// which the bending view also loads for its materials and studio light.

/** Mid-grey paper, and the colour behind it: a white panel and a black one both stand out. */
const STUDIO_PAPER = '#a9a8a5';
/** The sets of the appearance panel, and the one of the situation view. */
export type SetName = SceneName | 'site';
export const SET_BACKGROUND: Record<SetName, string> = {
  studio: '#c9c8c5',
  raking: '#adacaa',
  garden: '#cdd3d4',
  site: '#cdd3d4',
};
export { HUMAN_HEIGHT_MM };
/** Where a plain ground melts into the sky: well past the furthest observer. */
const SITE_FAR_MM = 240_000;
const HUMAN_SCALE_FROM_MM = 400,
  FIGURE_GAP_MM = 650,
  FIGURE_Z_MM = -400;
/** Box of the garden scale references (posts and figure) around a centred plate, `null` below panel size. */
export function scaleReferenceBounds(width: number, height: number, thickness: number) {
  if (Math.max(width, height, 1) < HUMAN_SCALE_FROM_MM) return null;
  const figure = width / 2 + SUPPORT_MM + FIGURE_GAP_MM;
  return {
    min: [-(figure + 300), -height / 2, FIGURE_Z_MM - 150] as [number, number, number],
    max: [width / 2 + SUPPORT_MM, -height / 2 + HUMAN_HEIGHT_MM, thickness / 2] as [number, number, number],
  };
}
/** The garden: the photographed place, with two illustrative posts and a person beside a panel. A part is looked at
 * from close by, where they would fill the view: a plinth brings it to eye level instead. */
export function gardenSet(width: number, height: number, solidity: number): SiteSet {
  const panel = Math.max(width, height, 1) >= HUMAN_SCALE_FROM_MM;
  return {
    floor: -height / 2 - (panel ? 0 : PLINTH_MM),
    ground: 'garden',
    solidity,
    supports: panel ? { supports: 'two_posts', brackets_per_edge: null } : null,
    target: panel ? { kind: 'standing', x: -(width / 2 + SUPPORT_MM + FIGURE_GAP_MM), z: FIGURE_Z_MM } : null,
    shadow: true,
    plinth: !panel,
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
/** Illustrative set around the plate, outside the physics: a photographic paper sweep in the studios, a place with its
 * light elsewhere. The scene's lights are tuned for the set and restored on dispose. */
export function createPresentation(
  scene: THREE.Scene,
  width: number,
  height: number,
  thickness: number,
  setting: SetName,
  renderer?: THREE.WebGLRenderer,
  /** Called when a photograph arrives, to draw it. */
  onChange?: () => void,
  /** What the panel stands on and what surrounds it, outside the studios. */
  around?: SiteSet,
  quality: ResolvedGraphicsQuality = 'standard',
) {
  const site = around ?? (setting === 'garden' ? gardenSet(width, height, 0.5) : undefined),
    raking = setting === 'raking';
  const span = Math.max(width, height, 1),
    floor = (site?.floor ?? -height / 2) - 0.1,
    group = new THREE.Group(),
    undo: (() => void)[] = [];
  group.userData.role = 'presentation';
  const receive = (mesh: THREE.Mesh) => {
    mesh.receiveShadow = true;
    group.add(mesh);
    return mesh;
  };
  const sun = scene.children.find((item) => item instanceof THREE.DirectionalLight) as
      | THREE.DirectionalLight
      | undefined,
    hemi = scene.children.find((item) => item instanceof THREE.HemisphereLight) as THREE.HemisphereLight | undefined;
  const tune = <T extends object>(target: T | undefined, values: Partial<T>) => {
    if (!target) return;
    const saved = Object.fromEntries(Object.keys(values).map((key) => [key, (target as any)[key]]));
    Object.assign(target, values);
    undo.push(() => Object.assign(target, saved));
  };
  if (sun && quality !== 'leger' && renderer?.shadowMap.enabled !== false && sun.shadow.mapSize.x < 2048) {
    // Soft, detailed contact shadows; the map is reallocated at the new size.
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.map?.dispose();
    sun.shadow.map = null;
  }
  tune(sun?.shadow, { radius: site ? 2 : 5 });
  // Plate3D places the key light along this direction at the scale of the framed scene.
  if (sun) sun.userData.direction = raking ? RAKING_KEY_DIRECTION : STUDIO_KEY_DIRECTION;
  tune(scene, { fog: null });
  if (!site) {
    // The raking key does the drawing: the softboxes and the ambient light would fill the relief it reveals.
    if (raking) {
      tune(sun, { intensity: 7 });
      tune(hemi, { intensity: 0.2 });
      tune(scene, { environmentIntensity: 0.4 });
    }
    // Paper sweep: the plate stands on the floor and its shadow runs up the cove behind it.
    const back = Math.max(thickness * 3, span * 0.45),
      cove = receive(
        new THREE.Mesh(
          coveGeometry(span * 24, span * 9, back, span * 0.5, span * 6),
          new THREE.MeshStandardMaterial({
            color: STUDIO_PAPER,
            roughness: 0.92,
            vertexColors: true,
            transparent: true,
          }),
        ),
      );
    cove.position.y = floor;
    // Blended for its faded edges, yet behind the other transparent objects (undeformed reference, findings).
    cove.renderOrder = -1;
    // Rim light from behind: draws the cut edges and the holes' walls against the paper.
    const rim = new THREE.DirectionalLight('#ffffff', raking ? 0.3 : 0.8);
    rim.position.set(span * 1.6, span * 2, -span * 3);
    group.add(rim);
    undo.push(() => rim.dispose());
  }
  const place = site
    ? buildSite({
        scene,
        group,
        sun,
        hemi,
        tune,
        undo,
        floor,
        width,
        height,
        thickness,
        site,
        far: SITE_FAR_MM,
        renderer,
        onChange,
      })
    : undefined;
  scene.add(group);
  return {
    group,
    /** What follows the observer and the hour, outside the studios. */
    place,
    dispose: () => {
      scene.remove(group);
      // Meshes of a figure share their material.
      const resources = new Set<THREE.BufferGeometry | THREE.Material>();
      group.traverse((item) => {
        if (item instanceof THREE.Mesh)
          for (const resource of [item.geometry, item.material].flat()) resources.add(resource);
      });
      for (const resource of resources) resource.dispose();
      undo.reverse().forEach((step) => step());
    },
  };
}
