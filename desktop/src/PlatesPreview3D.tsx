import { observeCanvasSize } from './view3d/observeCanvasSize';
import {
  detectWebglRendererName,
  parseGraphicsQuality,
  readGraphicsQuality,
  resolveGraphicsProfile,
  resolveGraphicsQuality,
  subscribeGraphicsQuality,
  writeGraphicsQuality,
  type GraphicsQualityMode,
} from './view3d/graphicsQuality';
import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import {
  canvasSize,
  compositionWidth,
  darkIsOpaque,
  motifKey as identity,
  overviewCamera,
  panelOffsets,
  shadowCamera,
  shownThickness,
  summary,
  validPlates,
  type PlatesConfig,
  type PlatesMotif,
  type OverviewView,
} from './platesPreview';
import { listenOrbitKeys } from './view3d/orbitKeys';
import './platesPreview.css';

const MM = 1 / 1000;

type Stage = {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  controls: OrbitControls;
  plates: THREE.Group;
  sun: THREE.DirectionalLight;
  render: () => void;
  userAimed: boolean;
};

async function loadImage(href: string) {
  const image = new Image();
  image.decoding = 'async';
  image.src = href;
  await image.decode();
  return image;
}

/** Opaque where there is metal, on the whole composition; `null` when the drawing cannot be read. */
async function alphaCanvas(config: PlatesConfig, motif: PlatesMotif) {
  if (!motif) return null;
  const width = compositionWidth(config),
    height = config.panel_height_mm;
  const size = canvasSize(width, height);
  const canvas = document.createElement('canvas');
  canvas.width = size.width;
  canvas.height = size.height;
  const context = canvas.getContext('2d');
  if (!context) return null;
  const k = size.width / width;
  context.fillStyle = 'white';
  context.fillRect(0, 0, size.width, size.height);
  if (motif.kind === 'composition') {
    const image = await loadImage(motif.href);
    context.drawImage(image, motif.x * k, motif.y * k, motif.width * k, motif.height * k);
  } else {
    const offsets = panelOffsets(config);
    const images = await Promise.all(motif.hrefs.map(loadImage));
    images.forEach((image, i) => {
      if (i < offsets.length)
        context.drawImage(image, offsets[i] * k, 0, config.panel_width_mm * k, config.panel_height_mm * k);
    });
  }
  if (darkIsOpaque(motif)) {
    context.globalCompositeOperation = 'difference';
    context.fillStyle = 'white';
    context.fillRect(0, 0, size.width, size.height);
  }
  return canvas;
}

function clearPlates(group: THREE.Group) {
  const geometries = new Set<THREE.BufferGeometry>();
  const materials = new Set<THREE.Material>();
  const textures = new Set<THREE.Texture>();
  // A copy: removing children while iterating over group.children would skip every other one.
  for (const child of group.children.slice()) {
    group.remove(child);
    child.traverse((node) => {
      if (node instanceof THREE.Mesh || node instanceof THREE.LineSegments) {
        geometries.add(node.geometry);
        for (const material of [node.material, (node as THREE.Mesh).customDepthMaterial].flat()) {
          if (!material) continue;
          materials.add(material);
          const { alphaMap } = material as THREE.Material & { alphaMap?: THREE.Texture | null };
          if (alphaMap) textures.add(alphaMap);
        }
      }
    });
  }
  for (const geometry of geometries) geometry.dispose();
  for (const texture of textures) {
    texture.dispose();
    // Drawn for these plates alone: emptied now rather than when the garbage collector passes.
    if (texture.image instanceof HTMLCanvasElement) texture.image.width = texture.image.height = 0;
  }
  for (const material of materials) material.dispose();
}

