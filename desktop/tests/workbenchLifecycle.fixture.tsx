import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { useProject } from '../src/hooks/useProject';
import { useFocusKept } from '../src/hooks/useFocusKept';
import { useWorker } from '../src/hooks/useWorker';
import type { WorkerTransport } from '../src/workerSession';
import '../src/theme/atelier.css';
import '../src/style.css';
export const fixtureControl = {
  requests: [] as { payload: Record<string, any>; resolve: (value: any) => void; reject: (error: unknown) => void }[],
  listeners: [] as { receive: (value: any) => void; resolve: (value: () => void) => void; stopped: boolean }[],
  cancellations: 0,
};
const transport: WorkerTransport = {
  request: (payload) => new Promise((resolve, reject) => fixtureControl.requests.push({ payload, resolve, reject })),
  cancel: async () => {
    fixtureControl.cancellations++;
  },
  listen: (receive) => new Promise((resolve) => fixtureControl.listeners.push({ receive, resolve, stopped: false })),
};
const snapshot = (path: string, t = 3) => ({ path, project: { settings: { thickness_mm: t } }, runs: [] });
function Harness() {
  const project = useProject();
  const [progress, setProgress] = useState(0),
    [error, setError] = useState('');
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
  useFocusKept(worker.busy);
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
      <button onClick={() => void worker.cancel()}>Demander l’annulation</button>
      <button disabled={worker.busy} onClick={() => void worker.perform({ operation: 'repair_finding', path: 'A' })}>
        Corriger
      </button>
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
