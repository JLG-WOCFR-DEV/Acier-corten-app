import { createRoot } from 'react-dom/client';
import ViewSheet from '../src/ViewSheet';
import type { ViewData } from '../src/plateGeometry';
import fixture from './pairedViews.fixture.json';
import { captureBrowserErrors } from './browserHarness.mjs';
import { exerciseViewSheet } from './viewSheet.browser.mjs';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
// Existing engine geometry; the additional synthetic finding is provisional regression input.
const scene = fixture.scenes[0] as ViewData;
const vertical = structuredClone(scene);
vertical.polygons = [
  {
    outer: [
      [0, 0],
      [900, 0],
      [900, 1800],
      [0, 1800],
      [0, 0],
    ],
    holes: [
      [
        [100, 100],
        [800, 100],
        [800, 898],
        [100, 898],
        [100, 100],
      ],
      [
        [100, 902],
        [800, 902],
        [800, 1700],
        [100, 1700],
        [100, 902],
      ],
    ],
  },
];
export const fixtureControl = { errors: captureBrowserErrors() };
createRoot(document.getElementById('root')!).render(
  <main>
    <h1>Dimensioned sheet regression · provisional geometry</h1>
    <button
      onClick={async () => {
        document.querySelector('#recipe-result')!.textContent = JSON.stringify(await exerciseViewSheet());
      }}
    >
      Run sheet checks
    </button>
    <output id="recipe-result" />
    <div id="engine-sheet">
      <ViewSheet data={scene} project={fixture.snapshot} />
    </div>
    <div id="vertical-sheet">
      <ViewSheet
        data={vertical}
        project={fixture.snapshot}
        findings={[{ code: 'THIN_METAL', position_mm: [450, 900], evidence: { ratio: 2 } }]}
      />
    </div>
  </main>,
);