function buildPlates(stage: Stage, config: PlatesConfig, alpha: HTMLCanvasElement | null, outline: boolean) {
  clearPlates(stage.plates);
  const offsets = panelOffsets(config);
  if (!offsets.length) return;
  const corten = getComputedStyle(document.documentElement).getPropertyValue('--corten').trim();
  const total = compositionWidth(config);
  const w = config.panel_width_mm * MM,
    h = config.panel_height_mm * MM,
    t = shownThickness(config) * MM;
  // Outer edge of the sheet, a little darker than the faces; its own faces along z stay hidden.
  const edge = new THREE.Color(corten).multiplyScalar(0.6);
  let sharedMap: THREE.CanvasTexture | null = null;
  if (alpha) {
    sharedMap = new THREE.CanvasTexture(alpha);
    sharedMap.colorSpace = THREE.NoColorSpace;
  }
  const faceMaterial = new THREE.MeshStandardMaterial({
    color: corten,
    roughness: 0.82,
    metalness: 0.25,
    side: THREE.DoubleSide,
    alphaMap: sharedMap,
    alphaTest: sharedMap ? 0.5 : 0,
  });
  const depthMaterial = sharedMap
    ? new THREE.MeshDepthMaterial({
        depthPacking: THREE.RGBADepthPacking,
        alphaMap: sharedMap,
        alphaTest: 0.5,
      })
    : null;
  const sides = new THREE.MeshStandardMaterial({ color: edge, roughness: 0.9, metalness: 0.2 }),
    hidden = new THREE.MeshBasicMaterial({ visible: false });
  const rimMaterials = [sides, sides, sides, sides, hidden, hidden];
  const edgeMaterial = outline ? new THREE.LineBasicMaterial({ color: '#5a2c14' }) : null;
  offsets.forEach((offset) => {
    const panel = new THREE.Group();
    const plane = new THREE.PlaneGeometry(w, h);
    if (sharedMap) {
      const u0 = offset / total;
      const uScale = config.panel_width_mm / total;
      const uv = plane.attributes.uv;
      for (let i = 0; i < uv.count; i++) uv.setX(i, u0 + uv.getX(i) * uScale);
    }
    for (const z of [t / 2, -t / 2]) {
      const face = new THREE.Mesh(plane, faceMaterial);
      face.position.z = z;
      face.castShadow = true;
      // The shadow keeps the cut-outs: the depth pass reads the same alpha map.
      if (depthMaterial) face.customDepthMaterial = depthMaterial;
      panel.add(face);
    }
    const rim = new THREE.Mesh(new THREE.BoxGeometry(w, h, t), rimMaterials);
    rim.castShadow = true;
    panel.add(rim);
    if (outline && edgeMaterial) {
      const boxGeo = new THREE.BoxGeometry(w, h, t);
      const edges = new THREE.LineSegments(new THREE.EdgesGeometry(boxGeo), edgeMaterial);
      boxGeo.dispose();
      panel.add(edges);
    }
    panel.position.set((offset + config.panel_width_mm / 2 - total / 2) * MM, h / 2, 0);
    stage.plates.add(panel);
  });
  const box = shadowCamera(config),
    shadow = stage.sun.shadow.camera;
  stage.sun.target.position.set(0, h / 2, 0);
  stage.sun.position
    .copy(new THREE.Vector3(2, 4, 5).normalize().multiplyScalar(box.distance))
    .add(stage.sun.target.position);
  [shadow.left, shadow.right, shadow.bottom, shadow.top] = [-box.half, box.half, -box.half, box.half];
  shadow.near = box.distance / 20;
  shadow.far = box.far;
  shadow.updateProjectionMatrix();
}

function frame(stage: Stage, config: PlatesConfig, view: OverviewView) {
  const pose = overviewCamera(config, stage.camera.aspect, view);
  stage.controls.target.fromArray(pose.target);
  stage.camera.position.fromArray(pose.position);
  stage.camera.near = pose.near;
  stage.camera.far = pose.far;
  stage.camera.updateProjectionMatrix();
  stage.controls.update();
}

