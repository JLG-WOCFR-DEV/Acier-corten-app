import { observeCanvasSize } from './observeCanvasSize';
import {
  detectWebglRendererName,
  resolveGraphicsProfile,
  type GraphicsProfile,
  type GraphicsQualityMode,
} from './graphicsQuality';
import { preferencesStorage } from '../services/preferencesStore';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { isNativeDesktop as isTauri, reportViewerDiagnostic } from '../services/desktopService';
import { type ViewData } from '../plateGeometry';
import { createFieldMaterial } from './fieldMaterial';
import {
  createProbeGesture,
  deformedBounds,
  firstVisibleHit,
  formatProbe,
  formatSurface,
  parseViewPreference,
  probeFromVertices,
  serializeViewPreference,
  viewPose,
} from '../inspection';
import { recordDebug } from '../debugLog';
import { WEBGL_LOST, WEBGL_UNAVAILABLE } from '../sessionState';
import { resolvedSceneTheme, sceneChrome } from '../view3dChrome';
import { serializeAppearance, type MaterialAppearance } from '../materialAppearance';
import { createMetalMaterials, createStudioEnvironment } from '../metalRendering';
import { gardenBounds } from './presentation';
import type { RefObject } from 'react';
import type { ViewName } from '../inspection';
/** What the camera frames: the plate, plus the posts and figure of the garden scene. */
export const framedBounds = (current: { data: ViewData; scale: number; garden?: boolean }) =>
  gardenBounds(deformedBounds(current.data, current.scale), current.data, !!current.garden);

