import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import type { ModalSurfaceData } from '../services/contracts/mechanics';
import { observeCanvasSize } from '../view3d/observeCanvasSize';
import { listenOrbitKeys } from '../view3d/orbitKeys';

/** The eigenvector has arbitrary amplitude. Normalize the drawing to the panel size. */
export default function ModalSurface3D({ surface, mode }: { surface: ModalSurfaceData; mode: number }) {
  const host = useRef<HTMLDivElement>(null);
  const select = useRef<((mode: number) => void) | null>(null);
  useEffect(() => {
    const element = host.current!;
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    element.appendChild(renderer.domElement);
    renderer.setClearColor(0x202a30);
    const geometry = new THREE.BufferGeometry();
    const positions = new THREE.Float32BufferAttribute(surface.points_mm.length * 3, 3);
    const colors = new THREE.Float32BufferAttribute(surface.points_mm.length * 3, 3);
    geometry.setAttribute('position', positions);
    geometry.setAttribute('color', colors);
    geometry.setIndex(surface.triangles.flat());
    const bounds = new THREE.Box3();
    const vertex = new THREE.Vector3();
    for (const [x, y] of surface.points_mm) bounds.expandByPoint(vertex.set(x, y, 0));
    const center = bounds.getCenter(new THREE.Vector3());
    const span = Math.max(bounds.max.x - bounds.min.x, bounds.max.y - bounds.min.y);
    const material = new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide });
    const scene = new THREE.Scene();
    scene.add(new THREE.Mesh(geometry, material));
    const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01 * span, 10 * span);
    camera.position.set(span * 0.9, span * 0.35, span * 1.8);
    const controls = new OrbitControls(camera, renderer.domElement);
    const draw = () => renderer.render(scene, camera);
    controls.addEventListener('change', draw);
    controls.update();
    const stopKeys = listenOrbitKeys(renderer.domElement, { camera, controls }, 'Déformée du mode de flambement en 3D');
    const mid = new THREE.Color(0xe4e5dc),
      low = new THREE.Color(0x286fa9),
      high = new THREE.Color(0xc95b23);
    const color = new THREE.Color();
    select.current = (index) => {
      const field = surface.normal_modes[index];
      surface.points_mm.forEach(([x, y], i) => {
        const value = field[i];
        positions.setXYZ(i, x - center.x, y - center.y, value * span * 0.15);
        color.copy(mid).lerp(value < 0 ? low : high, Math.abs(value));
        colors.setXYZ(i, color.r, color.g, color.b);
      });
      positions.needsUpdate = colors.needsUpdate = true;
      geometry.computeBoundingSphere();
      draw();
    };
    const stop = observeCanvasSize(element, (width, height, ratio) => {
      const aspect = width / height;
      camera.top = (0.65 * span) / Math.min(1, aspect);
      camera.bottom = -camera.top;
      camera.right = camera.top * aspect;
      camera.left = -camera.right;
      camera.updateProjectionMatrix();
      renderer.setPixelRatio(ratio);
      renderer.setSize(width, height, false);
      draw();
    });
    return () => {
      select.current = null;
      stop();
      stopKeys();
      controls.dispose();
      geometry.dispose();
      material.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      renderer.domElement.remove();
    };
  }, [surface]);
  useEffect(() => select.current?.(mode), [mode, surface]);
  return (
    <div ref={host} role="group" aria-label={`Déformée normale du mode ${mode + 1}`} className="stability-surface" />
  );
}
