import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { observeCanvasSize } from './observeCanvasSize';
import {
  detectWebglRendererName,
  resolveGraphicsProfile,
  resolveGraphicsQuality,
  type GraphicsQualityMode,
} from './graphicsQuality';
import { arrowTurn, turnCamera } from './orbitKeys';
import { errorMessage } from '../actionableError';
import { preferencesStorage } from '../services/preferencesStore';
import { isNativeDesktop as isTauri, reportViewerDiagnostic } from '../services/desktopService';
import { type ViewData, cachedSolidGeometryAsync, deformationInfluences, resultGeometry } from '../plateGeometry';
import { buildSolidBuffers } from '../solidBuilder';
import { createFieldMaterial, fieldSettings } from './fieldMaterial';
import {
  type Axis,
  type ViewName,
  clipSpecification,
  createProbeGesture,
  deformedBounds,
  describeDirection,
  firstVisibleHit,
  formatProbe,
  formatSurface,
  probeFromVertices,
  serializeViewPreference,
  viewPose,
} from '../inspection';
import { recordDebug } from '../debugLog';
import { WEBGL_LOST, WEBGL_UNAVAILABLE } from '../sessionState';
import { resolvedSceneTheme, sceneChrome } from '../view3dChrome';
import { serializeAppearance, type MaterialAppearance } from '../materialAppearance';
import type { Site } from '../siteForm';
import {
  groundLevel,
  SITUATION_RANGES,
  photoScale,
  situationPose,
  targetAtEye,
  targetZ,
  type SitePhoto,
  type SituationSetting,
} from '../situation';
import { createMetalMaterials, createStudioEnvironment, physicalUVs } from '../metalRendering';
import { createPresentation, gardenBounds, gardenSet, SET_BACKGROUND, type SetName } from './presentation';
import { SUPPORT_MM, type SiteSet } from './siteScenery';
import { shadowFrame, sunDirection, sunPosition, type SunSetting } from './sun';
export type SharedCamera = {
  revision: number;
  owner: string;
  position: [number, number, number];
  target: [number, number, number];
  up?: [number, number, number];
};

type Projection = 'orthographic' | 'perspective';
export type SceneFinding = { position_mm?: unknown; [key: string]: unknown };
/** The observer's place, what the project declares around the panel, and the local photo if any. */
export type SceneSituation = { setting: SituationSetting; site: Site | null; photo?: SitePhoto };
export type SceneInput = {
  data: ViewData;
  field: string;
  scale: number;
  colorMaximum: number | null;
  deflectionMaximum?: number;
  stressSqrt?: boolean;
  clip: number;
  clipAxis: Axis;
  scene: SetName;
  /** Present with the `site` scene only. */
  situation?: SceneSituation;
  appearance: MaterialAppearance;
  sun: SunSetting;
  projection: Projection;
  quality: GraphicsQualityMode;
  onCamera?: (pose: Required<Pick<SharedCamera, 'position' | 'up' | 'target'>>) => void;
  onSelectFinding?: (finding: SceneFinding) => void;
  onWebglUnavailable?: () => void;
};
type Feedback = {
  setFailure: (message: string) => void;
  setProbe: (message: string) => void;
  setHover: (message: string) => void;
  setAimed: (view: ViewName | null) => void;
  /** Another stage of the finish is being composed: the one still on the plate, undefined once it is replaced. */
  setComposing?: (worn: MaterialAppearance | undefined) => void;
  /** Whether the camera is where the situation puts the observer, or was moved away. */
  setStanding?: (standing: boolean) => void;
  /** The graphics card is known: the automatic quality may change. */
  onGpuDetected?: () => void;
};
/** At most one reading under the pointer in this time: each one casts a ray through the plate. */
const HOVER_INTERVAL_MS = 48;
/** Field of view of the workshop camera; the situation has its own. */
const VIEW_FOV = 36;
const GARDEN_EARTH = '#3d3524';
/** Height of the ground in the scene. */
const floorOf = ({ data, scene, situation }: Pick<SceneInput, 'data' | 'scene' | 'situation'>) =>
  situation
    ? groundLevel(data, situation.setting.clearance_mm, situation.site)
    : scene === 'garden'
      ? gardenSet(data.width_mm, data.height_mm, 0).floor
      : -data.height_mm / 2;
/** What the camera frames: the plate, plus the posts and figure of the garden scene, or the ground of a situation. */
const framedBounds = (current: Pick<SceneInput, 'data' | 'scale' | 'scene' | 'situation'>) => {
  const bounds = gardenBounds(deformedBounds(current.data, current.scale), current.data, current.scene === 'garden');
  if (!current.situation) return bounds;
  const { min, max } = bounds;
  return {
    min: [min[0] - SUPPORT_MM, Math.min(min[1], floorOf(current)), min[2] - SUPPORT_MM] as typeof min,
    max: [max[0] + SUPPORT_MM, max[1], max[2]] as typeof max,
  };
};
/** What the situation's set is built from. The observer's place is not in it: moving keeps the set. */
const setKey = ({ situation }: SceneInput) =>
  situation
    ? JSON.stringify([
        situation.setting.ground,
        situation.setting.clearance_mm,
        situation.setting.shadow,
        situation.setting.target,
        situation.setting.target !== 'none' && !targetAtEye(situation.setting) && targetZ(situation.setting),
        situation.site,
        situation.photo && [situation.photo.id, photoScale(situation.photo).scaled],
      ])
    : '';

/** What the materials depend on: another light keeps them, and their photographed maps. */
const materialKey = (appearance: MaterialAppearance) => serializeAppearance({ ...appearance, scene: 'studio' });

