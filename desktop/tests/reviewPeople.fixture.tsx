import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import DossierReview from '../src/DossierReview';
import CuttingReview from '../src/CuttingReview';
import fixture from './reviewPeople.fixture.json';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
const states = fixture as any;
const normalize = (value: any): any =>
  Array.isArray(value)
    ? value.map(normalize)
    : value && typeof value === 'object'
      ? Object.fromEntries(
          Object.keys(value)
            .sort()
            .map((key) => [key, normalize(value[key])]),
        )
      : value;
const same = (a: any, b: any) => JSON.stringify(normalize(a)) === JSON.stringify(normalize(b));
function Fixture() {
  const [data, setData] = useState(states.awaiting),
    [session, setSession] = useState(0),
    [scope, setScope] = useState('dossier');
  const [busy, setBusy] = useState(false),
    [unsaved, setUnsaved] = useState(false),
    [scale, setScale] = useState(1);
  const [last, setLast] = useState('');
  useEffect(() => {
    const keyboard = (event: KeyboardEvent) => {
      if (event.altKey && event.key.toLowerCase() === 'c') setData(states.reviewer);
      if (event.altKey && event.key.toLowerCase() === 'b') setBusy((value) => !value);
    };
    window.addEventListener('keydown', keyboard);
    return () => window.removeEventListener('keydown', keyboard);
  }, []);
  async function perform(payload: any) {
    setLast(JSON.stringify(payload));
    if (['accept_cutting_review', 'accept_dossier_review', 'second_review'].includes(payload.operation))
      throw Error('No UI approval in fixture');
    for (const [req, res] of [
      ['nameRequest', 'named'],
      ['renameRequest', 'renamed'],
      ['createReviewerRequest', 'reviewer'],
      ['revokeRequest', 'revoked'],
      ['cuttingRevokeRequest', 'cuttingRevoked'],
    ]) {
      if (same(payload, states[req])) {
        setData(states[res]);
        return states[res];
      }
    }
    if (payload.operation === 'inspect_review_history')
      return payload.scope === 'cutting'
        ? states.cuttingHistory
        : data.dossier_review.status === 'revoked'
          ? states.revokedHistory
          : data.dossier_review.status === 'accepted'
            ? states.rereadHistory
            : states.awaitingHistory;
    throw Error('Unexpected fixture request');
  }
  return (
    <main className="app" style={{ padding: '1rem', '--ui-scale': scale } as React.CSSProperties}>
      <label>
        État de recette{' '}
        <select
          aria-label="État de recette"
          defaultValue="awaiting"
          onChange={(event) => {
            setData(states[event.target.value]);
            setSession((s) => s + 1);
            setLast('');
          }}
        >
          {[
            'unnamed',
            'named',
            'awaiting',
            'renamed',
            'reviewer',
            'reread',
            'revoked',
            'cuttingRevoked',
            'longName',
          ].map((key) => (
            <option key={key} value={key}>
              {key}
            </option>
          ))}
        </select>
      </label>
      <label>
        Revue{' '}
        <select
          aria-label="Revue"
          value={scope}
          onChange={(event) => {
            setScope(event.target.value);
            setSession((s) => s + 1);
          }}
        >
          <option value="dossier">Dossier</option>
          <option value="cutting">Découpe</option>
        </select>
      </label>
      <label>
        Taille du texte{' '}
        <select
          aria-label="Taille du texte"
          onChange={(event) => {
            document.documentElement.style.fontSize = event.target.value + 'px';
            setScale(Number(event.target.value) / 13);
          }}
        >
          <option value="13">100 %</option>
          <option value="26">200 %</option>
        </select>
      </label>
      <label>
        <input type="checkbox" checked={busy} onChange={(event) => setBusy(event.target.checked)} /> Action en cours
      </label>
      <label>
        <input type="checkbox" checked={unsaved} onChange={(event) => setUnsaved(event.target.checked)} /> Saisie non
        enregistrée
      </label>
      <section style={{ maxWidth: '60rem', margin: '1rem auto', width: '100%' }}>
        <h1>{scope === 'dossier' ? 'Revue du dossier' : 'Revue de découpe'}</h1>
        {scope === 'dossier' ? (
          <DossierReview
            key={session}
            data={data}
            native
            busy={busy}
            unsaved={unsaved}
            perform={perform}
            onLocate={() => {}}
          />
        ) : (
          <CuttingReview key={session} data={data} native busy={busy} unsaved={unsaved} perform={perform} />
        )}
      </section>
      <output aria-label="Requête de recette" hidden>
        {last}
      </output>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
