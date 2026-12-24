import * as THREE from 'three';
import {
  coveGeometry,
  createSky,
  GARDEN_HAZE,
  gardenTextures,
  lawnVariation,
  shrubGeometry,
  skyEnvironment,
  RAKING_KEY_DIRECTION,
  STUDIO_KEY_DIRECTION,
  SUN_DIRECTION,
} from './scenery.ts';
import type { SceneName } from '../materialAppearance.ts';
import { buildSite, type SiteSet } from './siteScenery.ts';
import { HUMAN_HEIGHT_MM, personFigure } from './figures.ts';

// The illustrative set and its scale references, used by the 3D view only. Kept apart from metalRendering,
// which the bending view also loads for its materials and studio light.

/** Mid-grey paper, and the colour behind it: a white panel and a black one both stand out. */
const STUDIO_PAPER = '#a9a8a5';
/** The sets of the appearance panel, and the one of the situation view. */
export type SetName = SceneName | 'site';
export const SET_BACKGROUND: Record<SetName, string> = {
  studio: '#c9c8c5',
  raking: '#adacaa',
  garden: '#dce5e1',
  site: '#cdd3d4',
};
export { HUMAN_HEIGHT_MM };
/** Where the ground of a situation melts into the sky: well past the furthest observer. */
const SITE_FAR_MM = 240_000;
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
  setting: SetName,
  renderer?: THREE.WebGLRenderer,
  /** Called when a photographed environment replaces the computed one, to draw it. */
  onChange?: () => void,
  /** What the situation view stands on and shows, for the `site` setting. */
  site?: SiteSet,
) {
  const garden = setting === 'garden',
    raking = setting === 'raking';
  let disposed = false;
  const span = Math.max(width, height, 1),
    floor = (site?.floor ?? -height / 2) - 0.1,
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
  tune(sun?.shadow, { radius: garden || site ? 2 : 5 });
  // Plate3D places the key light along this direction at the scale of the framed scene.
  if (sun) sun.userData.direction = garden ? SUN_DIRECTION : raking ? RAKING_KEY_DIRECTION : STUDIO_KEY_DIRECTION;
  // The situation view is at human scale whatever the panel's size: its horizon does not depend on it.
  const far = site ? SITE_FAR_MM : span * 16;
  tune(scene, { fog: garden ? new THREE.Fog(GARDEN_HAZE, far / 4, far) : null });
  if (garden) {
    const textures = gardenTextures(renderer?.capabilities.getMaxAnisotropy());
    undo.push(textures.dispose);
    color(sun?.color, '#fff0d8');
    tune(sun, { intensity: 4.5 });
    color(hemi?.color, '#b8cfe6');
    color(hemi?.groundColor, '#5e6b45');
    tune(hemi, { intensity: 0.7 });
    sky = createSky(far * 0.6);
    group.add(sky);
    // Metal reflects the sky above and the lawn below, not the studio room.
    if (renderer) {
      // Undone after the tune below: the studio's environment may have become the photographed one meanwhile.
      undo.push(() => {
        if (scene.userData.studioEnvironment) scene.environment = scene.userData.studioEnvironment;
      });
      const computed = skyEnvironment(renderer, sky);
      tune(scene, { environment: computed, environmentIntensity: 1.4 });
      if (typeof document !== 'undefined')
        import('./environments.ts')
          .then(({ hdrEnvironment }) => hdrEnvironment(renderer, 'overcast'))
          .then((overcast) => {
            if (disposed || scene.environment !== computed) return;
            scene.environment = overcast.texture;
            onChange?.();
          })
          .catch((error) => console.warn('Ciel photographique indisponible, ciel calculé conservé.', error));
      // Daylight is brighter than the studio; the sky itself is not tone mapped and keeps its colour. The set's
      // lawn and foliage were tuned under ACES, which the studio's neutral mapping would turn lime green.
      tune(renderer, { toneMappingExposure: 1.2, toneMapping: THREE.ACESFilmicToneMapping });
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
      const figure = personFigure('standing', '#8f8a82');
      figure.position.set(-(width / 2 + POST_MM + FIGURE_GAP_MM), floor, FIGURE_Z_MM);
      for (const mesh of figure.children) mesh.userData.role = 'scale-reference';
      group.add(figure);
    }
  } else if (!site) {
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
    ? buildSite({ scene, group, sun, hemi, tune, undo, floor, width, height, thickness, site, far, renderer, onChange })
    : undefined;
  scene.add(group);
  return {
    group,
    sky,
    /** What the photographed place of a situation needs once it is known where the observer stands. */
    place,
    dispose: () => {
      disposed = true;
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
