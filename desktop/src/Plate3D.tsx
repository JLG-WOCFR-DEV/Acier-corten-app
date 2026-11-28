import { observeCanvasSize } from './view3d/observeCanvasSize';
import { errorMessage } from './actionableError';
import { preferencesStorage } from './services/preferencesStore';
import { lazy, Suspense, useEffect, useMemo, useRef, useState, type CSSProperties } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { isNativeDesktop as isTauri, reportViewerDiagnostic } from './services/desktopService';
import {
  type ViewData,
  cachedSolidGeometryAsync,
  deformationInfluences,
  resultGeometry,
  legendGradient,
  ratioGradient,
} from './plateGeometry';
import { buildSolidBuffers } from './solidBuilder';
import { createFieldMaterial, fieldSettings } from './view3d/fieldMaterial';
import {
  type Axis,
  clipSpecification,
  createProbeGesture,
  deformedBounds,
  firstVisibleHit,
  formatProbe,
  formatSurface,
  numericalLabel,
  parseViewPreference,
  probeFromVertices,
  serializeViewPreference,
  viewPose,
} from './inspection';
import { recordDebug } from './debugLog';
import { WEBGL_LOST, WEBGL_UNAVAILABLE } from './sessionState';
const AssessmentCard = lazy(() => import('./ModelAssessment'));
import { supportNames } from './loadOverlay';
import { amplificationCaption, fieldNotice, resolvedSceneTheme, sceneChrome } from './view3dChrome';
import {
  appearanceKey,
  appearanceCaption,
  defaultAppearance,
  exposes,
  materialPreset,
  parseAppearance,
  projectAppearance,
  serializeAppearance,
  type MaterialAppearance,
} from './materialAppearance';
import { createMetalMaterials, createStudioEnvironment, physicalUVs } from './metalRendering';
import './view3d.css';
const AppearancePanel = lazy(() =>
  import('./view3d/AppearancePanel').then((module) => ({ default: module.AppearancePanel })),
);
import { createPresentation, gardenBounds } from './view3d/presentation';
import {
  parseSun,
  serializeSun,
  shadowFrame,
  sunDirection,
  sunKey,
  sunlight,
  sunPosition,
  type SunSetting,
} from './view3d/sun';
import { OrientationControls } from './view3d/OrientationControls';
import { View3DStats, fmt } from './view3d/View3DStats';
const WorkshopBending = lazy(() => import('./WorkshopBending'));
import type { BendingProject } from './bendingDossier';

export type SharedCamera = {
  revision: number;
  owner: string;
  position: [number, number, number];
  target: [number, number, number];
  up?: [number, number, number];
};
type Props = {
  bendingProject?: BendingProject;
  data: ViewData;
  unsaved: boolean;
  materialName?: string;
  /** Grade of the project, which proposes the material shown. */
  materialGrade?: string | null;
  showContextWarning?: boolean;
  colorMaximum?: number | null;
  deflectionMaximum?: number;
  amplification?: number;
  onAmplification?: (value: number) => void;
  fieldValue?: string;
  onField?: (value: string) => void;
  camera?: SharedCamera | null;
  onCamera?: (pose: {
    position: [number, number, number];
    target: [number, number, number];
    up: [number, number, number];
  }) => void;
  viewId?: string;
  yieldComparison?: boolean;
  onExit?: () => void;
  startTextured?: boolean;
  initialField?: 'stress' | 'deflection';
  initialView?: 'front' | 'iso' | 'flat';
  onWebglUnavailable?: () => void;
  /** Report findings drawn as numbered discs, as on the 2D drawing; a tap on one selects it. */
  findings?: readonly Finding[];
  selectedFinding?: Finding | null;
  onSelectFinding?: (finding: Finding) => void;
};
type Finding = { position_mm?: unknown; [key: string]: unknown };
const storedView = () => {
  try {
    return parseViewPreference(preferencesStorage.getItem('oxypanel.view3d'));
  } catch {
    return parseViewPreference(null);
  }
};

/** What the camera frames: the plate, plus the posts and figure of the garden scene. */
const framedBounds = (current: { data: ViewData; scale: number; garden?: boolean }) =>
  gardenBounds(deformedBounds(current.data, current.scale), current.data, !!current.garden);

const storedSun = () => {
  try {
    return parseSun(preferencesStorage.getItem(sunKey));
  } catch {
    return parseSun(null);
  }
};

const storedAppearance = () => {
  try {
    return parseAppearance(preferencesStorage.getItem(appearanceKey));
  } catch {
    return { ...defaultAppearance };
  }
};

