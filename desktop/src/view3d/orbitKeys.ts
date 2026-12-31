import * as THREE from 'three';
import type { OrbitControls } from 'three/addons/controls/OrbitControls.js';

type View = { camera: THREE.PerspectiveCamera | THREE.OrthographicCamera; controls: OrbitControls };

/** Angles an arrow key turns the camera by: ten degrees, two with Shift. */
export function arrowTurn({ key, shiftKey }: Pick<KeyboardEvent, 'key' | 'shiftKey'>) {
  const step = THREE.MathUtils.degToRad(shiftKey ? 2 : 10),
    side = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[key];
  return side && { around: side[0] * step, over: side[1] * step };
}

/** Turns the camera around what it looks at, as dragging does. */
export function turnCamera({ camera, controls }: View, { around, over }: { around: number; over: number }) {
  const upright = new THREE.Quaternion().setFromUnitVectors(camera.up, new THREE.Vector3(0, 1, 0)),
    offset = camera.position.clone().sub(controls.target).applyQuaternion(upright),
    place = new THREE.Spherical().setFromVector3(offset);
  place.theta += around;
  place.phi = Math.min(controls.maxPolarAngle, Math.max(0, place.phi - over));
  offset.setFromSpherical(place.makeSafe()).applyQuaternion(upright.invert());
  camera.position.copy(controls.target).add(offset);
  controls.update();
}

/** Arrows to turn, + and − to zoom, 0 to frame again: a small 3D view that is otherwise only dragged. */
export function listenOrbitKeys(
  canvas: HTMLCanvasElement,
  view: View,
  label: string,
  { reset, turned }: { reset?: () => void; turned?: () => void } = {},
) {
  const { camera, controls } = view;
  canvas.tabIndex = 0;
  canvas.setAttribute('role', 'application');
  canvas.setAttribute(
    'aria-label',
    `${label}. Flèches pour tourner, plus et moins pour zoomer${reset ? ', zéro pour recentrer' : ''}.`,
  );
  const zoom = (factor: number) => {
    if (camera instanceof THREE.OrthographicCamera) {
      camera.zoom = THREE.MathUtils.clamp(camera.zoom / factor, 0.2, 20);
      camera.updateProjectionMatrix();
    } else camera.position.sub(controls.target).multiplyScalar(factor).add(controls.target);
    controls.update();
    // An orthographic camera stays in place: its zoom alone does not tell the controls that the view changed.
    controls.dispatchEvent({ type: 'change' });
  };
  const key = (event: KeyboardEvent) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const arrow = arrowTurn(event);
    if (arrow) turnCamera(view, arrow);
    else if (event.key === '+' || event.key === '=') zoom(0.8);
    else if (event.key === '-') zoom(1.25);
    else if (event.key === '0' && reset) reset();
    else return;
    if (event.key !== '0') turned?.();
    event.preventDefault();
  };
  canvas.addEventListener('keydown', key);
  return () => canvas.removeEventListener('keydown', key);
}
