import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import fixture from './reviewStates.fixture.json';
import DossierReview from '../src/DossierReview';
import CuttingReview from '../src/CuttingReview';
import '../src/style.css';
function Fixture() {
  const [state, setState] = useState('inconsistent');
  const [scope, setScope] = useState('dossier');
  const [scale, setScale] = useState('1');
  const data = (fixture as Record<string, any>)[state];
  const perform = async () => {
    throw Error('Read-only state fixture');
  };
  return (
    <main className="app" style={{ '--ui-scale': scale } as any}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem' }}>
        <label>
          État de recette
          <select value={state} onChange={(e) => setState(e.target.value)}>
            {Object.keys(fixture).map((key) => (
              <option key={key}>{key}</option>
            ))}
          </select>
        </label>
        <label>
          Revue
          <select value={scope} onChange={(e) => setScope(e.target.value)}>
            <option value="dossier">Dossier</option>
            <option value="cutting">Découpe</option>
          </select>
        </label>
        <label>
          Taille du texte
          <select
            value={scale}
            onChange={(e) => {
              setScale(e.target.value);
              document.documentElement.style.fontSize = `${13 * Number(e.target.value)}px`;
            }}
          >
            <option value="1">100 %</option>
            <option value="2">200 %</option>
          </select>
        </label>
      </div>
      <section style={{ maxWidth: '60rem', width: '100%', margin: '1rem auto' }}>
        <h1>{scope === 'dossier' ? 'Revue du dossier' : 'Revue de la découpe'}</h1>
        {scope === 'dossier' ? (
          <DossierReview
            key={`${scope}:${state}`}
            data={data}
            native={false}
            busy={false}
            unsaved={false}
            perform={perform}
            onLocate={() => {}}
          />
        ) : (
          <CuttingReview
            key={`${scope}:${state}`}
            data={data}
            native={false}
            busy={false}
            unsaved={false}
            perform={perform}
            onLocate={() => {}}
          />
        )}
      </section>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
