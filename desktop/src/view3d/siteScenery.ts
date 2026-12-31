import * as THREE from 'three';
import type { Site } from '../siteForm.ts';
import type { Ground, TargetKind } from '../situation.ts';
import { plinth, PLINTH_MM, plinthSize } from './plinth.ts';
import { skylight, sunlight } from './sun.ts';
import { loadPerson, person, personFigure, type Person } from './figures.ts';
import {
  CAPTURE_MM,
  contactShade,
  groundShade,
  photographedPlace,
  placeDome,
  PLACES,
  type LoadedPlace,
  type PlaceSetting,
} from './places.ts';

export type Supports = Pick<Site, 'supports' | 'brackets_per_edge' | 'horizontal_stiffeners'>;
/** What the panel stands on and what is shown around it: a situation, or the garden set. Illustrative, outside the physics. */
export type SiteSet = {
  /** Height of the ground in the scene. */
  floor: number;
  ground: Ground;
  /** Share of the panel's outline that is metal. */
  solidity: number;
  /** The project's declared supports; nothing is drawn without them. */
  supports: Supports | null;
  /** The figure looked at, and its place on the ground. */
  target: { kind: Exclude<TargetKind, 'none'>; x?: number; z: number } | null;
  /** Stand it on a concrete plinth: a part too small to be looked at from the ground. */
  plinth?: boolean;
  /** Cast the sun's shadow. */
  shadow: boolean;
  /** The local photo, drawn over the whole background; `scaled` once a size reference is set. */
  photo?: { id: string; image: HTMLCanvasElement; scaled: boolean };
};
/** Illustrative section of posts, rails and frames: the project does not record theirs. */
export const SUPPORT_MM = 60;
const TARGET_COLOR = '#5d7f9c',
  SUPPORT_COLOR = '#3b3d3e';
/** Under the feet; seated, also under the chair and the table beside it. */
const CONTACTS = {
  standing: [
    [-100, 60, 170, 260, 0.6],
    [100, 60, 170, 260, 0.6],
    [0, 0, 700, 600, 0.3],
  ],
  seated: [
    [0, 480, 300, 260, 0.5],
    [0, -60, 520, 560, 0.5],
    [640, 260, 700, 700, 0.4],
  ],
} as const;

type Bar = { x: number; y: number; z: number; width: number; height: number; depth: number };
/** Boxes of the declared supports, behind the panel. A traverse with a recorded section keeps it. */
export function supportBars(
  site: Supports | null,
  width: number,
  height: number,
  thickness: number,
  floor: number,
): Bar[] {
  if (!site || site.supports === 'ground_stakes') return [];
  const bars: Bar[] = [],
    side = SUPPORT_MM,
    z = -thickness / 2 - side / 2,
    posts = site.supports === 'two_posts' || site.supports === 'posts_with_brackets',
    // Posts reach the ground; a frame or rails are drawn alone, their own support being unknown.
    bottom = posts ? Math.min(floor, -height / 2) : -height / 2;
  if (posts || site.supports === 'four_edges')
    for (const edge of [-1, 1])
      bars.push({
        x: edge * (width / 2 + (posts ? side / 2 : -side / 2)),
        y: (height / 2 + bottom) / 2,
        z,
        width: side,
        height: height / 2 - bottom,
        depth: side,
      });
  if (site.supports === 'top_bottom_rails' || site.supports === 'four_edges')
    for (const edge of [-1, 1])
      bars.push({ x: 0, y: edge * (height / 2 - side / 2), z, width, height: side, depth: side });
  if (site.supports === 'posts_with_brackets') {
    const count = site.brackets_per_edge ?? 0;
    for (const edge of [-1, 1])
      for (let i = 0; i < count; i++)
        bars.push({
          x: edge * (width / 2 - 15),
          y: height * (count > 1 ? 0.4 - (0.8 * i) / (count - 1) : 0),
          z: -thickness / 2 - 3,
          width: 50,
          height: 40,
          depth: 6,
        });
  }
  const traverses = site.horizontal_stiffeners;
  if (traverses) {
    const depth = traverses.section?.depth_mm ?? 40,
      breadth = traverses.section?.breadth_mm ?? 40;
    for (let i = 1; i <= traverses.count; i++)
      bars.push({
        x: 0,
        y: height * (i / (traverses.count + 1) - 0.5),
        z: -thickness / 2 - depth / 2,
        width,
        height: breadth,
        depth,
      });
  }
  return bars;
}

