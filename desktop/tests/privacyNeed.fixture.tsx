import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import PrivacySightlinePanel from '../src/PrivacySightlinePanel';
import type { Measurement, Need } from '../src/privacyNeed';
import { captureBrowserErrors } from './browserHarness.mjs';
import { exercisePrivacyNeed } from './privacyNeed.browser.mjs';
import { measurement } from './privacyFixture.mjs';
import { found } from './densificationFixture.mjs';
import type { Data } from '../src/workbench/types';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
export const fixtureControl = {
  errors: captureBrowserErrors(),
  requests: [] as Need[],
  variants: [] as Data[],
  answer: found as Data,
};
const ZONES = [[100, 100, 50, 50]];
/** Simulated engine: 25 % visible at rest, 40 % with half of it through a joint for who walks by. */
function measure(need: Need) {
  const rows = need.situations.map((row) =>
    row.walk_mm
      ? {
          ...row,
          visible_fraction: 0.4,
          seen_from_offset_mm: 1200,
          breakdown: { blocked_by_metal: 0.6, through_cutout: 0.2, through_gap: 0.2, around_frame: 0 },
        }
      : row,
  );
  return {
    ...measurement(...rows),
    post_width_mm: need.post_width_mm,
    ground_clearance_mm: need.ground_clearance_mm,
    least_favourable: rows.length - 1,
  } as unknown as Measurement;
}
function Fixture() {
  const [recorded, setRecorded] = useState<Measurement | null>(null);
  const [dirty, setDirty] = useState(false);
  const [shown, setShown] = useState(true);
  const [kept] = useState<{ need?: Need }>({});
  return (
    <main className="app is-workshop" style={{ display: 'block', height: 'auto', overflow: 'auto' }}>
      <h1>Privacy need regression · simulated measurement</h1>
      <button onClick={() => setDirty((value) => !value)}>Toggle dirty</button>
      <button onClick={() => setShown((value) => !value)}>Toggle screen</button>
      <button
        onClick={async () => {
          document.querySelector('#recipe-result')!.textContent = JSON.stringify(await exercisePrivacyNeed());
        }}
      >
        Run privacy checks
      </button>
      <output id="recipe-result" />
      <div className="flatness-indicators" style={{ maxWidth: 860, padding: 16 }}>
        {shown && (
          <PrivacySightlinePanel
            path="/projet"
            native
            busy={false}
            unsaved={false}
            dirty={dirty}
            gapMm={40}
            recorded={recorded}
            protectedZones={ZONES}
            perform={async ({ operation, need, ...request }) => {
              if (operation !== 'measure_privacy') {
                fixtureControl.variants.push({ operation, ...request });
                if (operation === 'propose_privacy_variants') return fixtureControl.answer;
                setRecorded(
                  (value) =>
                    value &&
                    ({
                      ...value,
                      situations: value.situations.map((row) => ({ ...row, verdict: 'met' })),
                      verdict: 'met',
                      measured_utc: '2026-12-24T11:00:00Z',
                    } as Measurement),
                );
                return {};
              }
              fixtureControl.requests.push(structuredClone(need));
              setRecorded(measure(need));
              return {};
            }}
            kept={kept}
          />
        )}
      </div>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
