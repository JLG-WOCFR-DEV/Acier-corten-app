import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import SiteDialog from '../src/SiteDialog';
import fixture from './pairedViews.fixture.json';
import type { Data } from '../src/workbench/types';
import { captureBrowserErrors } from './browserHarness.mjs';
import { exerciseSiteDialog } from './siteDialog.browser.mjs';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
export const fixtureControl = { errors: captureBrowserErrors(), requests: [] as Data[] };
function Fixture() {
  const [data, setData] = useState<Data>(() => structuredClone(fixture.snapshot));
  const [open, setOpen] = useState(false);
  const [unsaved, setUnsaved] = useState(false);
  const [native, setNative] = useState(true);
  async function perform(payload: Data) {
    fixtureControl.requests.push(structuredClone(payload));
    const next = { ...data, project: { ...data.project, site: payload.site } };
    setData(next);
    return next;
  }
  return (
    <main>
      <h1>Site and mounting regression · simulated local save, provisional values</h1>
      <button onClick={() => setOpen(true)}>Open site</button>
      <button onClick={() => setUnsaved((value) => !value)}>Toggle unsaved</button>
      <button onClick={() => setNative((value) => !value)}>Toggle native</button>
      <button
        onClick={async () => {
          document.querySelector('#recipe-result')!.textContent = JSON.stringify(await exerciseSiteDialog());
        }}
      >
        Run site checks
      </button>
      <output id="recipe-result" />
      {open && (
        <SiteDialog
          data={data}
          native={native}
          busy={false}
          unsaved={unsaved}
          perform={perform}
          onClose={() => setOpen(false)}
        />
      )}
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