type Tune = <T extends object>(target: T | undefined, values: Partial<T>) => void;
export type SiteView = {
  /** The observer moved to (x, z) and sees up to `reach`: the place is centred on them, undistorted. */
  stand: (x: number, z: number, reach: number) => void;
  /** The user's sun at this height above the horizon, and what it leaves of the place's own light. */
  daylight: (elevation: number) => void;
  /** Light of the photographed place, once it is there. */
  setting?: PlaceSetting;
};
/** Fills `group` with the ground, supports, target and photo or place. What must be released goes to `undo`. */
export function buildSite(input: {
  scene: THREE.Scene;
  group: THREE.Group;
  sun?: THREE.DirectionalLight;
  hemi?: THREE.HemisphereLight;
  tune: Tune;
  undo: (() => void)[];
  floor: number;
  far: number;
  width: number;
  height: number;
  thickness: number;
  site: SiteSet;
  renderer?: THREE.WebGLRenderer;
  onChange?: () => void;
}): SiteView {
  const { group, sun, hemi, tune, undo, floor, far, width, height, thickness, site, scene, renderer, onChange } = input,
    view: SiteView = {
      stand: () => {},
      daylight: (elevation) => {
        if (!sun) return;
        const { color, scale } = sunlight(elevation);
        sun.color.copy(color);
        sun.intensity = full * scale;
      },
    },
    level = (mesh: THREE.Mesh, above = 0) => {
      mesh.rotation.x = -Math.PI / 2;
      mesh.position.y = floor + above;
      group.add(mesh);
      return mesh;
    };
  if (sun) {
    const color = sun.color.clone();
    undo.push(() => sun.color.copy(color));
  }
  let gone = false;
  undo.push(() => (gone = true));
  // Without the site's orientation the sky lights the scene from everywhere and nothing is projected.
  if (!site.shadow) {
    tune(sun, { castShadow: false, intensity: 1.4 });
    tune(hemi, { intensity: 1.1 });
  }
  // Intensity of the sun high in the sky.
  let full = sun?.intensity ?? 0;
  if (site.photo) {
    const texture = new THREE.CanvasTexture(site.photo.image);
    texture.colorSpace = THREE.SRGBColorSpace;
    const backdrop = new THREE.Mesh(
      new THREE.PlaneGeometry(1, 1),
      new THREE.ShaderMaterial({
        // `frame`: left, bottom, right and top of the photo in clip space, set with the camera.
        uniforms: { photo: { value: texture }, frame: { value: new THREE.Vector4(-1, -1, 1, 1) } },
        vertexShader: `uniform vec4 frame;
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(mix(frame.xy, frame.zw, uv), 1.0, 1.0);
}`,
        fragmentShader: `uniform sampler2D photo;
varying vec2 vUv;
void main() {
  gl_FragColor = vec4(texture2D(photo, vUv).rgb, 1.0);
  #include <colorspace_fragment>
}`,
        depthTest: false,
        depthWrite: false,
        toneMapped: false,
        fog: false,
      }),
    );
    backdrop.renderOrder = -2;
    backdrop.frustumCulled = false;
    backdrop.userData.role = 'photo';
    group.add(backdrop);
    undo.push(() => texture.dispose());
    if (site.photo.scaled && site.shadow) catchShadow(0.45);
  } else {
    // Seen while the place is read, and kept when there is none.
    const plain = level(
      new THREE.Mesh(
        new THREE.PlaneGeometry(far * 2.2, far * 2.2),
        new THREE.MeshStandardMaterial({ color: '#a7a9a6', roughness: 0.95 }),
      ),
    );
    plain.receiveShadow = true;
    plain.userData.role = 'ground';
    tune(scene, { fog: new THREE.Fog('#cdd3d4', far / 4, far) });
    if (site.ground !== 'plain' && renderer) {
      const id = site.ground,
        settle = (ready: LoadedPlace) => {
          if (gone) return;
          plain.visible = false;
          enter(PLACES[id], ready);
        },
        entry = photographedPlace(renderer, id);
      if (entry.ready) settle(entry.ready);
      else
        entry.loading.then(
          (ready) => {
            settle(ready);
            if (!gone) onChange?.();
          },
          (error) => console.warn('Lieu photographié indisponible, sol neutre conservé.', error),
        );
    }
  }
  function catchShadow(opacity: number) {
    const ground = level(
      new THREE.Mesh(new THREE.PlaneGeometry(60_000, 60_000), new THREE.ShadowMaterial({ opacity, depthWrite: false })),
      1,
    );
    ground.receiveShadow = true;
    ground.userData.role = 'ground';
    return ground.material as THREE.ShadowMaterial;
  }
  /** The picture around the panel, and its light on it. */
  function enter(setting: PlaceSetting, { picture, environment }: LoadedPlace) {
    const dome = placeDome(picture, setting.heading),
      { radius, tint } = (dome.material as THREE.ShaderMaterial).uniforms;
    group.add(dome);
    view.setting = setting;
    view.stand = (x, z, reach) => {
      dome.position.set(x, floor + CAPTURE_MM, z);
      radius.value = Math.max(setting.radius, reach * 1.4);
    };
    view.stand(0, 0, 0);
    undo.push(() => {
      if (scene.userData.studioEnvironment) scene.environment = scene.userData.studioEnvironment;
    });
    tune(scene, {
      fog: null,
      environment,
      environmentIntensity: 1,
      environmentRotation: new THREE.Euler(0, THREE.MathUtils.degToRad(setting.heading - 90), 0),
    });
    tune(renderer, { toneMappingExposure: setting.exposure });
    // Everything that lights the panel was in the picture: its sky and ground, and its sun.
    tune(hemi, { intensity: 0 });
    // The user's own sun is a sun, even where the picture was taken under clouds.
    full = site.shadow ? Math.max(3, setting.sun.intensity) : setting.sun.intensity;
    tune(sun, { castShadow: true, intensity: full });
    tune(sun?.shadow, { radius: site.shadow ? 2 : setting.softness });
    const caught = catchShadow(1 - setting.shaded ** (1 / 2.2)),
      // Light the ground keeps where the sun is hidden, in the sun's units.
      ambient = (setting.shaded / (1 - setting.shaded)) * full * setting.sun.direction.y,
      sunny = view.daylight;
    view.daylight = (elevation) => {
      sunny(elevation);
      const sky = skylight(elevation),
        level = sky.r * 0.2126 + sky.g * 0.7152 + sky.b * 0.0722,
        direct = full * sunlight(elevation).scale * Math.max(0, Math.sin(THREE.MathUtils.degToRad(elevation)));
      tint.value.copy(sky);
      scene.environmentIntensity = level;
      caught.opacity = 1 - ((ambient * level) / (ambient * level + direct)) ** (1 / 2.2);
    };
    const depth = setting.softness > 2 ? 0.95 : 0.55;
    if (site.plinth) {
      level(groundShade(plinthSize(width).width, PLINTH_MM, 0, 1, depth), 2);
      level(groundShade(width, height, 0, site.solidity, depth), PLINTH_MM + Math.max(width, height) / 400);
    } else level(groundShade(width, height, Math.max(0, -height / 2 - floor), site.solidity, depth), 2);
    if (site.target) {
      const { kind, x = 0, z } = site.target,
        contact = contactShade(CONTACTS[kind]);
      contact.position.set(x, floor + 3, z);
      if (z > 0) contact.rotation.y = Math.PI;
      group.add(contact);
    }
  }
  const steel = new THREE.MeshStandardMaterial({ color: SUPPORT_COLOR, metalness: 0.45, roughness: 0.5 });
  for (const bar of supportBars(site.supports, width, height, thickness, floor)) {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(bar.width, bar.height, bar.depth), steel);
    mesh.position.set(bar.x, bar.y, bar.z);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    mesh.userData.role = 'support';
    group.add(mesh);
  }
  if (site.plinth) {
    const block = plinth(width, () => {
      if (!gone) onChange?.();
    });
    undo.push(block.dispose);
    block.mesh.position.y = floor + PLINTH_MM / 2;
    block.mesh.userData.role = 'plinth';
    group.add(block.mesh);
  }
  // A person has no meaning beside a panel whose size on the photo is arbitrary.
  if (site.target && (!site.photo || site.photo.scaled)) {
    const { kind, x = 0, z } = site.target,
      stand = (figure: THREE.Object3D) => {
        figure.position.set(x, floor, z);
        // Turned towards the panel, as someone using the terrace or passing by.
        if (z > 0) figure.rotation.y = Math.PI;
        figure.userData.role = 'target';
        group.add(figure);
      },
      dressed = (source: Person) => {
        if (gone) return;
        const figure = person(source);
        undo.push(figure.dispose);
        stand(figure.mesh);
      },
      entry = loadPerson(kind);
    if (entry.ready) dressed(entry.ready);
    else
      entry.loading
        .then(dressed, (error) => {
          console.warn('Personnage indisponible, silhouette simple conservée.', error);
          if (!gone) stand(personFigure(kind, TARGET_COLOR));
        })
        .then(() => {
          if (!gone) onChange?.();
        });
  }
  return view;
}
