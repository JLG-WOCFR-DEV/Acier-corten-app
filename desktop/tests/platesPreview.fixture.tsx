import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import * as THREE from 'three';
import PlatesPreview3D from '../src/PlatesPreview3D';
import fixture from './pairedViews.fixture.json';
import { overviewMotif } from '../src/platesPreview';
import { svgImage } from '../src/workbench/display';
import { captureBrowserErrors } from './browserHarness.mjs';
import { exercisePlatesPreview } from './platesPreview.browser.mjs';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
const config = fixture.snapshot.project.settings;
// Observe the real renderer; no replacement canvas, geometry or camera is injected.
let current: { scene: THREE.Scene; camera: THREE.Camera } | null = null;
const originalRender = THREE.WebGLRenderer.prototype.render;
THREE.WebGLRenderer.prototype.render = function (scene, camera) {
  if (scene instanceof THREE.Scene) current = { scene, camera };
  return originalRender.call(this, scene, camera);
};
export const fixtureControl = {
  errors: captureBrowserErrors(),
  config,
  geometry() {
    if (!current) return null;
    const group = current.scene.children.find((node) => node instanceof THREE.Group);
    if (!group) return null;
    current.scene.updateMatrixWorld(true);
    current.camera.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(group),
      corners: number[][] = [];
    for (const x of [box.min.x, box.max.x])
      for (const y of [box.min.y, box.max.y])
        for (const z of [box.min.z, box.max.z])
          corners.push(new THREE.Vector3(x, y, z).project(current.camera).toArray());
    return { corners, thicknessMm: (box.max.z - box.min.z) * 1000, panels: group.children.length };
  },
};
function Fixture() {
  const [width, setWidth] = useState(1100);
  return (
    <main>
      <h1>Plate preview regression · provisional geometry</h1>
      <button onClick={() => setWidth((value) => (value === 1100 ? 420 : 1100))}>Toggle preview width</button>
      <button
        onClick={async () => {
          document.querySelector('#recipe-result')!.textContent = JSON.stringify(await exercisePlatesPreview());
        }}
      >
        Run plate checks
      </button>
      <output id="recipe-result" />
      <div style={{ width, maxWidth: '100%' }}>
        <PlatesPreview3D config={config} motif={overviewMotif(config, fixture.snapshot, null, svgImage)} />
      </div>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
// ?view=perspective presses the preset once mounted, for headless captures that cannot click.
if (new URLSearchParams(location.search).get('view') === 'perspective')
  setTimeout(
    () => [...document.querySelectorAll('button')].find((b) => b.textContent === 'Perspective')?.click(),
    2000,
  );
