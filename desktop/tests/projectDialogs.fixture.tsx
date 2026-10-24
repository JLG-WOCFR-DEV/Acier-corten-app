import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ProjectDialogs } from '../src/shell/ProjectDialogs';
import fixture from './pairedViews.fixture.json';
import { workshopStateFixture } from './workshopStateFixture';
import { workshopDraftKey } from '../src/workshopForm';
import { captureBrowserErrors } from './browserHarness.mjs';
import { exerciseProjectDialogs } from './projectDialogs.browser.mjs';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
const data = { ...fixture.snapshot, path: '/fixture/x2-lazy-dialogs' };
localStorage.removeItem(workshopDraftKey(data.path));
export const fixtureControl = { errors: captureBrowserErrors(), statuses: [] as string[], requests: [] as string[] };
// Capture transient fallbacks as well as settled DOM, before either lazy chunk is requested.
new MutationObserver((records) => {
  for (const record of records)
    for (const node of record.addedNodes)
      if (node instanceof Element) {
        for (const status of [node, ...node.querySelectorAll('[role=status]')])
          if (status.getAttribute('role') === 'status') fixtureControl.statuses.push(status.textContent ?? '');
      }
}).observe(document.getElementById('root')!, { childList: true, subtree: true });
function Fixture() {
  const [siteOpen, setSiteOpen] = useState(false),
    [workshopOpen, setWorkshopOpen] = useState(false);
  async function perform(payload: Record<string, any>) {
    fixtureControl.requests.push(payload.operation);
    if (payload.operation === 'load_workshop_profile') return workshopStateFixture();
    throw Error('No writes are supported in the lazy-dialog fixture');
  }
  return (
    <main>
      <h1>Lazy project dialogs regression</h1>
      <button onClick={() => setSiteOpen(true)}>Open lazy site</button>
      <button onClick={() => setWorkshopOpen(true)}>Open lazy workshop</button>
      <button
        onClick={async () => {
          document.querySelector('#recipe-result')!.textContent = JSON.stringify(await exerciseProjectDialogs());
        }}
      >
        Run lazy checks
      </button>
      <output id="recipe-result" />
      <ProjectDialogs
        data={data}
        config={data.project}
        native={true}
        busy={false}
        unsaved={false}
        error=""
        perform={perform}
        background={perform}
        workshopOpen={workshopOpen}
        workshopField="workshop"
        onWorkshopClose={() => setWorkshopOpen(false)}
        siteOpen={siteOpen}
        onSiteClose={() => setSiteOpen(false)}
        dossierBending={null}
        onBendingClose={() => {}}
        cuttingOpen={false}
        onCuttingClose={() => {}}
        onCreateGenerated={async () => false}
        onSettingsRestore={() => {}}
      />
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
