import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import ImportFramingDialog from '../src/ImportFramingDialog';
import { framingInput } from '../src/importFraming';
import { Effect } from 'effect';
import { decodeWorkerPayload } from '../src/services/workerContracts';
import fixture from './importFraming.fixture.json';
import type { WorkerData, WorkerTransport } from '../src/workerSession';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
// Real tables of the worker, measured with a reach that covers every placement of this page.
const gapsTransport: WorkerTransport = {
  request: async (payload) => structuredClone((fixture.motif_gaps as Record<string, WorkerData>)[payload.motif]),
  cancel: async () => undefined,
  listen: async () => () => undefined,
};
function Fixture() {
  const [open, setOpen] = useState(false),
    [kind, setKind] = useState('svg'),
    [submitted, setSubmitted] = useState(''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false);
  const snapshot = kind === 'gaps' ? fixture.gaps_snapshot : kind === 'svg' ? fixture.svg_snapshot : fixture.snapshot,
    p = snapshot.project;
  return (
    <main style={{ padding: '1.5rem' }}>
      <h1>Recette du cadrage</h1>
      <p>Données du vrai moteur ; application simulée dans cette page de test.</p>
      <label>
        Source de test{' '}
        <select value={kind} disabled={open} onChange={(event) => setKind(event.target.value)}>
          <option value="svg">SVG carré sur plaque verticale</option>
          <option value="raster">Image PNG sur trois panneaux</option>
          <option value="gaps">SVG à découpes proches</option>
        </select>
      </label>
      <label>
        Thème{' '}
        <select
          defaultValue="light"
          onChange={(event) => {
            document.documentElement.dataset.theme = event.target.value;
            document.documentElement.classList.toggle('dark', event.target.value === 'dark');
          }}
        >
          <option value="light">Clair</option>
          <option value="dark">Sombre</option>
        </select>
      </label>
      <label>
        Taille du texte{' '}
        <select
          defaultValue="100"
          onChange={(event) => (document.documentElement.style.fontSize = `${0.8125 * Number(event.target.value)}%`)}
        >
          {[100, 150, 200].map((n) => (
            <option key={n}>{n}</option>
          ))}
        </select>
      </label>
      <button
        onClick={(event) => {
          event.currentTarget.focus();
          setError('');
          setOpen(true);
        }}
      >
        Cadrer l’image
      </button>
      <button onClick={() => setBusy((v) => !v)}>Basculer occupé</button>
      <button
        onClick={() => {
          setError(
            JSON.stringify({
              kind: 'worker_error',
              code: 'import_framing_conflict',
              operation: 'set_import_framing',
              message: 'Projet modifié par un autre processus.',
            }),
          );
          setOpen(true);
        }}
      >
        Afficher conflit
      </button>
      <output aria-label="Requête de cadrage">{submitted || 'Aucune requête envoyée.'}</output>
      {open && (
        <ImportFramingDialog
          input={framingInput(snapshot)!}
          thickness={p.settings.thickness_mm}
          base={{ path: snapshot.path, updated_utc: p.updated_utc, source_sha256: p.source.sha256 }}
          dimensions={{
            panel_width_mm: p.settings.panel_width_mm,
            panel_height_mm: p.settings.panel_height_mm,
            panels: p.settings.panels,
            gap_mm: p.settings.gap_mm,
          }}
          busy={busy}
          error={error}
          gapsTransport={kind === 'gaps' ? gapsTransport : undefined}
          onClose={() => setOpen(false)}
          onApply={async (base, options, dimensions) => {
            const value = await Effect.runPromise(
              decodeWorkerPayload({
                operation: 'set_import_framing',
                path: base.path,
                expected_updated_utc: base.updated_utc,
                expected_source_sha256: base.source_sha256,
                options,
                dimensions,
              }),
            );
            setSubmitted(JSON.stringify(value));
            setOpen(false);
            return true;
          }}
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
