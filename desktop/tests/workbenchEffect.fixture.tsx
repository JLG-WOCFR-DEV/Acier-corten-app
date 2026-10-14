import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { useProject } from '../src/hooks/useProject';
import { useWorker } from '../src/hooks/useWorker';
import { createCorrelatedWorkerDriver, type NativeWorkerDriver } from '../src/services/correlatedWorker';
import { createEffectWorkerTransport } from '../src/services/workerService';
import { cancellationMessage } from '../src/cancellationDisplay';
import '../src/theme/atelier.css';
import '../src/style.css';
export const fixtureControl = {
  requests: [] as {
    id: string;
    payload: Record<string, any>;
    resolve: (value: any) => void;
    reject: (error: unknown) => void;
  }[],
  listeners: [] as { receive: (value: any) => void; resolve: (value: () => void) => void; stopped: boolean }[],
  cancellations: 0,
  cleanupErrors: [] as unknown[],
  protocolErrors: [] as unknown[],
  cancellationIds: [] as string[],
  failNextCancel: false,
};
const driver: NativeWorkerDriver = {
  request: (payload, id) =>
    new Promise((resolve, reject) =>
      fixtureControl.requests.push({
        id,
        payload,
        resolve: (data) => resolve({ protocol_version: 1, request_id: id, operation: payload.operation, data }),
        reject,
      }),
    ),
  cancel: async (id) => {
    fixtureControl.cancellations++;
    fixtureControl.cancellationIds.push(id);
    if (fixtureControl.failNextCancel) {
      fixtureControl.failNextCancel = false;
      throw JSON.stringify({
        protocol_version: 1,
        request_id: id,
        operation: 'cancel',
        kind: 'worker_error',
        code: 'worker_cancel',
        message: 'Annulation refusée pour la recette',
      });
    }
    return { protocol_version: 1, request_id: id, status: 'interrupt_requested' };
  },
  listen: (receive) => new Promise((resolve) => fixtureControl.listeners.push({ receive, resolve, stopped: false })),
};
const transport = createEffectWorkerTransport(
  createCorrelatedWorkerDriver(driver, (error) => fixtureControl.protocolErrors.push(error)),
  (error) => fixtureControl.cleanupErrors.push(error),
);
export const snapshot = (path: string, t = 3) => ({
  path,
  project: {
    schema_version: 1,
    kind: 'AcierCortenProject',
    name: path,
    active_revision: null,
    source: { path: 'sources/original.svg', original_name: 'fixture.svg', sha256: 'a'.repeat(64) },
    settings: { panel_width_mm: 100, panel_height_mm: 200, panels: 1, thickness_mm: t },
    mechanical: {
      support: 'clamped_perimeter',
      loads: { pressure_MPa: 0.00001 },
      material: {},
      mesh: {},
      resources: {},
    },
    raster: { threshold: 128, invert: false },
    dirty: true,
    revisions: [],
    history: [],
  },
  panels: [],
  runs: [],
});
function Harness() {
  const project = useProject();
  const [progress, setProgress] = useState(0),
    [error, setError] = useState(''),
    [cancelMessage, setCancelMessage] = useState('');
  const worker = useWorker(
    true,
    {
      capture: project.capture,
      current: project.matches,
      start: () => setError(''),
      result: (value, _payload, context) => project.adopt(value, context),
      error: (cause) => setError(String(cause)),
      progress: () => setProgress((n) => n + 1),
    },
    transport,
  );
  useEffect(() => {
    project.adopt(snapshot('A'));
  }, []);
  return (
    <section aria-label="Session de recette">
      <p>
        État du worker : <output id="worker-busy">{worker.busy ? 'occupé' : 'libre'}</output>
      </p>
      <p>
        Projet : <output id="project-path">{project.data?.path}</output> · copie :{' '}
        <output id="draft-state">{project.unsaved ? 'non enregistrée' : 'enregistrée'}</output>
      </p>
      <label>
        Épaisseur de la copie
        <input
          aria-label="Épaisseur de la copie"
          value={project.config?.settings.thickness_mm ?? ''}
          onChange={(event) => {
            project.setConfig({ settings: { thickness_mm: Number(event.target.value) } });
            project.setUnsaved(true);
          }}
        />
      </label>
      <button onClick={() => void worker.perform({ operation: 'open_project', path: 'A' })}>Charger A</button>
      <button onClick={() => project.adopt(snapshot('B'))}>Sélectionner B localement</button>
      <button
        onClick={() =>
          void worker
            .cancel()
            .then((ack) => {
              const message = cancellationMessage(ack);
              if (message) setCancelMessage(message);
            })
            .catch((error) => setError(String(error)))
        }
      >
        Demander l’annulation
      </button>
      <output id="cancel-message">{cancelMessage}</output>
      <output id="progress-count">{progress}</output>
      <p role="alert">{error}</p>
    </section>
  );
}
function Fixture() {
  const [open, setOpen] = useState(true);
  return (
    <main style={{ padding: 24 }}>
      <h1>Recette des hooks du workbench</h1>
      <p>Transport retardé et projets fictifs. Aucun fichier utilisateur ni solveur.</p>
      <button id="toggle-session" onClick={() => setOpen((value) => !value)}>
        {open ? 'Fermer la session' : 'Rouvrir la session'}
      </button>
      {open && <Harness />}
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fixture />
  </StrictMode>,
);
