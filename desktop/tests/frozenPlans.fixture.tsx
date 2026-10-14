import { useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Effect } from 'effect';
import fixture from './cuttingPlan.fixture.json';
import FrozenPlans from '../src/FrozenPlans';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts';
import '../src/style.css';
function Fixture() {
  const [data, setData] = useState(fixture.before);
  const [unsaved, setUnsaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saveMode, setSaveMode] = useState('normal');
  const [choosing, setChoosing] = useState(false);
  const choose = useRef<((path: string | null) => void) | null>(null);
  const [request, setRequest] = useState('');
  const [mode, setMode] = useState('before');
  const [scale, setScale] = useState('1');
  const perform = async (payload: any) => {
    await Effect.runPromise(decodeWorkerPayload(payload));
    setRequest(JSON.stringify(payload));
    let response;
    if (payload.operation === 'inspect_workshop_preparation') response = fixture.offer;
    else if (payload.operation === 'freeze_workshop_pieces') {
      response = fixture.snapshot;
      setData(response);
    } else if (payload.operation === 'export_frozen_plan')
      response = { ...fixture.pdfResponse, file: payload.destination };
    else throw Error('Fixture operation forbidden');
    return await Effect.runPromise(decodeWorkerResponse(response, payload.operation));
  };
  const save = async (options: any) => {
    setRequest(JSON.stringify({ dialog: options }));
    if (saveMode === 'cancel') return null;
    if (saveMode === 'wait') {
      setChoosing(true);
      return await new Promise<string | null>((resolve) => {
        choose.current = resolve;
      });
    }
    return '/tmp/plan-fixture-selected.pdf';
  };
  return (
    <main className="app" style={{ '--ui-scale': scale, padding: '1rem' } as any}>
      <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
        <label>
          État
          <select
            value={mode}
            onChange={(e) => {
              setMode(e.target.value);
              setData((fixture as any)[e.target.value]);
            }}
          >
            <option>before</option>
            <option>snapshot</option>
            <option>changed</option>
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
        <label>
          <input type="checkbox" checked={unsaved} onChange={(e) => setUnsaved(e.target.checked)} />
          Saisie non enregistrée
        </label>
        <label>
          <input type="checkbox" checked={busy} onChange={(e) => setBusy(e.target.checked)} />
          Action en cours
        </label>
        <label>
          Dialogue de recette
          <select value={saveMode} onChange={(e) => setSaveMode(e.target.value)}>
            <option value="normal">Normal</option>
            <option value="cancel">Annulation</option>
            <option value="wait">Attente</option>
          </select>
        </label>
        {choosing && (
          <button
            onClick={() => {
              choose.current?.('/tmp/plan-fixture-selected.pdf');
              choose.current = null;
              setChoosing(false);
            }}
          >
            Choisir le fichier de recette
          </button>
        )}
      </div>
      <section style={{ width: '100%', maxWidth: '60rem', margin: '1rem auto' }}>
        <h1>Dossier atelier</h1>
        <FrozenPlans key={mode} data={data} native busy={busy} unsaved={unsaved} perform={perform} save={save} />
      </section>
      <output aria-label="Requête de recette" hidden>
        {request}
      </output>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
