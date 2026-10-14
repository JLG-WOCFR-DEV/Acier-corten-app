import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import DossierView from '../src/views/DossierView';
import recorded from './dossierReview.fixture.json';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
const states = recorded as any;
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
  const [data, setData] = useState(states.ready),
    [session, setSession] = useState(0);
  const [busy, setBusy] = useState(false),
    [unsaved, setUnsaved] = useState(false);
  const [last, setLast] = useState(''),
    [target, setTarget] = useState('');
  const [scale, setScale] = useState(1);
  useEffect(() => {
    const keyboard = (event: KeyboardEvent) => {
      if (!event.altKey) return;
      if (event.key.toLowerCase() === 'c') setData(states.foreign);
      if (event.key.toLowerCase() === 'b') setBusy((value) => !value);
      if (event.key.toLowerCase() === 'u') setUnsaved((value) => !value);
    };
    window.addEventListener('keydown', keyboard);
    return () => window.removeEventListener('keydown', keyboard);
  }, []);
  return (
    <main className="app" style={{ padding: '1rem', '--ui-scale': scale } as React.CSSProperties}>
      <label>
        État de recette{' '}
        <select
          aria-label="État de recette"
          defaultValue="ready"
          onChange={(event) => {
            setData(states[event.target.value]);
            setSession((s) => s + 1);
            setLast('');
          }}
        >
          {['empty', 'ready', 'foldMissing', 'beforeExam', 'allExamined', 'accepted', 'reportCurrent', 'reportOld'].map(
            (key) => (
              <option key={key} value={key}>
                {key}
              </option>
            ),
          )}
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
      <button onClick={() => setData(states.foreign)}>Modifier ailleurs (recette)</button>
      <DossierView
        key={session}
        data={data}
        settings={data.project.settings}
        native
        busy={busy}
        unsaved={unsaved}
        exportState={{ ready: true, title: 'Prêt', reason: '', action: 'export', tone: 'good' } as any}
        packagePanelsReady
        packageQuantity={2}
        packageQuantityReady
        quantityIssue=""
        setPackageQuantity={() => {}}
        onCutting={(panel) => setTarget(`cutting:${panel ?? 'all'}`)}
        onWorkshop={(field) => setTarget(`workshop:${field}`)}
        onBending={(panel) => setTarget(`bending:${panel}`)}
        onMechanics={(panel) => setTarget(`mechanics:${panel}`)}
        perform={async (payload) => {
          setLast(JSON.stringify(payload));
          if (payload.operation === 'accept_dossier_review') throw Error('No approval click in UI recipe');
          if (payload.operation === 'save_dossier_choices' && same(payload.choices, states.choicesRequest.choices)) {
            setData(states.foldMissing);
            return states.foldMissing;
          }
          if (payload.operation === 'examine_dossier_item' && same(payload, states.examineRequest)) {
            setData(states.examined);
            return states.examined;
          }
          throw Error('Unexpected fixture request');
        }}
      />
      <output aria-label="Destination de recette">{target}</output>
      <output aria-label="Requête de recette" hidden>
        {last}
      </output>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