/** Share of the panel's outline that is metal. */
function solidity({ polygons = [], width_mm, height_mm }: ViewData) {
  const area = (ring: readonly (readonly number[])[]) =>
    Math.abs(
      ring.reduce((sum, [x, y], i) => sum + x * ring[(i + 1) % ring.length][1] - ring[(i + 1) % ring.length][0] * y, 0),
    ) / 2;
  const metal = polygons.reduce(
    (sum, { outer, holes }) => sum + area(outer) - holes.reduce((cut, hole) => cut + area(hole), 0),
    0,
  );
  return Math.min(1, Math.max(0, metal / (width_mm * height_mm)));
}
const siteSet = (current: SceneInput): SiteSet | undefined => {
  const { data } = current;
  if (!current.situation)
    return current.scene === 'garden' ? gardenSet(data.width_mm, data.height_mm, solidity(data)) : undefined;
  const { setting, site, photo } = current.situation;
  return {
    floor: floorOf(current),
    ground: setting.ground,
    solidity: solidity(data),
    supports: site,
    target: setting.target === 'none' || targetAtEye(setting) ? null : { kind: setting.target, z: targetZ(setting) },
    shadow: setting.shadow,
    photo: photo && { id: photo.id, image: photo.image, scaled: photoScale(photo).scaled },
  };
};

