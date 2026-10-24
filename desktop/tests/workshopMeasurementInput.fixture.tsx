import { createRoot } from 'react-dom/client';
import { useState } from 'react';
import WorkshopProfile from '../src/WorkshopProfile';
import { workshopDraftKey, type WorkshopState } from '../src/workshopForm';
import { workshopStateFixture } from './workshopStateFixture';
import { captureBrowserErrors } from './browserHarness.mjs';
import { exerciseWorkshopMeasurementInput } from './workshopMeasurementInput.browser.mjs';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
const path = '/fixture/x2-measurements';
localStorage.removeItem(workshopDraftKey(path));
export const fixtureControl = { errors: captureBrowserErrors(), requests: [] as Record<string, any>[] };
function Fixture() {
  const [saved, setSaved] = useState<WorkshopState>(workshopStateFixture);
  const [open, setOpen] = useState(false);
  async function perform(payload: Record<string, any>) {
    fixtureControl.requests.push(structuredClone(payload));
    if (payload.operation === 'load_workshop_profile') return structuredClone(saved);
    if (payload.operation !== 'save_workshop_profile') throw Error('Unexpected fixture request');
    const next = {
      ...saved,
      etag: 'b'.repeat(64),
      profile: { ...payload.profile, revision: saved.profile.revision + 1 },
    };
    setSaved(next);
    return structuredClone(next);
  }
  return (
    <main>
      <h1>Workshop measurements regression · synthetic declarations</h1>
      <button onClick={() => setOpen(true)}>Open measurements</button>
      <button
        onClick={async () => {
          document.querySelector('#recipe-result')!.textContent = JSON.stringify(
            await exerciseWorkshopMeasurementInput(),
          );
        }}
      >
        Run measurement checks
      </button>
      <output id="recipe-result" />
      {open && <WorkshopProfile path={path} perform={perform} onClose={() => setOpen(false)} />}
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
