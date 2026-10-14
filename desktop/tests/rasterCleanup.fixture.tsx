import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Effect } from 'effect';
import { GeometryParameters } from '../src/views/GeometryView';
import { decodeWorkerPayload } from '../src/services/workerContracts';
import IssueNotice from '../src/IssueNotice';
import { operationIssue } from '../src/actionableError';
import fixture from './rasterCleanup.fixture.json';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
function Fixture() {
  const snapshot = fixture.snapshot;
  const [config, setConfig] = useState(structuredClone(snapshot.project));
  const [submitted, setSubmitted] = useState(''),
    [error, setError] = useState<unknown>(null);
  const properties: any = {
    stage: 'motif',
    data: snapshot,
    config,
    settings: config.settings,
    busy: false,
    native: true,
    unsaved: true,
    proportions: null,
    edit: (section: string, key: string, value: number | boolean) =>
      setConfig((previous: any) => ({
        ...previous,
        [section]: { ...previous[section], [key]: value },
      })),
  };
  return (
    <main style={{ padding: '1.5rem', height: 'auto' }}>
      <h1>Recette du nettoyage</h1>
      <p>Données du vrai moteur ; cette page simule l’envoi, sans enregistrer de projet.</p>
      <label>
        Taille du texte{' '}
        <select
          defaultValue="100"
          onChange={(e) => {
            document.documentElement.style.fontSize = `${0.8125 * Number(e.target.value)}%`;
          }}
        >
          {[100, 150, 200].map((n) => (
            <option key={n}>{n}</option>
          ))}
        </select>
      </label>
      <div
        style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(min(100%,24rem),1fr))', gap: '1.5rem' }}
      >
        <aside className="parameters" style={{ width: 'auto', maxWidth: '36rem', height: 'auto' }}>
          <GeometryParameters {...properties} />
          <button
            className="full"
            onClick={async () => {
              setSubmitted('');
              setError(null);
              try {
                const request = await Effect.runPromise(
                  decodeWorkerPayload({
                    operation: 'configure',
                    path: snapshot.path,
                    settings: config.settings,
                    mechanical: config.mechanical,
                    raster: config.raster,
                  }),
                );
                setSubmitted(JSON.stringify(request));
              } catch (error) {
                setError(error);
              }
            }}
          >
            Appliquer les réglages
          </button>
          {error && <IssueNotice alert issue={operationIssue(error)} />}
        </aside>
        <div>
          <h2>Image d’origine</h2>
          <img
            src={snapshot.original_image!}
            alt="Motif original avant nettoyage"
            style={{ width: '100%', maxWidth: '48rem' }}
          />
          <p>Le résultat est vérifié après application dans l’application installée.</p>
          <details>
            <summary>Requête de test</summary>
            <output aria-label="Requête de nettoyage">{submitted || 'Aucune requête envoyée.'}</output>
          </details>
        </div>
      </div>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fixture />
  </StrictMode>,
);
