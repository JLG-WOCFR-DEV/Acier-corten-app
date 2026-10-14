import { StrictMode, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import ImportPreviewDialog from '../src/ImportPreviewDialog';
import { createEffectWorkerTransport } from '../src/services/workerService';
import { createScheduledWorkerDriver } from '../src/services/workerScheduler';
import { exactPreviewJson } from '../src/services/importPreview';
import { WorkerBusinessError } from '../src/services/workerErrors';
import fixture from './importCandidate.fixture.json';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';

function Fixture() {
  const [snapshot, setSnapshot] = useState<any>(fixture.snapshot),
    [config, setConfig] = useState<any>(fixture.snapshot.project);
  const [open, setOpen] = useState(false),
    [panel, setPanel] = useState(2),
    [busy, setBusy] = useState(false);
  const [error, setError] = useState(''),
    [requests, setRequests] = useState(0),
    [applied, setApplied] = useState(false);
  const transport = useMemo(
    () =>
      createEffectWorkerTransport(
        createScheduledWorkerDriver({
          request: async (payload) => {
            setRequests((n) => n + 1);
            await new Promise((r) => setTimeout(r, 200));
            const row = fixture.records.find((r) => exactPreviewJson(r.request) === exactPreviewJson(payload));
            if (!row)
              throw new WorkerBusinessError({
                operation: String(payload.operation),
                code: 'input',
                message: 'Valeur hors scénario de recette.',
              });
            return structuredClone(row.response);
          },
          cancel: async () => ({ cancelled: true }),
          listen: async () => () => {},
        }),
      ),
    [],
  );
  async function perform(payload: any) {
    setBusy(true);
    setError('');
    try {
      const value = await transport.request(payload);
      if (value.project) {
        setSnapshot(value);
        setConfig(value.project);
      }
      return value;
    } catch (e) {
      setError(String(e));
      return undefined;
    } finally {
      setBusy(false);
    }
  }
  return (
    <main style={{ padding: '1.5rem' }}>
      <h1>Recette des panneaux</h1>
      <p>Réponses du vrai moteur ; transport, publication et préférences simulés dans cette recette.</p>
      <label>
        Taille du texte{' '}
        <select
          defaultValue="100"
          onChange={(e) => (document.documentElement.style.fontSize = `${0.8125 * Number(e.target.value)}%`)}
        >
          {[100, 150, 200].map((n) => (
            <option key={n}>{n}</option>
          ))}
        </select>
      </label>
      <button
        onClick={(e) => {
          e.currentTarget.focus();
          setOpen(true);
        }}
      >
        Comparer le motif
      </button>
      <button
        onClick={() => {
          setSnapshot(fixture.svg_snapshot);
          setConfig(fixture.svg_snapshot.project);
          setPanel(1);
          setApplied(false);
        }}
      >
        SVG à normaliser
      </button>
      <output aria-label="Demandes au moteur">{requests}</output>
      <output aria-label="État du projet">{applied ? 'Candidat appliqué' : 'Projet initial'}</output>
      {open && (
        <ImportPreviewDialog
          data={snapshot}
          config={config}
          panel={panel}
          setPanel={setPanel}
          busy={busy}
          previewTransport={transport}
          perform={perform}
          error={error}
          onApplied={() => {
            setApplied(true);
            setOpen(false);
          }}
          onClose={() => setOpen(false)}
          edit={(section, key, value) => setConfig((p: any) => ({ ...p, [section]: { ...p[section], [key]: value } }))}
        />
      )}
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fixture />
  </StrictMode>,
);
