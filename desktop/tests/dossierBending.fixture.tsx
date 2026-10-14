import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import WorkshopBending from '../src/WorkshopBending';
import WorkshopProfile from '../src/WorkshopProfile';
import type { ViewData } from '../src/plateGeometry';
import { preferencesStorage } from '../src/services/preferencesStore';
import recorded from './dossierBending.fixture.json';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
preferencesStorage.setItem(recorded.localKey, recorded.raw);
const normalize = (value: any): any =>
  Array.isArray(value)
    ? value.map(normalize)
    : value && typeof value === 'object'
      ? Object.fromEntries(
          Object.entries(value)
            .sort(([a], [b]) => a.localeCompare(b))
            .map(([key, v]) => [key, normalize(v)]),
        )
      : value;
const same = (a: any, b: any) => JSON.stringify(normalize(a)) === JSON.stringify(normalize(b));
function Fixture() {
  const [data, setData] = useState<any>(recorded.empty),
    [open, setOpen] = useState(false),
    [workshop, setWorkshop] = useState(false),
    [profile, setProfile] = useState<any>(recorded.workshopInitial),
    [last, setLast] = useState(''),
    [busy, setBusy] = useState(false),
    [unsaved, setUnsaved] = useState(false);
  useEffect(() => {
    const keys = (e: KeyboardEvent) => {
      if (!e.altKey) return;
      const key = e.key.toLowerCase();
      if (key === 'c') {
        e.preventDefault();
        setData(recorded.foreign);
      }
      if (key === 'b') {
        e.preventDefault();
        setBusy((v) => !v);
      }
      if (key === 'u') {
        e.preventDefault();
        setUnsaved((v) => !v);
      }
    };
    window.addEventListener('keydown', keys);
    return () => window.removeEventListener('keydown', keys);
  }, []);
  return (
    <main style={{ padding: '1rem' }}>
      <h1>Dossier — recette</h1>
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
        Réglages non enregistrés
      </label>
      <button onClick={() => setOpen(true)}>Ouvrir le pliage</button>
      <button onClick={() => setWorkshop(true)}>Ouvrir le profil atelier</button>
      <button onClick={() => setData(recorded.saved)}>Charger le pliage enregistré</button>
      <button onClick={() => setData(recorded.foreign)}>Modifier ailleurs (recette)</button>
      {open && (
        <WorkshopBending
          data={recorded.view as ViewData}
          materialName="Déclaration de recette"
          onClose={() => setOpen(false)}
          project={{
            snapshot: data,
            native: true,
            busy,
            unsaved,
            perform: async (payload) => {
              setLast(JSON.stringify(payload));
              const response = payload.local_copy ? recorded.migrationResponse : recorded.saveResponse;
              if (!same(payload.inputs.bending[0].study, response.inputs.bending[0].study))
                throw Error('Unexpected fixture study');
              setData(response.project_snapshot);
              return response;
            },
          }}
        />
      )}
      {workshop && (
        <WorkshopProfile
          path={data.path}
          onClose={() => setWorkshop(false)}
          perform={async (payload) => {
            if (payload.operation === 'load_workshop_profile') return profile;
            setLast(JSON.stringify(payload));
            if (!same(payload.profile, { ...recorded.workshopResponse.profile, revision: 0 }))
              throw Error('Unexpected fixture profile');
            setProfile(recorded.workshopResponse);
            return recorded.workshopResponse;
          }}
        />
      )}
      <output aria-label="Requête de recette" hidden>
        {last}
      </output>
      <output aria-label="Copie locale" hidden>
        {preferencesStorage.getItem(recorded.localKey)}
      </output>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
