import { StrictMode, useMemo, useState } from 'react';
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
// A dense source built here: 57 × 117 = 6 669 circles on 900 × 1 800 mm, the case that made the gesture slow.
function denseSnapshot() {
  let circles = '';
  for (let j = 0; j < 117; j++)
    for (let i = 0; i < 57; i++)
      circles += `<circle cx="${((i + 0.5) * 900) / 57}" cy="${((j + 0.5) * 1800) / 117}" r="5"/>`;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 1800">${circles}</svg>`;
  const base = fixture.svg_snapshot;
  return {
    ...base,
    original_image: 'data:image/svg+xml;base64,' + btoa(svg),
    input_metadata: { ...base.input_metadata, width: 900, height: 1800, viewport: [0, 0, 900, 1800] },
    project: {
      ...base.project,
      settings: { ...base.project.settings, panel_width_mm: 900, panel_height_mm: 1800, panels: 1, gap_mm: 0 },
    },
  };
}
function Fixture() {
  const [open, setOpen] = useState(false),
    [kind, setKind] = useState('svg'),
    [submitted, setSubmitted] = useState(''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false);
  const dense = useMemo(denseSnapshot, []);
  const snapshot =
      kind === 'dense'
        ? dense
        : kind === 'gaps'
          ? fixture.gaps_snapshot
          : kind === 'svg'
            ? fixture.svg_snapshot
            : fixture.snapshot,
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
          <option value="dense">SVG dense de 6 669 cercles</option>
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