/** One mounted canvas. Effects in Plate3D own subscriptions and call the matching cleanup. */
export function createSceneController(
  el: HTMLDivElement,
  initialView: ViewName,
  input: () => SceneInput,
  { setFailure, setHover, setProbe, setAimed, setComposing, setStanding, onGpuDetected }: Feedback,
) {
  setFailure('');
  // A scene rebuilt while a stage was being composed starts on the finish asked for.
  setComposing?.(undefined);
  let state: any;
  // Shared by every finish. A closure made where a finish replaces the previous one would hold the previous one,
  // and so each finish shown since the view opened.
  const redraw = () => state?.render?.();
  let applying = false;
  const profileNow = () => resolveGraphicsProfile(input().quality);
  let renderer: THREE.WebGLRenderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: profileNow().antialias, alpha: false });
  } catch {
    setFailure(WEBGL_UNAVAILABLE);
    input().onWebglUnavailable?.();
    recordDebug('error', WEBGL_UNAVAILABLE);
    if (isTauri()) void reportViewerDiagnostic({ status: 'webgl_unavailable' });
    return;
  }
  const gpu = detectWebglRendererName(renderer);
  if (gpu) onGpuDetected?.();
  recordDebug('graphics', `Rendu ${gpu ?? 'WebGL 2'}`);
  const profile = profileNow();
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  // Neutral keeps the hues of the photographed finishes; ACES pushed rust towards pink.
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1;
  renderer.shadowMap.enabled = profile.shadows;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.localClippingEnabled = true;
  const chromeNow = () => sceneChrome(resolvedSceneTheme(document.documentElement.className));
  renderer.setClearColor(chromeNow().clear);
  el.appendChild(renderer.domElement);
  // Its description and its keys are written by the page, with what the view shows.
  renderer.domElement.setAttribute('role', 'application');
  renderer.domElement.setAttribute('aria-label', 'Tôle en 3D');
  renderer.domElement.tabIndex = 0;
  const scene = new THREE.Scene(),
    viewCamera = new THREE.PerspectiveCamera(VIEW_FOV, 1, 0.01, 100000),
    ortho = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 100000);
  const controls = new OrbitControls(viewCamera, renderer.domElement);
  controls.enableDamping = false;
  const clipPlane = new THREE.Plane(new THREE.Vector3(0, 0, -1), 1e6);
  const materials = createMetalMaterials(
    input().appearance,
    clipPlane,
    Math.min(profile.maxAnisotropy, renderer.capabilities.getMaxAnisotropy()),
    undefined,
    redraw,
    profile.noTile,
  );
  const metal = materials.face,
    edgeMetal = materials.edge;
  const disposeEnvironment = createStudioEnvironment(renderer, scene, redraw);
  const stressField = createFieldMaterial(clipPlane),
    mapMaterial = stressField.material;
  const referenceMaterial = new THREE.MeshBasicMaterial({
    color: '#6e6256',
    transparent: true,
    opacity: 0.28,
    side: THREE.DoubleSide,
    clippingPlanes: [clipPlane],
    depthWrite: false,
  });
  const hemi = new THREE.HemisphereLight('#ffffff', '#77736c', 0.6);
  hemi.userData.role = 'hemisphere';
  scene.add(hemi);
  const light = new THREE.DirectionalLight('#ffffff', 2.2);
  light.castShadow = profile.shadows;
  light.shadow.mapSize.setScalar(profile.shadows ? 1024 : profile.shadowMapSize);
  light.shadow.bias = -0.00005;
  scene.add(light);
  scene.add(light.target);
  state = {
    renderer,
    scene,
    camera: viewCamera,
    ortho,
    controls,
    metal,
    edgeMetal,
    materials,
    // The finish asked for, and the one on the plate: they differ while a stage is being composed.
    appearanceKey: materialKey(input().appearance),
    wornKey: materialKey(input().appearance),
    worn: input().appearance,
    mapMaterial,
    stressField,
    referenceMaterial,
    clipPlane,
    bucket: [],
    colored: undefined,
    framed: false,
    active: viewCamera,
    userAimed: false,
    lastPreset: initialView,
  };
  let renderFrame = 0;
  const draw = () => {
    renderFrame = 0;
    if (state.unavailable) return;
    renderer.render(scene, state.active);
    state.afterRender?.();
    state.afterRender = undefined;
  };
  state.render = () => {
    if (!state.unavailable && !renderFrame) renderFrame = requestAnimationFrame(draw);
  };

  /** Puts the camera where the observer stands. The photo fixes it: turning it would leave the picture behind. */
  function stand() {
    const { situation, data } = input();
    if (!situation) return;
    const pose = situationPose(
        situation.setting,
        data,
        floorOf(input()),
        { width: Math.max(1, el.clientWidth), height: Math.max(1, el.clientHeight) },
        situation.photo,
      ),
      cam = state.camera as THREE.PerspectiveCamera;
    applying = true;
    cam.fov = pose.fov;
    if (pose.shift) cam.setViewOffset(el.clientWidth, el.clientHeight, 0, pose.shift, el.clientWidth, el.clientHeight);
    else cam.clearViewOffset();
    cam.updateProjectionMatrix();
    cam.up.set(0, 1, 0);
    cam.position.set(...pose.position);
    // Set for the point of view being left.
    controls.maxPolarAngle = Math.PI;
    controls.target.set(...pose.target);
    controls.enabled = !situation.photo;
    controls.update();
    applying = false;
    state.standing = cam.position.clone();
    centrePlace();
    const { frame } = pose;
    if (frame)
      state.presentation?.group.traverse((item: THREE.Object3D) => {
        if (item.userData.role !== 'photo') return;
        const place = ((item as THREE.Mesh).material as THREE.ShaderMaterial).uniforms.frame.value as THREE.Vector4,
          x = (value: number) => (value / el.clientWidth) * 2 - 1,
          y = (value: number) => 1 - (value / el.clientHeight) * 2;
        place.set(x(frame.x), y(frame.y + frame.height), x(frame.x + frame.width), y(frame.y));
      });
    setAimed(null);
    setStanding?.(true);
    state.render();
    publish();
  }
  /** The place is centred on the observer of a situation; around the garden, which the camera orbits, on the panel. */
  function centrePlace() {
    const { situation, scene } = input();
    if (!situation && scene === 'garden')
      state.presentation?.place?.stand(0, 0, (state.controls.maxDistance * 1.25) / 1.4);
    if (!situation || !state.standing) return;
    const behind = situation.setting.target === 'none' ? 0 : Math.abs(targetZ(situation.setting));
    state.presentation?.place?.stand(
      state.standing.x,
      state.standing.z,
      Math.hypot(state.standing.x, state.standing.z) + behind,
    );
  }
  /** Back to the workshop camera. */
  function leaveSituation() {
    state.camera.fov = VIEW_FOV;
    state.camera.clearViewOffset();
    state.camera.updateProjectionMatrix();
    controls.enabled = true;
    state.standing = undefined;
  }
  function publish() {
    if (state.unavailable || applying) return;
    const cam = state.active;
    if (input().situation && state.standing) setStanding?.(cam.position.distanceTo(state.standing) < 1);
    if (!input().onCamera) return;
    input().onCamera?.({
      position: [cam.position.x, cam.position.y, cam.position.z],
      target: [controls.target.x, controls.target.y, controls.target.z],
      up: [cam.up.x, cam.up.y, cam.up.z],
    });
  }
  function fitOrtho() {
    const aspect = Math.max(0.25, el.clientWidth / Math.max(1, el.clientHeight)),
      distance = Math.max(1, ortho.position.distanceTo(controls.target)),
      half = distance * 0.42;
    ortho.left = -half * aspect;
    ortho.right = half * aspect;
    ortho.top = half;
    ortho.bottom = -half;
    ortho.updateProjectionMatrix();
  }
  state.fitOrtho = fitOrtho;
  function preset(view: string) {
    if (input().situation?.photo) return stand();
    const current = input(),
      aspect = Math.max(0.25, el.clientWidth / Math.max(1, el.clientHeight));
    const pose = viewPose(view, framedBounds(current), aspect);
    const cam = state.active;
    applying = true;
    if (current.situation) {
      state.camera.fov = VIEW_FOV;
      state.camera.updateProjectionMatrix();
    }
    cam.up.set(...pose.up);
    cam.position.set(...pose.position);
    controls.maxPolarAngle = Math.PI;
    controls.target.set(...pose.target);
    state.lastPreset = pose.view;
    state.aimedFrom = cam.position.clone().sub(controls.target).normalize();
    setAimed(pose.view);
    state.userAimed = false;
    if (cam === ortho) fitOrtho();
    controls.update();
    applying = false;
    state.render();
    publish();
    try {
      preferencesStorage.setItem(
        'oxypanel.view3d',
        serializeViewPreference({ projection: input().projection, view: pose.view }),
      );
    } catch {
      /* navigation privée */
    }
  }
  const actions = {
    camera: preset,
    zoom: (factor: number) => {
      const cam = state.active;
      cam.position.sub(controls.target).multiplyScalar(factor).add(controls.target);
      if (cam === ortho) fitOrtho();
      controls.update();
      state.render();
      publish();
    },
  };
  const direction = () => state.active.position.clone().sub(controls.target).normalize() as THREE.Vector3;
  state.preset = preset;
  state.paintGrid = (span: number, floorZ: number) => {
    if (state.grid) {
      state.scene.remove(state.grid);
      state.grid.geometry?.dispose();
      const materials = Array.isArray(state.grid.material) ? state.grid.material : [state.grid.material];
      for (const material of materials) material?.dispose();
    }
    const color = chromeNow().grid;
    const grid = new THREE.GridHelper(Math.max(span * 1.6, 1), 8, color, color);
    grid.rotation.x = Math.PI / 2;
    grid.position.z = floorZ - Math.max(span * 0.03, 0.2);
    grid.userData.role = 'grid';
    state.scene.add(grid);
    state.grid = grid;
    state.gridSpan = span;
    state.gridZ = floorZ;
    grid.visible = input().data.kind === 'result' && input().field !== 'metal';
  };
  function applyQuality() {
    if (state.unavailable) return;
    const next = profileNow(),
      size = !next.shadows ? next.shadowMapSize : state.presentation ? 2048 : 1024;
    renderer.shadowMap.enabled = next.shadows;
    light.castShadow = next.shadows;
    if (light.shadow.mapSize.x !== size || !next.shadows) {
      light.shadow.mapSize.setScalar(size);
      light.shadow.map?.dispose();
      light.shadow.map = null;
    }
    light.shadow.needsUpdate = next.shadows;
    renderer.shadowMap.needsUpdate = true;
    state.materials.setNoTile(next.noTile);
    state.pending?.setNoTile(next.noTile);
    const ratio = Math.min(globalThis.devicePixelRatio || 1, next.maxPixelRatio);
    if (renderer.getPixelRatio() !== ratio) renderer.setPixelRatio(ratio);
    if (el.clientWidth && el.clientHeight) renderer.setSize(el.clientWidth, el.clientHeight, false);
    state.render();
  }
  let orbiting = false,
    hoverFrame = 0,
    hoverTimer: ReturnType<typeof setTimeout> | undefined,
    lastHoverAt = 0;
  const dropHover = () => {
    cancelAnimationFrame(hoverFrame);
    clearTimeout(hoverTimer);
  };
  controls.addEventListener('start', () => {
    orbiting = true;
    dropHover();
    state.userAimed = true;
  });
  controls.addEventListener('end', () => {
    orbiting = false;
  });
  /** The colour behind everything: the set's, or that of the earth cut by a view parallel to the garden's ground. */
  function clear() {
    const { field, data, scene } = input(),
      metal = field === 'metal' || data.kind === 'geometry';
    renderer.setClearColor(
      !metal
        ? chromeNow().clear
        : scene === 'garden' && state.presentation?.place?.setting
          ? GARDEN_EARTH
          : SET_BACKGROUND[scene],
    );
  }
  /** Outdoors the camera does not go under the ground: from below, a place has no picture. */
  function keepAboveGround() {
    if (!state.presentation?.place) {
      controls.maxPolarAngle = Math.PI;
      return;
    }
    const { data, situation } = input(),
      // Above the top of a plinth, which would hide its part.
      lowest = situation ? floorOf(input()) + SITUATION_RANGES.eye_mm.min : -0.35 * data.height_mm,
      { position } = state.active;
    controls.maxPolarAngle = Math.acos(
      THREE.MathUtils.clamp((lowest - controls.target.y) / Math.max(1, position.distanceTo(controls.target)), -1, 1),
    );
    if (position.y < lowest - 1) controls.update();
  }
  controls.addEventListener('change', () => {
    keepAboveGround();
    // Turned away from the view its button names.
    if (!applying && state.aimedFrom && direction().angleTo(state.aimedFrom) > 1e-3) {
      state.aimedFrom = undefined;
      setAimed(null);
    }
    state.render();
    publish();
  });
  const stopSizing = observeCanvasSize(
    el,
    (w, h, ratio) => {
      if (renderer.getPixelRatio() !== ratio) renderer.setPixelRatio(ratio);
      renderer.setSize(w, h, false);
      viewCamera.aspect = w / h;
      viewCamera.updateProjectionMatrix();
      if (state.active === ortho) fitOrtho();
      if (input().situation?.photo && state.standing) stand();
      cancelAnimationFrame(renderFrame);
      draw();
    },
    () => profileNow().maxPixelRatio,
  );
  const ray = new THREE.Raycaster(),
    mouse = new THREE.Vector2(),
    meshBox = new THREE.Box3(),
    vA = new THREE.Vector3(),
    vB = new THREE.Vector3(),
    vC = new THREE.Vector3(),
    weights = new THREE.Vector3();
  const read = (x: number, y: number) => {
    const finding = pickFinding(x, y);
    if (finding) input().onSelectFinding?.(finding);
    else setProbe(sample(x, y));
  };
  const gesture = createProbeGesture(read);
  state.cancelProbeGesture = gesture.cancel;
  function point(event: PointerEvent) {
    gesture.move(event);
    if (event.buttons || orbiting) return;
    const clientX = event.clientX,
      clientY = event.clientY;
    dropHover();
    const run = () => {
      lastHoverAt = performance.now();
      hoverFrame = requestAnimationFrame(() => setHover(sample(clientX, clientY)));
    };
    const wait = HOVER_INTERVAL_MS - (performance.now() - lastHoverAt);
    if (wait <= 0) run();
    else hoverTimer = setTimeout(run, wait);
  }
  function pickFinding(clientX: number, clientY: number) {
    const rect = renderer.domElement.getBoundingClientRect();
    if (!state.findings || !input().onSelectFinding || !rect.width || !rect.height) return undefined;
    mouse.set(((clientX - rect.left) / rect.width) * 2 - 1, (-(clientY - rect.top) / rect.height) * 2 + 1);
    ray.setFromCamera(mouse, state.active);
    return ray.intersectObjects(state.findings.children, false)[0]?.object.userData.finding;
  }
  function sample(clientX: number, clientY: number) {
    const current = input(),
      colored = state.colored;
    const rect = renderer.domElement.getBoundingClientRect();
    const absent = 'Aucune face de métal visible à cet endroit.';
    if (
      !rect.width ||
      !rect.height ||
      clientX < rect.left ||
      clientX > rect.right ||
      clientY < rect.top ||
      clientY > rect.bottom
    )
      return absent;
    mouse.set(((clientX - rect.left) / rect.width) * 2 - 1, (-(clientY - rect.top) / rect.height) * 2 + 1);
    ray.setFromCamera(mouse, state.active);
    const meshes = state.bucket.filter((object: THREE.Object3D) => {
      if (!(object instanceof THREE.Mesh) || !['face', 'wall', 'solid'].includes(object.userData.role)) return false;
      if (!object.geometry.boundingBox) object.geometry.computeBoundingBox();
      return ray.ray.intersectsBox(meshBox.copy(object.geometry.boundingBox!).applyMatrix4(object.matrixWorld));
    });
    if (!meshes.length) return absent;
    const spec = {
      normal: [state.clipPlane.normal.x, state.clipPlane.normal.y, state.clipPlane.normal.z] as [
        number,
        number,
        number,
      ],
      constant: state.clipPlane.constant,
    };
    const hit = firstVisibleHit(ray.intersectObjects(meshes, false), spec) as
      | THREE.Intersection<THREE.Mesh>
      | undefined;
    if (!hit?.face || !hit.object.userData.role) return absent;
    if (hit.object.userData.role !== 'face' || !colored)
      return formatSurface(hit.object.userData.role === 'wall' ? 'wall' : 'geometry');
    const geometry = colored.geometry,
      face = hit.face;
    // The amplified corners, as drawn and as hit: the displacement is a morph target.
    colored.getVertexPosition(face.a, vA);
    colored.getVertexPosition(face.b, vB);
    colored.getVertexPosition(face.c, vC);
    THREE.Triangle.getBarycoord(hit.point, vA, vB, vC, weights);
    const nodes = geometry.getAttribute('node');
    const reading = probeFromVertices(
      current.data,
      geometry.getAttribute('element').getX(face.a),
      geometry.getAttribute('faceSign').getX(face.a) > 0 ? 1 : -1,
      [weights.x, weights.y, weights.z],
      [nodes.getX(face.a), nodes.getX(face.b), nodes.getX(face.c)],
    );
    return formatProbe(reading);
  }
  function press(event: PointerEvent) {
    dropHover();
    gesture.press(event);
  }
  function keep(event: PointerEvent) {
    dropHover();
    gesture.release(event);
  }
  function cancel() {
    dropHover();
    gesture.cancel();
    setHover('');
  }
  /** What the pointer does on the view, from the keyboard: the reading is taken under the cross at the centre. */
  function key(event: KeyboardEvent) {
    if (event.ctrlKey || event.metaKey || event.altKey || state.unavailable) return;
    const arrow = arrowTurn(event),
      fixed = !!input().situation?.photo;
    if (event.key === 'Enter' || event.key === ' ') {
      const rect = renderer.domElement.getBoundingClientRect();
      read(rect.left + rect.width / 2, rect.top + rect.height / 2);
    } else if (fixed) return;
    else if (arrow) {
      state.userAimed = true;
      turnCamera({ camera: state.active, controls }, arrow);
      const { x, y, z } = direction();
      setHover(describeDirection([x, y, z]));
    } else if (event.key === '+' || event.key === '=') actions.zoom(0.8);
    else if (event.key === '-') actions.zoom(1.25);
    else if (event.key === '0') {
      if (input().situation) stand();
      else preset(state.lastPreset);
      setHover('');
    } else return;
    event.preventDefault();
  }
  let closing = false;
  const leave = () => {
      dropHover();
      setHover('');
    },
    lost = (event: Event) => {
      if (closing) return;
      state.unavailable = true;

      cancel();
      setProbe('');
      event.preventDefault();
      setFailure(WEBGL_LOST);
      recordDebug('error', WEBGL_LOST);
    };
  renderer.domElement.addEventListener('pointerdown', press);
  renderer.domElement.addEventListener('pointermove', point);
  renderer.domElement.addEventListener('pointerleave', leave);
  renderer.domElement.addEventListener('pointerup', keep);
  renderer.domElement.addEventListener('webglcontextlost', lost);
  renderer.domElement.addEventListener('pointercancel', cancel);
  renderer.domElement.addEventListener('keydown', key);
  renderer.domElement.addEventListener('blur', leave);
  function dispose() {
    closing = true;
    dropHover();
    cancelAnimationFrame(renderFrame);
    state.unavailable = true;
    stopSizing();
    controls.dispose();

    renderer.domElement.removeEventListener('pointerdown', press);
    renderer.domElement.removeEventListener('pointermove', point);
    renderer.domElement.removeEventListener('pointerleave', leave);
    renderer.domElement.removeEventListener('pointerup', keep);
    renderer.domElement.removeEventListener('webglcontextlost', lost);
    renderer.domElement.removeEventListener('pointercancel', cancel);
    renderer.domElement.removeEventListener('keydown', key);
    renderer.domElement.removeEventListener('blur', leave);
    for (const object of state.bucket)
      object.traverse((mesh: any) => {
        mesh.geometry?.dispose();
        const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
        for (const material of materials)
          if (material && ![state.metal, state.edgeMetal, mapMaterial, referenceMaterial].includes(material))
            material.dispose();
      });
    if (state.grid) {
      state.grid.geometry?.dispose();
      const materials = Array.isArray(state.grid.material) ? state.grid.material : [state.grid.material];
      for (const material of materials) material?.dispose();
    }
    if (state.findings) state.disposeFindings?.(state.findings);
    state.presentation?.dispose();
    state.pending?.dispose();
    state.materials.dispose();
    disposeEnvironment();
    light.dispose();
    mapMaterial.dispose();
    referenceMaterial.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
    renderer.domElement.remove();
  }
  function observeTheme() {
    const apply = () => {
      if (state.unavailable) return;
      clear();
      if (state.paintGrid && state.gridSpan != null) state.paintGrid(state.gridSpan, state.gridZ);
      state.render();
    };
    apply();
    const observer = new MutationObserver(apply);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return () => observer.disconnect();
  }
  function rebuild() {
    if (state.unavailable) return;
    const current = input();
    for (const object of state.bucket) {
      state.scene.remove(object);
      object.traverse((mesh: any) => {
        mesh.geometry?.dispose();
        const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
        for (const material of materials)
          if (
            material &&
            ![state.metal, state.edgeMetal, state.mapMaterial, state.referenceMaterial].includes(material)
          )
            material.dispose();
      });
    }
    state.bucket = [];
    state.colored = undefined;
    state.deformed = [];
    state.markers = [];
    state.peakMarker = undefined;
    state.axes = undefined;
    // A solid still building for an earlier render is dropped when it arrives.
    const generation = (state.generation = (state.generation ?? 0) + 1);
    /** The photographed place arrived: it brings its light, and is centred on the observer. */
    const settled = () => {
      if (state.unavailable) return;
      if (state.presentation?.place?.setting) lightChanged();
      clear();
      redraw();
    };
    const lightChanged = () => {
      state.aimLight();
      centrePlace();
    };
    /** The set around the plate, which follows the metal view: studio or garden, clear colour and grid. */
    state.stage = () => {
      const current = input(),
        metal = current.data.kind === 'geometry' || current.field === 'metal';
      state.presentation?.dispose();
      state.presentation = createPresentation(
        state.scene,
        current.data.width_mm,
        current.data.height_mm,
        current.data.thickness_mm,
        current.scene,
        state.renderer,
        settled,
        siteSet(current),
        resolveGraphicsQuality(current.quality),
      );
      state.setShown = setKey(current);
      clear();
      if (state.grid) state.grid.visible = !metal;
      state.metalShown = metal;
      state.sceneShown = current.scene;
    };
    /** Face colours and material for the current field; the geometry is untouched. */
    state.paint = () => {
      const current = input();
      state.stressField.apply(
        fieldSettings(
          current.data,
          current.field,
          current.colorMaximum,
          current.deflectionMaximum,
          Boolean(current.stressSqrt),
        ),
      );
      if (state.colored) state.colored.material = current.field === 'metal' ? state.metal : state.mapMaterial;
    };
    /** A light whose shadow runs far: the garden's sun at the chosen hour, or the studio's raking key. Its shadow
     * box follows the shadow. False for the neutral studio, whose key keeps a fixed box. */
    state.aimLight = () => {
      const current = input(),
        light = state.scene.children.find((item: THREE.Object3D) => item instanceof THREE.DirectionalLight) as
          | THREE.DirectionalLight
          | undefined;
      const { situation } = current,
        // The hour chosen by the user, or else the sun photographed with the place.
        garden = current.scene === 'garden' || !!situation?.setting.shadow,
        photographed = garden ? undefined : state.presentation?.place?.setting?.sun;
      if (!light || (!garden && !photographed && current.scene !== 'raking')) return false;
      const setting = current.sun,
        position = sunPosition(setting),
        direction: THREE.Vector3 = garden
          ? sunDirection(position, setting.facing)
          : (photographed?.direction ?? light.userData.direction),
        bounds = framedBounds(current),
        floor = floorOf(current);
      const box = new THREE.Box3(new THREE.Vector3(...bounds.min), new THREE.Vector3(...bounds.max));
      // What else stands on the ground casts its shadow too.
      if (situation) {
        if (situation.setting.target !== 'none')
          for (const x of [-300, 300])
            box.expandByPoint(new THREE.Vector3(x, floor + 1750, targetZ(situation.setting)));
      } else if (garden)
        state.presentation?.group.traverse((item: THREE.Object3D) => {
          if (item.userData.role === 'plinth') box.expandByObject(item);
        });
      const frame = shadowFrame(direction, box, floor),
        shadow = light.shadow.camera;
      light.position.copy(frame.center).addScaledVector(direction, frame.distance);
      light.target.position.copy(frame.center);
      shadow.left = frame.left;
      shadow.right = frame.right;
      shadow.bottom = frame.bottom;
      shadow.top = frame.top;
      shadow.near = frame.near;
      shadow.far = frame.far;
      shadow.updateProjectionMatrix();
      light.shadow.needsUpdate = true;
      if (photographed) light.color.copy(photographed.color);
      if (!garden) return true;
      state.presentation?.place?.daylight(position.elevation);
      return true;
    };
    /** Everything sized by the amplified plate: displacement, bounds, clipping, cameras, light and helpers. */
    state.frame = () => {
      const current = input();
      const bounds = deformedBounds(current.data, current.scale);
      const extent = (box: typeof bounds) =>
        Math.max(box.max[0] - box.min[0], box.max[1] - box.min[1], box.max[2] - box.min[2], 1);
      const span = extent(bounds),
        // The light and its shadow also cover the garden's scale references.
        lit = extent(framedBounds(current));
      const influences = deformationInfluences(current.scale),
        box = new THREE.Box3(new THREE.Vector3(...bounds.min), new THREE.Vector3(...bounds.max));
      for (const mesh of state.deformed as THREE.Mesh[]) {
        mesh.morphTargetInfluences = [...influences];
        // three bounds morph targets at unit influence; culling and raycasts need the amplified plate.
        mesh.geometry.boundingBox = box.clone();
        mesh.geometry.boundingSphere = box.getBoundingSphere(new THREE.Sphere());
      }
      const spec = clipSpecification(bounds, current.clipAxis, current.clip);
      state.clipPlane.normal.set(...spec.normal);
      state.clipPlane.constant = spec.constant;
      const garden = !current.situation && current.scene === 'garden',
        // A place reaches the horizon, whatever the size of the part looked at.
        far = current.situation || garden ? Math.max(span * 100, 600_000) : span * 100;
      state.camera.near = current.situation ? 20 : span / (garden ? 200 : 10000);
      state.camera.far = far;
      state.camera.updateProjectionMatrix();
      // Parallel rays aimed down would start under the ground at the bottom of the view: they start behind the camera.
      state.ortho.near = garden ? -100_000 : span / 10000;
      state.ortho.far = garden ? Math.max(span * 100, 100_000) : far;
      state.ortho.updateProjectionMatrix();
      state.controls.minDistance = span * 0.03;
      state.controls.maxDistance = current.situation ? 60_000 : garden ? Math.max(12_000, lit * 4) : span * 15;
      if (garden) centrePlace();
      keepAboveGround();
      const light = state.scene.children.find((item: THREE.Object3D) => item instanceof THREE.DirectionalLight) as
        | THREE.DirectionalLight
        | undefined;
      if (light) light.shadow.normalBias = lit * 0.00005;
      if (light && !state.aimLight()) {
        light.position.copy(light.userData.direction).multiplyScalar(lit * 2.4);
        light.target.position.set(0, 0, 0);
        const shadow = light.shadow.camera;
        shadow.left = shadow.bottom = -lit * 1.2;
        shadow.right = shadow.top = lit * 1.2;
        shadow.near = lit * 0.01;
        shadow.far = lit * 7;
        shadow.updateProjectionMatrix();
        light.shadow.needsUpdate = true;
      }
      for (const marker of state.markers as THREE.Object3D[]) marker.scale.setScalar(span * 0.008);
      if (state.peakMarker) {
        const peak = current.data.peak_normal!;
        const [x, y, z] = peak.position_mm;
        const [ux, uy, uz] = peak.displacement_mm ?? [0, 0, peak.signed_mm];
        state.peakMarker.position.set(
          x - current.data.width_mm / 2 + ux * current.scale,
          y - current.data.height_mm / 2 + uy * current.scale,
          z + uz * current.scale,
        );
        state.peakMarker.scale.setScalar(span * 0.014);
      }
      if (state.axes) {
        state.axes.scale.setScalar(span * 0.13);
        state.axes.position.set(-current.data.width_mm / 2 - span * 0.15, -current.data.height_mm / 2, 0);
        state.axes.visible = !current.situation;
      }
      state.paintGrid?.(span, bounds.min[2]);
      if (state.grid) state.grid.visible = !state.metalShown;
      const frameKey = `${garden}:${current.scale}:${current.data.width_mm}:${current.data.height_mm}:${current.data.thickness_mm}:${current.data.max_displacement_mm ?? ''}:${current.data.triangles?.length ?? 0}`;
      if (current.situation) {
        // Any change of the set or of the observer's place brings the camera back to it.
        state.framed = true;
        stand();
      } else if (state.standing) {
        leaveSituation();
        state.preset(state.lastPreset || initialView);
      } else if (!state.framed || (state.frameKey !== frameKey && !state.userAimed)) {
        state.preset(state.lastPreset || initialView);
        state.framed = true;
      } else state.render();
      state.frameKey = frameKey;
    };
    state.stage();
    state.materials.arris.value = current.data.thickness_mm / 2;
    if (current.data.kind === 'result') {
      // Built once at rest: the amplification, the field and its scale change uniforms, not these buffers.
      const built = resultGeometry(current.data);
      // Coordinates for the metal maps either way, so switching to the metal view needs no rebuild.
      physicalUVs(built.faces, state.materials.tileMm);
      // The edge maps carry the cutting striations and need coordinates along the cut.
      physicalUVs(built.walls, state.materials.tileMm);
      const colored = new THREE.Mesh(built.faces, current.field === 'metal' ? state.metal : state.mapMaterial);
      colored.castShadow = true;
      colored.receiveShadow = false;
      colored.userData.role = 'face';
      state.scene.add(colored);
      state.bucket.push(colored);
      state.colored = colored;
      state.deformed.push(colored);
      const side = new THREE.Mesh(built.walls, state.edgeMetal);
      side.castShadow = true;
      side.receiveShadow = false;
      side.userData.role = 'wall';
      state.scene.add(side);
      state.bucket.push(side);
      state.deformed.push(side);
    } else {
      // Dense motifs take a moment to triangulate: built in a worker, added when ready.
      void cachedSolidGeometryAsync(current.data, buildSolidBuffers)
        .then((geometry) => {
          if (state.unavailable || state.generation !== generation) {
            geometry.dispose();
            return;
          }
          const solid = new THREE.Mesh(physicalUVs(geometry, state.materials.tileMm), [state.metal, state.edgeMetal]);
          solid.castShadow = true;
          solid.receiveShadow = false;
          solid.userData.role = 'solid';
          state.scene.add(solid);
          state.bucket.push(solid);
          state.render();
          reportRendered();
        })
        .catch((err: unknown) => {
          if (state.unavailable || state.generation !== generation) return;
          const message = errorMessage(err);
          setFailure(`Construction 3D impossible : ${message}`);
          recordDebug('error', `Construction 3D impossible : ${message}`);
        });
    }
    const axes = new THREE.AxesHelper(1);
    state.scene.add(axes);
    state.bucket.push(axes);
    state.axes = axes;
    state.paint();
    state.frame();
    function reportRendered() {
      if (isTauri())
        void reportViewerDiagnostic({
          status: 'rendered',
          triangles: state.renderer.info.render.triangles,
          kind: current.data.kind,
          solver: current.data.solver ?? null,
        });
    }
    state.afterRender = current.data.kind === 'result' ? reportRendered : undefined;
  }
  function showWire(wire: boolean) {
    if (state.unavailable || !wire || !state.colored) return;
    // The face buffers drawn as edges, so the wireframe follows the amplification without rebuilding the scene.
    const mat = new THREE.MeshBasicMaterial({ color: '#263644', transparent: true, opacity: 0.24, wireframe: true });
    const lines = new THREE.Mesh(state.colored.geometry, mat);
    lines.morphTargetInfluences = [...deformationInfluences(input().scale)];
    state.scene.add(lines);
    state.deformed.push(lines);
    state.render();
    return () => {
      state.scene.remove(lines);
      state.deformed = state.deformed.filter((item: THREE.Mesh) => item !== lines);
      mat.dispose();
      if (!state.unavailable) state.render();
    };
  }
  function showReference(data: ViewData, reference: boolean) {
    if (state.unavailable || !reference || data.kind !== 'result') return;
    let active = true;
    let group: THREE.Group | null = null;
    let disposeRef: ((g: THREE.Group, mat: THREE.Material) => void) | null = null;
    void import('./loadOverlayGroup').then(({ createReferenceOverlayGroup, disposeReferenceOverlayGroup }) => {
      if (!active || state.unavailable) return;
      group = createReferenceOverlayGroup(data, state.referenceMaterial);
      disposeRef = disposeReferenceOverlayGroup;
      state.scene.add(group);
      state.render();
    });
    return () => {
      active = false;
      if (group) {
        state.scene.remove(group);
        disposeRef?.(group, state.referenceMaterial);
        if (!state.unavailable) state.render();
      }
    };
  }
  function showLoads(data: ViewData, showLoads: boolean) {
    if (state.unavailable || !showLoads || data.kind !== 'result') return;
    let active = true;
    let builtGroup: THREE.Group | null = null;
    let disposeOverlay: ((group: THREE.Group) => void) | null = null;
    void import('./loadOverlayGroup').then(({ createLoadOverlayGroup, disposeLoadOverlayGroup }) => {
      if (!active || state.unavailable) return;
      const built = createLoadOverlayGroup(data);
      if (!built) return;
      builtGroup = built.group;
      disposeOverlay = disposeLoadOverlayGroup;
      state.markers = built.markers;
      state.peakMarker = built.peakMarker;
      state.scene.add(built.group);
      state.frame?.();
    });
    return () => {
      active = false;
      if (builtGroup) {
        state.scene.remove(builtGroup);
        state.markers = [];
        state.peakMarker = undefined;
        disposeOverlay?.(builtGroup);
        if (!state.unavailable) state.render();
      }
    };
  }
  /** The scene takes a new finish: the meshes keep their buffers and only change materials. */
  function wear(next: ReturnType<typeof createMetalMaterials>, appearance: MaterialAppearance) {
    const previous: ReturnType<typeof createMetalMaterials> = state.materials;
    const swap = (material: THREE.Material) =>
      material === previous.face ? next.face : material === previous.edge ? next.edge : material;
    for (const object of state.bucket)
      object.traverse((mesh: any) => {
        if (!mesh.isMesh) return;
        if (next.tileMm !== previous.tileMm && ['face', 'wall', 'solid'].includes(mesh.userData.role))
          physicalUVs(mesh.geometry, next.tileMm);
        mesh.material = Array.isArray(mesh.material) ? mesh.material.map(swap) : swap(mesh.material);
      });
    state.materials = next;
    state.metal = next.face;
    state.edgeMetal = next.edge;
    next.arris.value = previous.arris.value;
    state.worn = appearance;
    state.wornKey = materialKey(appearance);
    return previous;
  }
  function setAppearance(appearance: MaterialAppearance) {
    if (!state?.stage || state.unavailable) return;
    const key = materialKey(appearance);
    let previous: ReturnType<typeof createMetalMaterials> | undefined;
    if (key !== state.appearanceKey) {
      state.appearanceKey = key;
      // A finish still being composed is no longer the one asked for.
      state.pending?.dispose();
      state.pending = undefined;
      setComposing?.(undefined);
      if (key !== state.wornKey) {
        const { maxAnisotropy, noTile } = profileNow();
        const next = createMetalMaterials(
          appearance,
          state.clipPlane,
          Math.min(maxAnisotropy, state.renderer.capabilities.getMaxAnisotropy()),
          undefined,
          redraw,
          noTile,
        );
        if (appearance.preset === state.worn.preset) {
          // Another stage of the same finish: the one shown stays until the next is composed, so an evolution runs
          // from stage to stage without the computed maps in between.
          state.pending = next;
          setComposing?.(state.worn);
          void next.scanned.then(() => {
            if (state.pending !== next || state.unavailable) return;
            state.pending = undefined;
            const worn = wear(next, appearance);
            state.render();
            worn.dispose();
            setComposing?.(undefined);
          });
        } else previous = wear(next, appearance);
      }
    }
    if (input().scene !== state.sceneShown) {
      state.stage();
      state.frame();
    } else if (previous) state.render();
    // Released after the first frame with the new materials, so their shared shader program stays compiled.
    previous?.dispose();
  }
  function paintField() {
    if (!state?.paint || state.unavailable) return;
    state.paint();
    const current = input(),
      metal = current.data.kind === 'geometry' || current.field === 'metal';
    // Entering or leaving the metal view changes the set, and the garden widens the framed scene.
    if (metal !== state.metalShown || current.scene !== state.sceneShown) {
      state.stage();
      state.frame();
    } else state.render();
  }
  /** The observer moved, or something around the panel changed. */
  function setSituation() {
    if (!state?.frame || state.unavailable) return;
    const current = input();
    if (current.scene !== state.sceneShown || setKey(current) !== state.setShown) state.stage();
    state.frame();
  }
  function frame() {
    if (!state?.frame || state.unavailable) return;
    state.frame();
  }
  function markFindings(
    data: ViewData,
    findings: readonly SceneFinding[] | undefined,
    selectedFinding: SceneFinding | null | undefined,
    scale: number,
  ) {
    if (state.unavailable) return;
    let active = true;
    if (state.findings) {
      state.scene.remove(state.findings);
      state.disposeFindings?.(state.findings);
      state.findings = undefined;
    }
    if (findings?.length) {
      void import('./findingSprites').then(({ createFindingSprites, disposeFindingSprites }) => {
        if (!active || state.unavailable) return;
        state.disposeFindings = disposeFindingSprites;
        state.findings = createFindingSprites(data, findings, selectedFinding, scale);
        state.scene.add(state.findings);
        state.render();
      });
    } else {
      state.render();
    }
    return () => {
      active = false;
    };
  }
  function setClip() {
    if (state.unavailable) return;
    const current = input();
    const bounds = deformedBounds(current.data, current.scale);
    const spec = clipSpecification(bounds, current.clipAxis, current.clip);
    state.clipPlane.normal.set(...spec.normal);
    state.clipPlane.constant = spec.constant;
    state.render();
  }
  function setProjection(projection: Projection) {
    if (state.unavailable) return;
    const previous = state.active,
      next = projection === 'orthographic' ? state.ortho : state.camera;
    next.position.copy(previous.position);
    next.up.copy(previous.up);
    state.active = next;
    state.controls.object = next;
    if (next === state.ortho) state.fitOrtho();
    state.controls.update();
    state.render();
    if (!applying && input().onCamera) {
      const cam = state.active;
      input().onCamera?.({
        position: [cam.position.x, cam.position.y, cam.position.z],
        target: [state.controls.target.x, state.controls.target.y, state.controls.target.z],
        up: [cam.up.x, cam.up.y, cam.up.z],
      });
    }
    try {
      preferencesStorage.setItem(
        'oxypanel.view3d',
        serializeViewPreference({ projection, view: state.lastPreset || 'iso' }),
      );
    } catch {
      /* navigation privée */
    }
  }
  function syncCamera(camera: SharedCamera | null | undefined, viewId: string) {
    if (state.unavailable || !camera || camera.owner === viewId || input().situation?.photo) return;
    applying = true;
    state.active.position.set(...camera.position);
    state.controls.maxPolarAngle = Math.PI;
    if (camera.up) state.active.up.set(...camera.up);
    state.controls.target.set(...camera.target);
    if (state.active === state.ortho) state.fitOrtho();
    state.controls.update();
    applying = false;
    state.render();
  }

  return {
    dispose,
    observeTheme,
    applyQuality,
    rebuild,
    showWire,
    showReference,
    showLoads,
    setAppearance,
    setSituation,
    paintField,
    frame,
    markFindings,
    setClip,
    setProjection,
    syncCamera,
    aimSun() {
      if (!state.unavailable && state.sceneShown !== 'raking' && state.aimLight?.()) state.render();
    },
    resetProbe() {
      state.cancelProbeGesture?.();
    },
    camera(view: string) {
      if (!state.unavailable) actions.camera(view);
    },
    zoom(factor: number) {
      if (!state.unavailable && !input().situation?.photo) actions.zoom(factor);
    },
    capture() {
      if (state.unavailable) return;
      renderer.render(scene, state.active);
      return renderer.domElement;
    },
  };
}