type Tuple = [number, number, number];
type SceneBindings = {
  host: RefObject<HTMLDivElement | null>;
  gfx: RefObject<any>;
  latest: RefObject<any>;
  actions: RefObject<{ camera: (view: string) => void; zoom: (factor: number) => void } | undefined>;
  applying: RefObject<boolean>;
  cameraSink: RefObject<((pose: { position: Tuple; target: Tuple; up: Tuple }) => void) | undefined>;
  aimSink: RefObject<(view: ViewName) => void>;
  preference: RefObject<ReturnType<typeof parseViewPreference>>;
  projectionRef: RefObject<'perspective' | 'orthographic'>;
  appearanceRef: RefObject<MaterialAppearance>;
  qualityRef: RefObject<GraphicsQualityMode>;
  onGpuDetected?: () => void;
  onWebglUnavailable: (() => void) | undefined;
  setFailure: (message: string) => void;
  setHover: (message: string) => void;
  setProbe: (message: string) => void;
};
export function mountPlateScene({
  host,
  gfx,
  latest,
  actions,
  applying,
  cameraSink,
  aimSink,
  preference,
  projectionRef,
  appearanceRef,
  qualityRef,
  onGpuDetected,
  onWebglUnavailable,
  setFailure,
  setHover,
  setProbe,
}: SceneBindings) {
  const el = host.current!;
  setFailure('');
  const initialProfile = resolveGraphicsProfile(qualityRef.current);
  let renderer: THREE.WebGLRenderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: initialProfile.antialias, alpha: false });
  } catch {
    setFailure(WEBGL_UNAVAILABLE);
    onWebglUnavailable?.();
    recordDebug('error', WEBGL_UNAVAILABLE);
    if (isTauri()) void reportViewerDiagnostic({ status: 'webgl_unavailable' });
    return;
  }
  const gpu = detectWebglRendererName(renderer);
  if (gpu) onGpuDetected?.();
  recordDebug('graphics', `Rendu ${gpu ?? 'WebGL 2'}`);
  const profile = resolveGraphicsProfile(qualityRef.current);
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
  renderer.domElement.setAttribute(
    'aria-label',
    'Tôle en 3D : glisser pour tourner, molette pour zoomer, clic pour sonder',
  );
  renderer.domElement.tabIndex = 0;
  const scene = new THREE.Scene(),
    viewCamera = new THREE.PerspectiveCamera(36, 1, 0.01, 100000),
    ortho = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 100000);
  const controls = new OrbitControls(viewCamera, renderer.domElement);
  controls.enableDamping = false;
  const clipPlane = new THREE.Plane(new THREE.Vector3(0, 0, -1), 1e6);
  const materials = createMetalMaterials(
    appearanceRef.current,
    clipPlane,
    Math.min(profile.maxAnisotropy, renderer.capabilities.getMaxAnisotropy()),
    undefined,
    () => gfx.current?.render?.(),
    profile.noTile,
  );
  const metal = materials.face,
    edgeMetal = materials.edge;
  const disposeEnvironment = createStudioEnvironment(renderer, scene, () => gfx.current?.render?.());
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
  const initShadowSize = profile.shadows ? 1024 : profile.shadowMapSize;
  light.shadow.mapSize.set(initShadowSize, initShadowSize);
  light.shadow.bias = -0.00005;
  scene.add(light);
  scene.add(light.target);
  const state: any = {
    renderer,
    scene,
    camera: viewCamera,
    ortho,
    controls,
    metal,
    edgeMetal,
    materials,
    appearanceKey: serializeAppearance(appearanceRef.current),
    mapMaterial,
    stressField,
    referenceMaterial,
    clipPlane,
    bucket: [],
    colored: undefined,
    framed: false,
    active: viewCamera,
    userAimed: false,
    lastPreset: preference.current.view,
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
  gfx.current = state;
  function publish() {
    if (state.unavailable || applying.current || !cameraSink.current) return;
    const cam = state.active;
    cameraSink.current({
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
    const current = latest.current,
      aspect = Math.max(0.25, el.clientWidth / Math.max(1, el.clientHeight));
    const pose = viewPose(view, framedBounds(current), aspect);
    const cam = state.active;
    applying.current = true;
    cam.up.set(...pose.up);
    cam.position.set(...pose.position);
    controls.target.set(...pose.target);
    state.lastPreset = pose.view;
    aimSink.current(pose.view);
    state.userAimed = false;
    if (cam === ortho) fitOrtho();
    controls.update();
    applying.current = false;
    state.render();
    publish();
    try {
      preferencesStorage.setItem(
        'oxypanel.view3d',
        serializeViewPreference({ projection: projectionRef.current, view: pose.view }),
      );
    } catch {
      /* navigation privée */
    }
  }
  actions.current = {
    camera: preset,
    zoom: (factor) => {
      const cam = state.active;
      cam.position.sub(controls.target).multiplyScalar(factor).add(controls.target);
      if (cam === ortho) fitOrtho();
      controls.update();
      state.render();
      publish();
    },
  };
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
    grid.visible = latest.current.data.kind === 'result' && latest.current.field !== 'metal';
  };
  state.applyQuality = (next: GraphicsProfile) => {
    if (state.unavailable) return;
    renderer.shadowMap.enabled = next.shadows;
    light.castShadow = next.shadows;
    const targetShadowSize = next.shadows ? (state.presentation ? 2048 : 1024) : next.shadowMapSize;
    if (light.shadow.mapSize.x !== targetShadowSize || !next.shadows) {
      light.shadow.mapSize.set(targetShadowSize, targetShadowSize);
      light.shadow.map?.dispose();
      light.shadow.map = null;
    }
    light.shadow.needsUpdate = next.shadows;
    renderer.shadowMap.needsUpdate = true;
    state.materials?.setNoTile?.(next.noTile);
    const ratio = Math.min(globalThis.devicePixelRatio || 1, next.maxPixelRatio);
    if (renderer.getPixelRatio() !== ratio) renderer.setPixelRatio(ratio);
    if (el.clientWidth && el.clientHeight) renderer.setSize(el.clientWidth, el.clientHeight, false);
    state.render();
  };
  let orbiting = false;
  let hoverFrame = 0;
  let hoverTimer: ReturnType<typeof setTimeout> | 0 = 0;
  let lastHoverAt = 0;
  const HOVER_INTERVAL_MS = 48;
  const clearHover = () => {
    cancelAnimationFrame(hoverFrame);
    if (hoverTimer) {
      clearTimeout(hoverTimer);
      hoverTimer = 0;
    }
  };
  controls.addEventListener('start', () => {
    orbiting = true;
    clearHover();
    state.userAimed = true;
  });
  controls.addEventListener('end', () => {
    orbiting = false;
  });
  controls.addEventListener('change', () => {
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
      cancelAnimationFrame(renderFrame);
      draw();
    },
    () => resolveGraphicsProfile(qualityRef.current).maxPixelRatio,
  );
  const ray = new THREE.Raycaster(),
    mouse = new THREE.Vector2(),
    meshBox = new THREE.Box3(),
    vA = new THREE.Vector3(),
    vB = new THREE.Vector3(),
    vC = new THREE.Vector3(),
    weights = new THREE.Vector3();
  const gesture = createProbeGesture((x, y) => {
    const finding = pickFinding(x, y);
    if (finding) latest.current.onSelectFinding?.(finding);
    else setProbe(sample(x, y));
  });
  state.cancelProbeGesture = gesture.cancel;
  function point(event: PointerEvent) {
    gesture.move(event);
    if (event.buttons || orbiting) return;
    const clientX = event.clientX,
      clientY = event.clientY;
    const run = () => {
      hoverTimer = 0;
      lastHoverAt = performance.now();
      cancelAnimationFrame(hoverFrame);
      hoverFrame = requestAnimationFrame(() => setHover(sample(clientX, clientY)));
    };
    if (hoverTimer) clearTimeout(hoverTimer);
    const wait = HOVER_INTERVAL_MS - (performance.now() - lastHoverAt);
    if (wait <= 0) run();
    else hoverTimer = setTimeout(run, wait);
  }
  function pickFinding(clientX: number, clientY: number) {
    const rect = renderer.domElement.getBoundingClientRect();
    if (!state.findings || !latest.current.onSelectFinding || !rect.width || !rect.height) return undefined;
    mouse.set(((clientX - rect.left) / rect.width) * 2 - 1, (-(clientY - rect.top) / rect.height) * 2 + 1);
    ray.setFromCamera(mouse, state.active);
    return ray.intersectObjects(state.findings.children, false)[0]?.object.userData.finding;
  }
  function sample(clientX: number, clientY: number) {
    const current = latest.current,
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
    const meshes: THREE.Mesh[] = [];
    for (const object of state.bucket) {
      if (
        !(object instanceof THREE.Mesh) ||
        (object.userData.role !== 'face' && object.userData.role !== 'wall' && object.userData.role !== 'solid')
      )
        continue;
      if (!object.geometry.boundingBox) object.geometry.computeBoundingBox();
      if (!object.geometry.boundingBox) continue;
      meshBox.copy(object.geometry.boundingBox).applyMatrix4(object.matrixWorld);
      if (ray.ray.intersectsBox(meshBox)) meshes.push(object);
    }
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
    clearHover();
    gesture.press(event);
  }
  function keep(event: PointerEvent) {
    clearHover();
    gesture.release(event);
  }
  function cancel() {
    clearHover();
    gesture.cancel();
    setHover('');
  }
  let closing = false;
  const leave = () => {
      clearHover();
      setHover('');
    },
    lost = (event: Event) => {
      if (closing) return;
      state.unavailable = true;
      actions.current = undefined;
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
  return () => {
    closing = true;
    clearHover();
    cancelAnimationFrame(renderFrame);
    state.unavailable = true;
    stopSizing();
    controls.dispose();
    actions.current = undefined;
    gfx.current = null;
    renderer.domElement.removeEventListener('pointerdown', press);
    renderer.domElement.removeEventListener('pointermove', point);
    renderer.domElement.removeEventListener('pointerleave', leave);
    renderer.domElement.removeEventListener('pointerup', keep);
    renderer.domElement.removeEventListener('webglcontextlost', lost);
    renderer.domElement.removeEventListener('pointercancel', cancel);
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
    state.materials.dispose();
    disposeEnvironment();
    light.dispose();
    mapMaterial.dispose();
    referenceMaterial.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
    renderer.domElement.remove();
  };
}
