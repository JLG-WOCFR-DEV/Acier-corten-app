import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import CuttingReview from '../src/CuttingReview';
import recorded from './cuttingReview.fixture.json';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
const requests: Record<string, any>[] = [];
export const fixtureControl = { requests };
function Fixture() {
  const [data, setData] = useState(recorded.missing);
  const [unsaved, setUnsaved] = useState(false),
    [busy, setBusy] = useState(false);
  const [lastRequest, setLastRequest] = useState('');
  useEffect(() => {
    const change = (event: KeyboardEvent) => {
      if (event.altKey && event.key.toLowerCase() === 'c') {
        event.preventDefault();
        setData(recorded.stale);
      }
    };
    window.addEventListener('keydown', change);
    return () => window.removeEventListener('keydown', change);
  }, []);
  return (
    <main style={{ padding: '1rem', maxWidth: '60rem', margin: 'auto' }}>
      <h1>Découpe — recette</h1>
      <label>
        Cas{' '}
        <select aria-label="Cas de revue" onChange={(e) => setData(recorded[e.target.value as keyof typeof recorded])}>
          {Object.keys(recorded).map((key) => (
            <option key={key}>{key}</option>
          ))}
        </select>
      </label>
      <label>
        Taille du texte{' '}
        <select
          aria-label="Taille du texte"
          onChange={(e) => {
            document.documentElement.style.fontSize = e.target.value + 'px';
          }}
        >
          <option value="13">100 %</option>
          <option value="26">200 %</option>
        </select>
      </label>
      <label>
        <input type="checkbox" checked={unsaved} onChange={(e) => setUnsaved(e.target.checked)} />
        Saisie non enregistrée
      </label>
      <label>
        <input type="checkbox" checked={busy} onChange={(e) => setBusy(e.target.checked)} />
        Action en cours
      </label>
      <button type="button" onClick={() => setData(recorded.stale)}>
        Changer de version (fixture)
      </button>
      <CuttingReview
        data={data}
        native
        busy={busy}
        unsaved={unsaved}
        perform={async (payload) => {
          if (payload.operation === 'accept_cutting_review')
            throw Error('Approval UI must not be clicked in this fixture');
          requests.push(payload);
          setLastRequest(JSON.stringify(payload));
          if (payload.item_ids?.[0] === recorded.missing.cutting_review.items[0].id && payload.examined) {
            setData(recorded.partial);
            return recorded.partial;
          }
          return undefined;
        }}
        onLocate={(panel) => requests.push({ operation: 'locate-fixture', panel })}
      />
      <output hidden aria-label="Requête de recette">
        {lastRequest}
      </output>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
