import { useCallback, useState } from 'react';
import { createRoot } from 'react-dom/client';
import DossierQuantities from '../src/DossierQuantities';
import { preferencesStorage } from '../src/services/preferencesStore';
import { quantityKey } from '../src/dossierDraft';
import recorded from './dossierQuantities.fixture.json';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
preferencesStorage.setItem(quantityKey(recorded.missing.path), recorded.raw);
function Fixture() {
  const [data, setData] = useState<any>(recorded.missing),
    [dirty, setDirty] = useState(false),
    [last, setLast] = useState(''),
    [busy, setBusy] = useState(false),
    [unsaved, setUnsaved] = useState(false),
    [session, setSession] = useState(0);
  const onDraftChange = useCallback((value: boolean) => setDirty(value), []);
  return (
    <main style={{ padding: '1rem', maxWidth: '55rem', margin: 'auto' }}>
      <h1>Dossier — quantités</h1>
      <label>
        Taille du texte{' '}
        <select
          aria-label="Taille du texte"
          onChange={(e) => (document.documentElement.style.fontSize = e.target.value + 'px')}
        >
          <option value="13">100 %</option>
          <option value="26">200 %</option>
        </select>
      </label>
      <label>
        <input type="checkbox" checked={busy} onChange={(e) => setBusy(e.target.checked)} />
        Action en cours
      </label>
      <label>
        <input type="checkbox" checked={unsaved} onChange={(e) => setUnsaved(e.target.checked)} />
        Saisie non enregistrée
      </label>
      <button onClick={() => setData(recorded.foreign)}>Modifier ailleurs (recette)</button>
      <button
        onClick={() => {
          setData(recorded.missing);
          setSession((s) => s + 1);
          setLast('');
        }}
      >
        Réinitialiser la recette
      </button>
      <DossierQuantities
        key={session}
        data={data}
        busy={busy}
        unsaved={unsaved}
        native
        onDraftChange={onDraftChange}
        perform={async (payload) => {
          setLast(JSON.stringify(payload));
          const response = payload.local_copy ? recorded.importResponse : recorded.response;
          if (JSON.stringify(payload.inputs.quantities.values) !== JSON.stringify(response.inputs.quantities!.values))
            throw Error('Unexpected fixture quantities');
          setData(response.project_snapshot);
          return response;
        }}
      />
      <button disabled={dirty}>Export de recette</button>
      <output aria-label="Requête de recette" hidden>
        {last}
      </output>
      <output aria-label="Copie locale" hidden>
        {preferencesStorage.getItem(quantityKey(data.path))}
      </output>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