export default function Plate3D({
  bendingProject,
  data,
  unsaved,
  materialName = '',
  materialGrade,
  showContextWarning = true,
  colorMaximum = null,
  deflectionMaximum,
  amplification,
  onAmplification,
  fieldValue,
  onField,
  camera,
  onCamera,
  viewId = 'solo',
  yieldComparison = true,
  onExit,
  initialView,
  initialField,
  startTextured = false,
  onWebglUnavailable,
  findings,
  selectedFinding,
  onSelectFinding,
}: Props) {
  const host = useRef<HTMLDivElement>(null),
    actions = useRef<{ camera: (view: string) => void; zoom: (factor: number) => void } | undefined>(undefined);
  const gfx = useRef<any>(null),
    applying = useRef(false),
    cameraSink = useRef(onCamera);
  cameraSink.current = onCamera;
  const preference = useRef({ ...storedView(), ...(initialView ? { view: initialView } : {}) });
  const projectionRef = useRef(preference.current.projection);
  const [aimed, setAimed] = useState(preference.current.view);
  const aimSink = useRef(setAimed);
  aimSink.current = setAimed;
  const [choice, setAppearance] = useState<MaterialAppearance>(storedAppearance);
  const appearance = useMemo(() => projectAppearance(choice, materialGrade), [choice, materialGrade]);
  const [bendingOpen, setBendingOpen] = useState(false);
  const [captureError, setCaptureError] = useState('');
  const appearanceRef = useRef(appearance);
  appearanceRef.current = appearance;
  // Kept apart from the appearance: moving the sun only moves the light, it rebuilds nothing.
  const [sun, setSun] = useState<SunSetting>(storedSun);
  const sunRef = useRef(sun);
  sunRef.current = sun;
  const [debug, setDebug] = useState(!startTextured);
  const switchable = data.kind === 'result' && !onField && fieldValue === undefined;
  const textured = switchable && !debug;
  const [loadsEnabled, setShowLoads] = useState(true);
  const showLoads = !textured && loadsEnabled;
  const [wireEnabled, setWire] = useState(false),
    [fieldState, setFieldState] = useState<string>(initialField ?? 'stress'),
    [scaleState, setScaleState] = useState(0),
    [hover, setHover] = useState(''),
    [failure, setFailure] = useState(''),
    [projection, setProjection] = useState<'perspective' | 'orthographic'>(preference.current.projection),
    [clipSetting, setClip] = useState(1),
    [clipAxis, setClipAxis] = useState<Axis>('z'),
    [referenceEnabled, setReference] = useState(false),
    [probe, setProbe] = useState('');
  const wire = !textured && wireEnabled;
  const reference = !textured && referenceEnabled;
  const clip = textured ? 1 : clipSetting;
  const requestedField = textured ? 'metal' : (fieldValue ?? fieldState);
  const field = requestedField === 'deflection' && !data.peak_normal ? 'stress' : requestedField,
    scale = textured ? 0 : (amplification ?? scaleState);
  const setField = (value: string) => {
    if (onField) onField(value);
    else setFieldState(value);
  };
  const setScale = (value: number) => {
    if (onAmplification) onAmplification(value);
    else setScaleState(value);
  };
  const metalVisible = data.kind === 'geometry' || field === 'metal';
  const renderedAppearance = { ...appearance, scene: metalVisible ? appearance.scene : 'studio' };
  const yieldAllowed = yieldComparison && data.model_assessment?.yield.ratio != null;
  projectionRef.current = projection;
  const latest = useRef<any>({
    data,
    field: 'stress',
    scale: 0,
    colorMaximum,
    deflectionMaximum,
    clip: 1,
    clipAxis: 'z' as Axis,
    reference: false,
  });
  latest.current = {
    data,
    field: field === 'yield' && !yieldAllowed ? 'stress' : field,
    scale,
    colorMaximum,
    deflectionMaximum,
    clip,
    clipAxis,
    reference,
    onSelectFinding,
    garden: metalVisible && appearance.scene === 'garden',
  };
  useEffect(() => {
    if (amplification === undefined) setScaleState(0);
    setHover('');
  }, [data, amplification]);
  useEffect(() => {
    setProbe('');
    setHover('');
    gfx.current?.cancelProbeGesture?.();
  }, [data, clip, clipAxis, scale]);
  useEffect(() => {
    const el = host.current!;
    setFailure('');
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    } catch {
      setFailure(WEBGL_UNAVAILABLE);
      onWebglUnavailable?.();
      recordDebug('error', WEBGL_UNAVAILABLE);
      if (isTauri()) void reportViewerDiagnostic({ status: 'webgl_unavailable' });
      return;
    }
    try {
      const gl = renderer.getContext();
      const info = gl.getExtension('WEBGL_debug_renderer_info');
      const gpu = info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) : 'WebGL 2';
      recordDebug('graphics', `Rendu ${gpu}`);
    } catch {
      recordDebug('graphics', 'Rendu WebGL 2');
    }
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    // Neutral keeps the hues of the photographed finishes; ACES pushed rust towards pink.
    renderer.toneMapping = THREE.NeutralToneMapping;
    renderer.toneMappingExposure = 1;
    renderer.shadowMap.enabled = true;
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
      renderer.capabilities.getMaxAnisotropy(),
      undefined,
      () => gfx.current?.render?.(),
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
    light.castShadow = true;
    light.shadow.mapSize.set(1024, 1024);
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
    controls.addEventListener('start', () => {
      state.userAimed = true;
    });
    controls.addEventListener('change', () => {
      state.render();
      publish();
    });
    const stopSizing = observeCanvasSize(el, (w, h, ratio) => {
      if (renderer.getPixelRatio() !== ratio) renderer.setPixelRatio(ratio);
      renderer.setSize(w, h, false);
      viewCamera.aspect = w / h;
      viewCamera.updateProjectionMatrix();
      if (state.active === ortho) fitOrtho();
      cancelAnimationFrame(renderFrame);
      draw();
    });
    const ray = new THREE.Raycaster(),
      mouse = new THREE.Vector2();
    const gesture = createProbeGesture((x, y) => {
      const finding = pickFinding(x, y);
      if (finding) latest.current.onSelectFinding?.(finding);
      else setProbe(sample(x, y));
    });
    state.cancelProbeGesture = gesture.cancel;
    let hoverFrame = 0;
    function point(event: PointerEvent) {
      gesture.move(event);
      if (event.buttons) return;
      const clientX = event.clientX,
        clientY = event.clientY;
      cancelAnimationFrame(hoverFrame);
      hoverFrame = requestAnimationFrame(() => setHover(sample(clientX, clientY)));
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
      const meshes = state.bucket.filter(
        (object: THREE.Object3D) =>
          object instanceof THREE.Mesh &&
          (object.userData.role === 'face' || object.userData.role === 'wall' || object.userData.role === 'solid'),
      );
      const spec = {
        normal: [state.clipPlane.normal.x, state.clipPlane.normal.y, state.clipPlane.normal.z] as [
          number,
          number,
          number,
        ],
        constant: state.clipPlane.constant,
      };
      const hit = firstVisibleHit(ray.intersectObjects(meshes, false), spec) as
        THREE.Intersection<THREE.Mesh> | undefined;
      if (!hit?.face || !hit.object.userData.role) return absent;
      if (hit.object.userData.role !== 'face' || !colored)
        return formatSurface(hit.object.userData.role === 'wall' ? 'wall' : 'geometry');
      const geometry = colored.geometry,
        face = hit.face;
      // The amplified corners, as drawn and as hit: the displacement is a morph target.
      const a = colored.getVertexPosition(face.a, new THREE.Vector3()),
        b = colored.getVertexPosition(face.b, new THREE.Vector3()),
        c = colored.getVertexPosition(face.c, new THREE.Vector3()),
        weights = new THREE.Vector3();
      THREE.Triangle.getBarycoord(hit.point, a, b, c, weights);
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
      cancelAnimationFrame(hoverFrame);
      gesture.press(event);
    }
    function keep(event: PointerEvent) {
      cancelAnimationFrame(hoverFrame);
      gesture.release(event);
    }
    function cancel() {
      cancelAnimationFrame(hoverFrame);
      gesture.cancel();
      setHover('');
    }
    let closing = false;
    const leave = () => {
        cancelAnimationFrame(hoverFrame);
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
      cancelAnimationFrame(hoverFrame);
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
  }, []);
  useEffect(() => {
    const apply = () => {
      const state = gfx.current;
      if (!state || state.unavailable) return;
      const chrome = sceneChrome(resolvedSceneTheme(document.documentElement.className));
      const metalVisible = latest.current.field === 'metal' || latest.current.data.kind === 'geometry';
      state.renderer.setClearColor(
        metalVisible ? (appearanceRef.current.scene === 'garden' ? '#dce5e1' : '#efefef') : chrome.clear,
      );
      if (state.paintGrid && state.gridSpan != null) state.paintGrid(state.gridSpan, state.gridZ);
      state.render();
    };
    apply();
    const observer = new MutationObserver(apply);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    const state = gfx.current;
    if (!state || state.unavailable) return;
    const current = latest.current;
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
    /** The set around the plate, which follows the metal view: studio or garden, clear colour and grid. */
    state.stage = () => {
      const current = latest.current,
        metal = current.data.kind === 'geometry' || current.field === 'metal';
      state.presentation?.dispose();
      state.presentation = createPresentation(
        state.scene,
        current.data.width_mm,
        current.data.height_mm,
        current.data.thickness_mm,
        !!current.garden,
        state.renderer,
        () => state.render(),
      );
      state.renderer.setClearColor(
        metal
          ? current.garden
            ? '#dce5e1'
            : '#efefef'
          : sceneChrome(resolvedSceneTheme(document.documentElement.className)).clear,
      );
      if (state.grid) state.grid.visible = !metal;
      // The garden's sun intensity at full daylight, before aimSun scales it with the elevation.
      state.gardenSun = state.scene.children.find(
        (item: THREE.Object3D) => item instanceof THREE.DirectionalLight,
      )?.intensity;
      state.metalShown = metal;
      state.gardenShown = !!current.garden;
    };
    /** Face colours and material for the current field; the geometry is untouched. */
    state.paint = () => {
      const current = latest.current;
      state.stressField.apply(
        fieldSettings(current.data, current.field, current.colorMaximum, current.deflectionMaximum),
      );
      if (state.colored) state.colored.material = current.field === 'metal' ? state.metal : state.mapMaterial;
    };
    /** In the garden, the light is the sun of the chosen hour, month and facing; false elsewhere. */
    state.aimSun = () => {
      const current = latest.current,
        light = state.scene.children.find((item: THREE.Object3D) => item instanceof THREE.DirectionalLight) as
          THREE.DirectionalLight | undefined;
      if (!light || !current.garden) return false;
      const setting = sunRef.current,
        position = sunPosition(setting),
        direction = sunDirection(position, setting.facing),
        bounds = framedBounds(current),
        span = Math.max(current.data.width_mm, current.data.height_mm, 1),
        floor = -current.data.height_mm / 2;
      // The framed scene and the shrubs behind it, which also cast shadows.
      const box = new THREE.Box3(new THREE.Vector3(...bounds.min), new THREE.Vector3(...bounds.max)).union(
        new THREE.Box3(
          new THREE.Vector3(-1.1 * span, floor, -0.65 * span),
          new THREE.Vector3(1.1 * span, floor + 0.5 * span, 0),
        ),
      );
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
      const daylight = sunlight(position.elevation);
      light.color.copy(daylight.color);
      light.intensity = state.gardenSun * daylight.scale;
      state.presentation?.sky?.material.uniforms.sun.value.copy(direction);
      return true;
    };
    /** Everything sized by the amplified plate: displacement, bounds, clipping, cameras, light and helpers. */
    state.frame = () => {
      const current = latest.current;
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
      state.camera.near = span / 10000;
      state.camera.far = span * 100;
      state.camera.updateProjectionMatrix();
      state.ortho.near = span / 10000;
      state.ortho.far = span * 100;
      state.ortho.updateProjectionMatrix();
      state.controls.minDistance = span * 0.03;
      state.controls.maxDistance = span * 15;
      const light = state.scene.children.find((item: THREE.Object3D) => item instanceof THREE.DirectionalLight) as
        THREE.DirectionalLight | undefined;
      if (light) light.shadow.normalBias = lit * 0.00005;
      if (light && !state.aimSun()) {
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
        const peak = current.data.peak_normal;
        const [x, y, z] = peak.position_mm;
        const [ux, uy, uz] = peak.displacement_mm;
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
      }
      state.paintGrid?.(span, bounds.min[2]);
      if (state.grid) state.grid.visible = !state.metalShown;
      const frameKey = `${current.garden}:${current.scale}:${current.data.width_mm}:${current.data.height_mm}:${current.data.thickness_mm}:${current.data.max_displacement_mm ?? ''}:${current.data.triangles?.length ?? 0}`;
      if (!state.framed || (state.frameKey !== frameKey && !state.userAimed)) {
        state.preset(state.lastPreset || preference.current.view);
        state.framed = true;
      } else state.render();
      state.frameKey = frameKey;
    };
    state.stage();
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
          if (gfx.current !== state || state.generation !== generation) {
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
          if (gfx.current !== state || state.generation !== generation) return;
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
  }, [data]);
  useEffect(() => {
    const state = gfx.current;
    if (!state || state.unavailable || !wire || !state.colored) return;
    // The face buffers drawn as edges, so the wireframe follows the amplification without rebuilding the scene.
    const mat = new THREE.MeshBasicMaterial({ color: '#263644', transparent: true, opacity: 0.24, wireframe: true });
    const lines = new THREE.Mesh(state.colored.geometry, mat);
    lines.morphTargetInfluences = [...deformationInfluences(latest.current.scale)];
    state.scene.add(lines);
    state.deformed.push(lines);
    state.render();
    return () => {
      state.scene.remove(lines);
      state.deformed = state.deformed.filter((item: THREE.Mesh) => item !== lines);
      mat.dispose();
      if (!state.unavailable) state.render();
    };
  }, [data, wire]);
  useEffect(() => {
    const state = gfx.current;
    if (!state || state.unavailable || !reference || data.kind !== 'result') return;
    let active = true;
    let group: THREE.Group | null = null;
    let disposeRef: ((g: THREE.Group, mat: THREE.Material) => void) | null = null;
    void import('./view3d/loadOverlayGroup').then(({ createReferenceOverlayGroup, disposeReferenceOverlayGroup }) => {
      if (!active || gfx.current !== state || state.unavailable) return;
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
  }, [data, reference]);
  useEffect(() => {
    const state = gfx.current;
    if (!state || state.unavailable || !showLoads || data.kind !== 'result') return;
    let active = true;
    let builtGroup: THREE.Group | null = null;
    let disposeOverlay: ((group: THREE.Group) => void) | null = null;
    void import('./view3d/loadOverlayGroup').then(({ createLoadOverlayGroup, disposeLoadOverlayGroup }) => {
      if (!active || gfx.current !== state || state.unavailable) return;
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
  }, [data, showLoads]);
  useEffect(() => {
    const state = gfx.current;
    if (!state?.stage || state.unavailable) return;
    const key = serializeAppearance(appearance),
      previous = key === state.appearanceKey ? undefined : state.materials;
    if (previous) {
      // Same plate, new finish: the meshes keep their buffers and only take the new materials.
      const next = createMetalMaterials(
        appearance,
        state.clipPlane,
        state.renderer.capabilities.getMaxAnisotropy(),
        undefined,
        () => state.render(),
      );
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
      state.appearanceKey = key;
    }
    if (!!latest.current.garden !== state.gardenShown) {
      state.stage();
      state.frame();
    } else if (previous) state.render();
    // Released after the first frame with the new materials, so their shared shader program stays compiled.
    previous?.dispose();
  }, [appearance]);
  useEffect(() => {
    const state = gfx.current;
    if (!state?.paint || state.unavailable) return;
    state.paint();
    const current = latest.current,
      metal = current.data.kind === 'geometry' || current.field === 'metal';
    // Entering or leaving the metal view changes the set, and the garden widens the framed scene.
    if (metal !== state.metalShown || !!current.garden !== state.gardenShown) {
      state.stage();
      state.frame();
    } else state.render();
  }, [field, colorMaximum, deflectionMaximum, yieldAllowed]);
  useEffect(() => {
    const state = gfx.current;
    if (!state?.frame || state.unavailable) return;
    state.frame();
  }, [scale]);
  useEffect(() => {
    const state = gfx.current;
    if (!state || state.unavailable) return;
    let active = true;
    if (state.findings) {
      state.scene.remove(state.findings);
      state.disposeFindings?.(state.findings);
      state.findings = undefined;
    }
    if (findings?.length) {
      void import('./view3d/findingSprites').then(({ createFindingSprites, disposeFindingSprites }) => {
        if (!active || gfx.current !== state || state.unavailable) return;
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
  }, [data, findings, selectedFinding, scale]);
  useEffect(() => {
    const state = gfx.current;
    if (!state || state.unavailable) return;
    const current = latest.current;
    const bounds = deformedBounds(current.data, current.scale);
    const spec = clipSpecification(bounds, current.clipAxis, current.clip);
    state.clipPlane.normal.set(...spec.normal);
    state.clipPlane.constant = spec.constant;
    state.render();
  }, [clip, clipAxis, data, scale]);
  useEffect(() => {
    const state = gfx.current;
    if (!state || state.unavailable) return;
    const previous = state.active,
      next = projection === 'orthographic' ? state.ortho : state.camera;
    next.position.copy(previous.position);
    next.up.copy(previous.up);
    state.active = next;
    state.controls.object = next;
    if (next === state.ortho) state.fitOrtho();
    state.controls.update();
    state.render();
    if (!applying.current && cameraSink.current) {
      const cam = state.active;
      cameraSink.current({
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
  }, [projection]);
  useEffect(() => {
    const state = gfx.current;
    if (!state || state.unavailable || !camera || camera.owner === viewId) return;
    applying.current = true;
    state.active.position.set(...camera.position);
    if (camera.up) state.active.up.set(...camera.up);
    state.controls.target.set(...camera.target);
    if (state.active === state.ortho) state.fitOrtho();
    state.controls.update();
    applying.current = false;
    state.render();
  }, [camera, viewId]);
  useEffect(() => {
    try {
      preferencesStorage.setItem(sunKey, serializeSun(sun));
    } catch {
      /* L’aperçu reste utilisable sans stockage local. */
    }
    const state = gfx.current;
    if (state?.aimSun && !state.unavailable && state.aimSun()) state.render();
  }, [sun]);
  useEffect(() => {
    try {
      preferencesStorage.setItem(appearanceKey, serializeAppearance(choice));
    } catch {
      /* L’aperçu reste utilisable sans stockage local. */
    }
  }, [choice]);
  const deflection = field === 'deflection' && !!data.peak_normal;
  const physicalMax = deflection ? Math.abs(data.peak_normal!.signed_mm) : (data.stress?.max_MPa ?? 0),
    shownMax = deflection ? (deflectionMaximum ?? physicalMax) : (colorMaximum ?? physicalMax);
  const spec = clipSpecification(deformedBounds(data, scale), clipAxis, clip);
  function capture() {
    const state = gfx.current;
    if (!state || state.unavailable) return;
    state.renderer.render(state.scene, state.active);
    const source = state.renderer.domElement as HTMLCanvasElement;
    void import('./view3d/captureCanvas')
      .then(({ capturePlateCanvas }) =>
        capturePlateCanvas({
          source,
          data,
          unsaved,
          projection,
          scale,
          reference,
          showLoads,
          clipAxis,
          clipPositionMm: spec.position_mm,
          field,
          yieldAllowed,
          metalVisible,
          shownMax,
          physicalMax,
          appearance,
          renderedAppearance,
          sun,
        }),
      )
      .then(() => setCaptureError(''))
      .catch((error) => setCaptureError(errorMessage(error)));
  }
  const shownField =
    field === 'yield' && !yieldAllowed
      ? 'stress'
      : deflection
        ? 'deflection'
        : field === 'metal'
          ? 'metal'
          : field === 'yield'
            ? 'yield'
            : 'stress';
  return (
    <section
      className="view3d"
      aria-label="Vue 3D de la tôle"
      data-view3d="f09"
      data-material-preview={appearance.preset}
      data-exposure={exposes(materialPreset(appearance.preset)) ? appearance.exposure : undefined}
      data-presentation={metalVisible ? appearance.scene : 'studio'}
    >
      {captureError && <p role="alert">{captureError}</p>}
      <View3DStats data={data} />
      {showContextWarning && (!data.current || unsaved) && (
        <p className="view3d-warning">
          Version enregistrée antérieure aux réglages actuels. La forme, la masse et les contraintes affichées
          appartiennent à cette version.
        </p>
      )}
      {data.model_assessment && (
        <Suspense fallback={null}>
          <AssessmentCard value={data.model_assessment} compact />
        </Suspense>
      )}
      <div className="view3d-controls">
        {switchable && (
          <div role="group" aria-label="Mode de la vue 3D">
            <button type="button" aria-pressed={textured} onClick={() => setDebug(false)}>
              3D texturée
            </button>
            <button type="button" aria-pressed={!textured} onClick={() => setDebug(true)}>
              Debug mécanique
            </button>
          </div>
        )}
        <OrientationControls
          aimed={aimed}
          disabled={!!failure}
          projection={projection}
          onAim={(view) => actions.current?.camera(view)}
          onToggleProjection={() =>
            setProjection((value) => (value === 'perspective' ? 'orthographic' : 'perspective'))
          }
          onZoom={(factor) => actions.current?.zoom(factor)}
        />
        {data.kind === 'result' && !textured && (
          <div
            role="group"
            aria-label="Déplacement affiché"
            className="deformation-controls"
            data-amplification={scale}
          >
            <label>
              Amplification du déplacement{' '}
              <input
                disabled={!!failure}
                aria-label="Amplification des déplacements"
                type="number"
                min={0}
                max={1000}
                step={1}
                value={scale}
                onChange={(e) => setScale(Math.min(1000, Math.max(0, Number(e.target.value) || 0)))}
              />
            </label>
            <button disabled={!!failure} onClick={() => setScale(0)}>
              Non déformée
            </button>
            <button disabled={!!failure} onClick={() => setScale(1)}>
              Déformée réelle ×1
            </button>
            <button
              disabled={!!failure || !data.max_displacement_mm}
              onClick={() =>
                setScale(
                  Math.max(
                    1,
                    Math.min(
                      1000,
                      Math.round((0.1 * Math.max(data.width_mm, data.height_mm)) / (data.max_displacement_mm || 1)),
                    ),
                  ),
                )
              }
            >
              Amplifier pour examiner
            </button>
            <span className="deformation-note">multiplie le déplacement affiché, pas l’épaisseur</span>
            <button
              type="button"
              disabled={!!failure || !probe}
              onClick={() => {
                setProbe('');
                setHover('');
              }}
            >
              Effacer la sonde
            </button>
          </div>
        )}
        {data.kind === 'result' && !textured && (
          <div role="group" aria-label="Champ affiché">
            <label>
              Affichage{' '}
              <select
                disabled={!!failure}
                aria-label="Champ 3D"
                value={shownField}
                onChange={(e) => setField(e.target.value)}
              >
                {data.peak_normal && !onField && <option value="deflection">Flèche normale · mm</option>}
                <option value="stress">Contraintes · von Mises</option>
                <option value="yield" disabled={!yieldAllowed}>
                  Rapport à la limite élastique
                </option>
                <option value="metal">Métal texturé</option>
              </select>
            </label>
          </div>
        )}
      </div>
      {data.kind === 'result' && !textured && (
        <div className="load-overlay-control">
          {data.load_context?.status === 'available' ? (
            <>
              <label>
                <input
                  disabled={!!failure}
                  type="checkbox"
                  checked={showLoads}
                  onChange={(e) => setShowLoads(e.target.checked)}
                />{' '}
                Appuis et charges
              </label>
              <span>Bleu : appuis · violet : pression · noir : poids propre</span>
              <details>
                <summary>Valeurs et conventions</summary>
                <p>
                  {supportNames[data.load_context.support]}.{' '}
                  {data.load_context.anchors.length > 0 && 'Points bleus : blocages supplémentaires dans le plan.'}
                </p>
                {data.load_context.anchors.map((a, i) => (
                  <p key={i}>
                    Blocage [{a.position_mm.map(fmt).join(' ; ')}] mm :{' '}
                    {a.dofs.map((d) => ['Ux', 'Uy', 'Uz', 'Rx', 'Ry', 'Rz'][d - 1]).join(', ')}.
                  </p>
                ))}
                <p>
                  Pression signée : {fmt(data.load_context.pressure_MPa)} MPa selon +Z, sur le métal restant. Résultante
                  : [{data.load_context.pressure_force_N.map(fmt).join(' ; ')}] N.
                </p>
                <p>
                  Poids propre appliqué : [{data.load_context.gravity_force_N.map(fmt).join(' ; ')}] N.{' '}
                  {data.load_context.gravity_force_N.every((v) => v === 0)
                    ? 'Aucune gravité appliquée.'
                    : 'Flèche noire : résultante distribuée, pas une force ponctuelle.'}
                </p>
                <p>
                  Symboles dans la référence non déformée, non coupés par le plan de lecture. Longueurs schématiques,
                  sans échelle de force. Ils ne suivent pas l’amplification de la déformée.
                </p>
              </details>
            </>
          ) : (
            <span>
              Appuis et charges :{' '}
              {data.load_context?.status === 'unavailable'
                ? data.load_context.reason
                : 'données historiques non disponibles.'}
            </span>
          )}
        </div>
      )}
      <Suspense fallback={null}>
        <AppearancePanel
          appearance={appearance}
          grade={materialGrade}
          setAppearance={setAppearance}
          disabled={!!failure}
          metalVisible={metalVisible}
          sun={sun}
          setSun={setSun}
          onCapture={data.kind === 'geometry' || textured ? capture : undefined}
        />
      </Suspense>
      {data.kind === 'geometry' && (
        <div className="view3d-options">
          <button type="button" disabled={unsaved || !data.current} onClick={() => setBendingOpen(true)}>
            Pliage atelier
          </button>
          {(unsaved || !data.current) && <span>Enregistrez et analysez le panneau pour préparer son pli.</span>}
        </div>
      )}
      <p className="view3d-note" role="status" data-field-notice="f09">
        {fieldNotice(data.kind, shownField)}
      </p>
      <div className="view3d-stage">
        <div ref={host} className="view3d-canvas" />
        {failure && (
          <div role="alert" className="view3d-failure" data-webgl="f09">
            <p>{failure}</p>
            {onExit && (
              <button type="button" onClick={onExit}>
                Revenir au dessin 2D
              </button>
            )}
          </div>
        )}
        {!failure && (
          <>
            <div className="view3d-caption">
              {amplificationCaption(scale)}
              {showLoads &&
                data.load_context?.status === 'available' &&
                data.peak_normal?.displacement_mm &&
                Math.abs(data.peak_normal.signed_mm) >= 0.0005 && (
                  <div className="view3d-peak">
                    <i aria-hidden="true" /> Flèche normale {fmt(data.peak_normal.signed_mm)} mm
                    {' · '}X {fmt(data.peak_normal.position_mm[0])}, Y {fmt(data.peak_normal.position_mm[1])} mm
                  </div>
                )}
              {reference ? ' · référence non déformée, pas un pli permanent' : ''}
              <br />
              {metalVisible
                ? appearanceCaption(appearance)
                : deflection
                  ? 'Flèche |Uz| · bleu 0 → rouge ' + fmt(shownMax) + ' mm'
                  : shownField === 'stress'
                    ? 'Von Mises · bleu 0 → rouge ' + fmt(shownMax) + ' MPa'
                    : 'Rapport à la limite élastique'}
              {showLoads && data.load_context?.status === 'available' && (
                <div>
                  Appuis bleus · poids appliqué {fmt(Math.hypot(...data.load_context.gravity_force_N))} N (flèche noire)
                </div>
              )}
              <br />
              {projection === 'orthographic' ? 'Projection orthographique' : 'Projection perspective'} · mm · X rouge ·
              Y vert · Z bleu
            </div>
            <div className="view3d-probe" aria-live="polite">
              {probe
                ? 'Sonde mémorisée · ' + probe
                : hover || 'Glisser : tourner · molette : zoomer · clic : sonde persistante'}
            </div>
          </>
        )}
      </div>
      {data.kind === 'result' && !textured ? (
        <>
          {field !== 'yield' && field !== 'metal' && (
            <div className="stress-legend">
              <strong>
                {deflection ? 'Amplitude du déplacement normal |Uz| · mm' : 'Contrainte équivalente de von Mises · MPa'}
              </strong>
              <div style={{ '--legend-gradient': legendGradient } as CSSProperties} />
              <div className="legend-values">
                <span>0</span>
                <span>{fmt(shownMax / 2)}</span>
                <span>{fmt(shownMax)}</span>
              </div>
              <details>
                <summary>Méthode et échelle</summary>
                <p>
                  {deflection
                    ? (deflectionMaximum == null
                        ? 'Échelle locale en millimètres réels.'
                        : 'Échelle commune aux deux motifs, en millimètres réels.') +
                      ' Les couleurs sont interpolées à partir des déplacements normaux aux sommets.'
                    : colorMaximum == null
                      ? 'Échelle locale de cette variante.'
                      : `Échelle commune. Maximum calculé de cette variante : ${fmt(physicalMax)} MPa.`}{' '}
                  {!deflection && data.stress?.display_method} Les chants restent en couleur métal.
                </p>
              </details>
            </div>
          )}
          {field === 'yield' && yieldAllowed && (
            <div className="stress-legend">
              <strong>Rapport élastique σVM / limite renseignée · sans unité</strong>
              <div style={{ '--legend-gradient': ratioGradient } as CSSProperties} />
              <div className="legend-values">
                <span>0</span>
                <span>1 · limite atteinte</span>
                <span>≥ 2</span>
              </div>
              <details>
                <summary>Méthode et échelle</summary>
                <p>
                  Échelle fixe de 0 à 2, saturée au-delà ; maximum :{' '}
                  {fmt(data.model_assessment?.yield.ratio ?? undefined)}. Cette carte ne prédit pas des zones
                  plastifiées. {data.stress?.display_method}
                </p>
              </details>
            </div>
          )}
          <details className="view3d-advanced">
            <summary>Maillage, coupe, capture et méthode de lecture</summary>
            <div className="view3d-options">
              <label>
                <input
                  disabled={!!failure}
                  type="checkbox"
                  checked={wire}
                  onChange={(e) => setWire(e.target.checked)}
                />{' '}
                Voir le maillage
              </label>
              <label>
                <input
                  disabled={!!failure}
                  type="checkbox"
                  checked={reference}
                  onChange={(e) => setReference(e.target.checked)}
                />{' '}
                Référence non déformée
              </label>
              <label>
                Coupe{' '}
                <select
                  disabled={!!failure}
                  aria-label="Axe de coupe"
                  value={clipAxis}
                  onChange={(e) => setClipAxis(e.target.value as Axis)}
                >
                  <option value="x">X</option>
                  <option value="y">Y</option>
                  <option value="z">Z</option>
                </select>
              </label>
              <label>
                Plan {clipAxis.toUpperCase()}{' '}
                <input
                  disabled={!!failure}
                  aria-label="Position du plan de coupe"
                  type="range"
                  min={0}
                  max={1}
                  step={0.01}
                  value={clip}
                  onChange={(e) => setClip(Number(e.target.value))}
                />
              </label>
              <span>
                Plan {clipAxis.toUpperCase()} = {fmt(spec.position_mm)} mm. La face coupée n’est pas une contrainte
                calculée.
              </span>
              <button type="button" onClick={capture} disabled={!!failure}>
                Capture annotée
              </button>
            </div>
            <p className="view3d-note">
              {data.solver === 'ritz-von-karman-j2'
                ? 'Modèle réduit von Kármán · J2'
                : data.solver === 'aster'
                  ? 'Code_Aster'
                  : 'CalculiX'}{' '}
              ·{' '}
              {data.study_level ? `Niveau ${data.study_level} · convergence` : 'Calcul isolé · contrôles élémentaires'}{' '}
              : {numericalLabel(data.numerical_status)}. Déplacement maximal calculé : {fmt(data.max_displacement_mm)}{' '}
              mm. Vue interpolée sur les sommets, sans rotation des normales de coque.
            </p>
            <p className="view3d-note">
              {data.peak_normal &&
                (Math.abs(data.peak_normal.signed_mm) < 0.0005 ? (
                  'Flèche normale inférieure à 0,0005 mm. '
                ) : (
                  <>
                    Flèche normale extrême : {fmt(data.peak_normal.signed_mm)} mm à la position [
                    {data.peak_normal.position_mm.map(fmt).join(' ; ')}] mm (repère mécanique).{' '}
                  </>
                ))}
              Poids propre appliqué dans ce calcul [X, Y, Z] : [{data.self_weight_force_N?.map(fmt).join(' ; ')}] N. Le
              poids de référence affiché ne rajoute aucune charge au calcul.
            </p>
            <p className="view3d-note">
              Les couleurs indiquent des valeurs calculées, sans verdict de résistance. Les pics dépendent du maillage
              et des singularités ; qualification physique non évaluée.
            </p>
          </details>
        </>
      ) : textured ? (
        <p className="view3d-note">
          Le mode Debug mécanique affiche les charges, les contraintes et la déformée calculée.
        </p>
      ) : (
        <p className="view3d-note">
          Tôle extrudée à son épaisseur réelle, évidements conservés. Lancez un calcul mécanique puis sélectionnez-le
          pour afficher les contraintes. Masse du métal seul, sans cadre ni fixations.
        </p>
      )}
      {bendingOpen && (
        <Suspense fallback={<p role="status">Chargement du pliage atelier…</p>}>
          <WorkshopBending
            project={bendingProject}
            key={JSON.stringify([data.revision_id, data.panel, data.width_mm, data.height_mm, data.thickness_mm])}
            data={data}
            materialName={materialName}
            materialGrade={materialGrade}
            onClose={() => setBendingOpen(false)}
          />
        </Suspense>
      )}
    </section>
  );
}