export default function PlatesPreview3D({
  config,
  motif,
  compact = false,
}: {
  config: PlatesConfig;
  motif: PlatesMotif;
  compact?: boolean;
}) {
  const host = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage | null>(null);
  const currentConfig = useRef(config);
  currentConfig.current = config;
  const orientation = useRef<OverviewView>('front');
  const [aimed, setAimed] = useState<OverviewView | null>('front');
  const [failure, setFailure] = useState('');
  const [unreadable, setUnreadable] = useState(false);
  const [qualityMode, setQualityModeState] = useState<GraphicsQualityMode>(readGraphicsQuality);
  const [gpuVersion, setGpuVersion] = useState(0);
  const qualityRef = useRef<GraphicsQualityMode>(qualityMode);
  qualityRef.current = qualityMode;
  const resolvedQuality = resolveGraphicsQuality(qualityMode);
  const valid = validPlates(config);

  useEffect(() => subscribeGraphicsQuality(setQualityModeState), []);

  useEffect(() => {
    const element = host.current;
    if (!element) return;
    const initialProfile = resolveGraphicsProfile(qualityRef.current);
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: initialProfile.antialias, alpha: true });
    } catch {
      setFailure('Aperçu 3D indisponible sur cet affichage.');
      return;
    }
    if (detectWebglRendererName(renderer)) setGpuVersion((n) => n + 1);
    const profile = resolveGraphicsProfile(qualityRef.current);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.shadowMap.enabled = profile.shadows;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    element.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.add(new THREE.HemisphereLight('#fff7ea', '#5b5048', 1.6));
    const sun = new THREE.DirectionalLight('#ffffff', 2.2);
    sun.position.set(2, 4, 5);
    sun.castShadow = profile.shadows;
    sun.shadow.mapSize.set(profile.shadowMapSize, profile.shadowMapSize);
    sun.shadow.bias = -0.0005;
    scene.add(sun, sun.target);
    const ground = new THREE.Mesh(
      new THREE.CircleGeometry(30, 48),
      new THREE.MeshStandardMaterial({ color: '#c9c2b8', roughness: 1 }),
    );
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -0.001;
    ground.receiveShadow = true;
    scene.add(ground);
    const plates = new THREE.Group();
    scene.add(plates);
    const camera = new THREE.PerspectiveCamera(35, 1, 0.01, 100);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = false;
    controls.maxPolarAngle = Math.PI / 2 - 0.02;
    const render = () => renderer.render(scene, camera);
    controls.addEventListener('change', render);
    const current: Stage = { renderer, scene, camera, controls, plates, sun, render, userAimed: false };
    stage.current = current;
    const aimManually = () => {
      current.userAimed = true;
      setAimed(null);
    };
    controls.addEventListener('start', aimManually);
    const stopKeys = listenOrbitKeys(renderer.domElement, current, 'Plaques en 3D', { turned: aimManually });
    const stopSizing = observeCanvasSize(
      element,
      (width, height, ratio) => {
        if (renderer.getPixelRatio() !== ratio) renderer.setPixelRatio(ratio);
        renderer.setSize(width, height, false);
        camera.aspect = width / height;
        camera.updateProjectionMatrix();
        if (!current.userAimed && validPlates(currentConfig.current))
          frame(current, currentConfig.current, orientation.current);
        render();
      },
      () => resolveGraphicsProfile(qualityRef.current).maxPixelRatio,
    );
    return () => {
      stopSizing();
      controls.removeEventListener('change', render);
      controls.removeEventListener('start', aimManually);
      stopKeys();
      controls.dispose();
      clearPlates(plates);
      ground.geometry.dispose();
      (ground.material as THREE.Material).dispose();
      sun.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      renderer.domElement.remove();
      stage.current = null;
    };
  }, []);

  const sizeKey = [config.panels, config.panel_width_mm, config.panel_height_mm, config.gap_mm].join('|');
  useEffect(() => {
    const current = stage.current;
    if (!current || !valid) return;
    current.userAimed = false;
    frame(current, config, orientation.current);
    setAimed(orientation.current);
    current.render();
    // Only a change of overall size moves the camera; motif changes keep the user's viewpoint.
  }, [sizeKey, valid]);

  const motifKey = identity(motif);
  useEffect(() => {
    const current = stage.current;
    if (!current || !valid) return;
    let cancelled = false;
    const outline = !motif || (motif.kind === 'composition' && motif.motif === 'cut');
    buildPlates(current, config, null, outline);
    current.render();
    alphaCanvas(config, motif)
      .then((alpha) => {
        if (cancelled || !alpha) return;
        buildPlates(current, config, alpha, outline);
        current.render();
        setUnreadable(false);
      })
      .catch(() => {
        if (!cancelled) setUnreadable(true);
      });
    return () => {
      cancelled = true;
    };
  }, [motifKey, sizeKey, config.thickness_mm, valid]);

  useEffect(() => {
    const current = stage.current;
    const element = host.current;
    if (!current || !element) return;
    const profile = resolveGraphicsProfile(qualityMode);
    current.renderer.shadowMap.enabled = profile.shadows;
    current.sun.castShadow = profile.shadows;
    if (current.sun.shadow.mapSize.x !== profile.shadowMapSize || !profile.shadows) {
      current.sun.shadow.mapSize.set(profile.shadowMapSize, profile.shadowMapSize);
      current.sun.shadow.map?.dispose();
      current.sun.shadow.map = null;
    }
    current.sun.shadow.needsUpdate = profile.shadows;
    current.renderer.shadowMap.needsUpdate = true;
    const ratio = Math.min(globalThis.devicePixelRatio || 1, profile.maxPixelRatio);
    if (current.renderer.getPixelRatio() !== ratio) current.renderer.setPixelRatio(ratio);
    if (element.clientWidth && element.clientHeight)
      current.renderer.setSize(element.clientWidth, element.clientHeight, false);
    current.render();
  }, [qualityMode, gpuVersion]);

  function aim(view: OverviewView) {
    orientation.current = view;
    setAimed(view);
    const current = stage.current;
    if (!current || !valid) return;
    current.userAimed = false;
    frame(current, config, view);
    current.render();
  }

  return (
    <figure className={'plates-preview' + (compact ? ' is-compact' : '')} aria-label="Aperçu 3D des plaques">
      <div className="plates-preview-toolbar" role="group" aria-label="Cadrage de l’aperçu 3D">
        <span className="eyebrow">VUE 3D</span>
        <button
          type="button"
          disabled={!!failure || !valid}
          aria-pressed={aimed === 'front'}
          onClick={() => aim('front')}
        >
          Face
        </button>
        <button
          type="button"
          disabled={!!failure || !valid}
          aria-pressed={aimed === 'perspective'}
          onClick={() => aim('perspective')}
        >
          Perspective
        </button>
        <button type="button" disabled={!!failure || !valid} onClick={() => aim(orientation.current)}>
          Recentrer
        </button>
        <select
          className="plates-preview-quality"
          aria-label="Qualité graphique 3D"
          disabled={!!failure}
          value={qualityMode}
          onChange={(e) => setQualityModeState(writeGraphicsQuality(parseGraphicsQuality(e.target.value)))}
        >
          <option value="auto">Qualité : Auto ({resolvedQuality === 'leger' ? 'léger' : 'standard'})</option>
          <option value="leger">Qualité : Léger</option>
          <option value="standard">Qualité : Standard</option>
        </select>
      </div>
      <div ref={host} className="plates-preview-canvas" />
      {(failure || !valid) && (
        <p className="plates-preview-notice" role="status">
          {failure || 'Complétez les dimensions pour voir les plaques.'}
        </p>
      )}
      <figcaption>
        {valid ? summary(config) : 'Dimensions à compléter'}
        {unreadable && ' · motif non affichable en 3D'}
        <span className="helper"> · Aperçu indicatif, glisser pour tourner</span>
      </figcaption>
    </figure>
  );
}
