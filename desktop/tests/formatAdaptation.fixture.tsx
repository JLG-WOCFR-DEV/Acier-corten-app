import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import FormatAdaptationDialog from '../src/FormatAdaptationDialog';
import type { Adaptation } from '../src/formatAdaptation';
import { captureBrowserErrors } from './browserHarness.mjs';
import { exerciseFormatAdaptation } from './formatAdaptation.browser.mjs';
import { formatPreview } from './formatFixture.mjs';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
export const fixtureControl = {
  errors: captureBrowserErrors(),
  requests: [] as Adaptation[],
  created: [] as { name: string; adaptation: Adaptation }[],
};
function Fixture() {
  const [open, setOpen] = useState(false);
  return (
    <main className="app is-workshop" style={{ display: 'block', height: 'auto', overflow: 'auto' }}>
      <h1>Format adaptation regression · simulated engine</h1>
      <button onClick={() => setOpen(true)}>Open format</button>
      <button
        onClick={async () => {
          document.querySelector('#recipe-result')!.textContent = JSON.stringify(await exerciseFormatAdaptation());
        }}
      >
        Run format checks
      </button>
      <output id="recipe-result" />
      {open && (
        <FormatAdaptationDialog
          path="/projet"
          name="Écran terrasse"
          widthMm={900}
          heightMm={1800}
          panels={1}
          busy={false}
          error=""
          perform={async ({ adaptation }) => {
            fixtureControl.requests.push(structuredClone(adaptation));
            return formatPreview(adaptation);
          }}
          onCreate={(name, adaptation) => fixtureControl.created.push({ name, adaptation })}
          onClose={() => setOpen(false)}
        />
      )}
    </main>
  );
}
createRoot(document.querySelector('#root')!).render(<Fixture />);
