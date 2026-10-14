import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import CorrectionOverlay from '../src/CorrectionOverlay';
import { createCorrelatedWorkerDriver } from '../src/services/correlatedWorker';
import { createScheduledWorkerDriver } from '../src/services/workerScheduler';
import { createEffectWorkerTransport } from '../src/services/workerService';
import '../src/style.css';

type Data = Record<string, any>;
export const fixtureControl = {
  requests: [] as { id: string; payload: Data; resolve: () => void }[],
  previews: [] as (Data | null)[],
  commits: [] as Data[],
  cancellations: [] as string[],
  errors: [] as unknown[],
};
const analysis = {
  geometry_status: 'checked_in_supported_scope',
  manufacturing_status: 'not_evaluated_supplier_profile_unconfirmed',
  mechanical_status: 'not_evaluated',
  metrics: { metal_area_mm2: 100, open_area_percent: 5, mass_kg: 1, cut_length_mm: 100, metal_components: 1, holes: 1 },
  findings: [],
  limitations: [],
};
const driver = createScheduledWorkerDriver(
  createCorrelatedWorkerDriver(
    {
      request: (payload, id) =>
        new Promise((resolve) =>
          fixtureControl.requests.push({
            id,
            payload,
            resolve: () =>
              resolve({
                protocol_version: 1,
                request_id: id,
                operation: payload.operation,
                data: {
                  schema_version: 1,
                  purpose: 'transient_preview_not_a_revision',
                  persisted: false,
                  base_revision: 'R1',
                  panel: payload.panel,
                  operation: payload.correction,
                  parameters: payload.parameters,
                  change_metrics: {
                    boundary_deviation_mm: 1,
                    vertices_before: 10,
                    vertices_after: 12,
                    difference_fraction_of_metal: 0.01,
                  },
                  difference_area_mm2: 1,
                  added_metal_mm2: 1,
                  removed_metal_mm2: 0,
                  before: analysis,
                  after: analysis,
                  preview_svg: '<svg/>',
                  added_svg: '',
                  removed_svg: '',
                },
              }),
          }),
        ),
      cancel: async (id) => {
        fixtureControl.cancellations.push(id);
        return { protocol_version: 1, request_id: id, status: 'interrupt_requested' };
      },
      listen: async () => () => {},
    },
    (error) => fixtureControl.errors.push(error),
  ),
);
const transport = createEffectWorkerTransport(driver, (error) => fixtureControl.errors.push(error), {
  previewTimeoutMs: 5000,
});
function Fixture() {
  const [points, setPoints] = useState({ x: 10, y: 10, x2: 40, y2: 40, width: 8, radius: 30, amount: 3 });
  const [path, setPath] = useState('/A'),
    [busy, setBusy] = useState(false),
    [mounted, setMounted] = useState(true);
  return (
    <main>
      <button onClick={() => setBusy((value) => !value)}>Basculer occupé</button>
      <button onClick={() => setPath(path === '/A' ? '/B' : '/A')}>Changer de projet</button>
      <button onClick={() => setMounted((value) => !value)}>Basculer montage</button>
      <div style={{ position: 'relative', width: 400, height: 400 }}>
        {mounted && (
          <CorrectionOverlay
            width={100}
            height={100}
            panel={1}
            path={path}
            revision="R1"
            previewIdentity="source"
            previewTransport={transport}
            correction="bridge"
            points={points}
            bridgeWidth={points.width}
            radius={points.radius}
            amount={points.amount}
            native={true}
            busy={busy}
            onPreview={(value) => fixtureControl.previews.push(value)}
            onCommit={(value) => fixtureControl.commits.push(value)}
            onPoints={(next) => setPoints((previous) => ({ ...previous, ...next }))}
          />
        )}
      </div>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fixture />
  </StrictMode>,
);
