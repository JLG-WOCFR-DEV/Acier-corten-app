import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import type { Series } from '../src/formatAdaptation';
import PanelSeriesDialog from '../src/PanelSeriesDialog';
import { captureBrowserErrors } from './browserHarness.mjs';
import { exercisePanelSeries } from './panelSeries.browser.mjs';
import { seriesPreview } from './formatFixture.mjs';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
export const fixtureControl = {
  errors: captureBrowserErrors(),
  requests: [] as Series[],
  created: [] as { name: string; series: Series }[],
};
function Fixture() {
  const [open, setOpen] = useState(false);
  return (
    <main className="app is-workshop" style={{ display: 'block', height: 'auto', overflow: 'auto' }}>
      <h1>Panel series regression · simulated engine</h1>
      <button onClick={() => setOpen(true)}>Open series</button>
      <button
        onClick={async () => {
          document.querySelector('#recipe-result')!.textContent = JSON.stringify(await exercisePanelSeries());
        }}
      >
        Run series checks
      </button>
      <output id="recipe-result" />
      {open && (
        <PanelSeriesDialog
          path="/projet"
          name="Écran terrasse"
          settings={{ panel_width_mm: 900, panel_height_mm: 1800, panels: 1 }}
          panel={1}
          busy={false}
          error=""
          perform={async ({ adaptation }) => {
            fixtureControl.requests.push(structuredClone(adaptation.series));
            return seriesPreview(adaptation.series);
          }}
          onCreate={(name, series) => fixtureControl.created.push({ name, series })}
          onClose={() => setOpen(false)}
        />
      )}
    </main>
  );
}
createRoot(document.querySelector('#root')!).render(<Fixture />);
