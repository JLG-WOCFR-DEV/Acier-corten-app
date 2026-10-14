import { StrictMode, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import ImportPreviewDialog from '../src/ImportPreviewDialog';
import { createEffectWorkerTransport } from '../src/services/workerService';
import { createScheduledWorkerDriver } from '../src/services/workerScheduler';
import { exactPreviewJson } from '../src/services/importPreview';
import { WorkerBusinessError } from '../src/services/workerErrors';
import fixture from './importPreview.fixture.json';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';

function Fixture() {
  const [open, setOpen] = useState(false),
    [config, setConfig] = useState<any>(structuredClone(fixture.snapshot.project));
  const [panel, setPanel] = useState(1),
    [count, setCount] = useState(0);
  const transport = useMemo(
    () =>
      createEffectWorkerTransport(
        createScheduledWorkerDriver({
          request: async (payload) => {
            setCount((n) => n + 1);
            const row = fixture.records.find(
              (r) =>
                r.request.operation === 'preview_import' && exactPreviewJson(r.request) === exactPreviewJson(payload),
            );
            await new Promise((r) => setTimeout(r, 400));
            if (!row)
              throw new WorkerBusinessError({
                operation: 'preview_import',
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
  return (
    <main style={{ padding: '1.5rem' }}>
      <h1>Recette de comparaison</h1>
      <p>Réponses du vrai moteur ; transport et application simulés pour la recette.</p>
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
      <output aria-label="Demandes de comparaison">{count}</output>
      {open && (
        <ImportPreviewDialog
          data={fixture.snapshot}
          config={config}
          panel={panel}
          setPanel={setPanel}
          busy={false}
          previewTransport={transport}
          onClose={() => setOpen(false)}
          edit={(section, key, value) =>
            setConfig((previous: any) => ({
              ...previous,
              [section]: { ...previous[section], [key]: value },
            }))
          }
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
