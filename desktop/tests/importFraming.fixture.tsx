import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import ImportFramingDialog from '../src/ImportFramingDialog';
import { Effect } from 'effect';
import { decodeWorkerPayload } from '../src/services/workerContracts';
import fixture from './importFraming.fixture.json';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
function Fixture() {
  const [open, setOpen] = useState(false),
    [submitted, setSubmitted] = useState(''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false);
  const snapshot = fixture.snapshot,
    p = snapshot.project;
  return (
    <main style={{ padding: '1.5rem' }}>
      <h1>Recette du cadrage</h1>
      <p>Données du vrai moteur ; application simulée dans cette page de test.</p>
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
          input={{
            width: snapshot.input_metadata.width!,
            height: snapshot.input_metadata.height!,
            image: snapshot.original_image!,
            invert: p.raster.invert,
          }}
          base={{ path: snapshot.path, updated_utc: p.updated_utc, source_sha256: p.source.sha256 }}
          dimensions={{
            panel_width_mm: p.settings.panel_width_mm,
            panel_height_mm: p.settings.panel_height_mm,
            panels: p.settings.panels,
            gap_mm: p.settings.gap_mm,
          }}
          busy={busy}
          error={error}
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
