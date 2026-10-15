import { useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Effect } from 'effect';
import WorkshopDelivery from '../src/WorkshopDelivery';
import fixture from './workshopDelivery.fixture.json';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts';
import '../src/style.css';
function Fixture() {
  const [data, setData] = useState<any>(fixture.before),
    [mode, setMode] = useState('before'),
    [unsaved, setUnsaved] = useState(false),
    [busy, setBusy] = useState(false),
    [native, setNative] = useState(true);
  const [scale, setScale] = useState('1'),
    [saveMode, setSaveMode] = useState('normal'),
    [choosing, setChoosing] = useState(false),
    [requests, setRequests] = useState<any[]>([]),
    [copied, setCopied] = useState('');
  const choose = useRef<((value: string | null) => void) | null>(null);
  const perform = async (payload: any) => {
    const { expected_context, ...request } = payload;
    await Effect.runPromise(decodeWorkerPayload(request));
    setRequests((r) => [...r, payload]);
    let result: any;
    if (request.operation === 'inspect_workshop_preparation') result = fixture.offer;
    else if (request.operation === 'freeze_workshop_pieces') result = fixture.frozen;
    else if (request.operation === 'prepare_workshop_export') result = fixture.prepared;
    else if (request.operation === 'publish_workshop_export') result = fixture.published;
    else if (request.operation === 'workshop_delivery_summary') result = fixture.summary;
    else if (request.operation === 'declare_workshop_sent') {
      result = structuredClone(fixture.declared);
      result.project.workshop_transmissions[0].recipient = request.recipient;
      result.workshop_delivery.entries[0].declaration.recipient = request.recipient;
    } else throw Error('Fixture operation forbidden');
    const decoded = await Effect.runPromise(decodeWorkerResponse(result, request.operation));
    if (decoded.project) setData(decoded);
    return decoded;
  };
  const save = async () =>
    saveMode === 'cancel'
      ? null
      : saveMode === 'wait'
        ? await new Promise<string | null>((resolve) => {
            choose.current = resolve;
            setChoosing(true);
          })
        : '/tmp/delivery-fixture-download.zip';
  return (
    <main className="app" style={{ padding: '1rem' }}>
      <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
        <label>
          État
          <select
            value={mode}
            onChange={(e) => {
              setMode(e.target.value);
              setData((fixture as any)[e.target.value]);
              setRequests([]);
            }}
          >
            {['before', 'frozen', 'prepared', 'published', 'declared', 'stale'].map((v) => (
              <option key={v}>{v}</option>
            ))}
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
          <input type="checkbox" checked={native} onChange={(e) => setNative(e.target.checked)} />
          Application native simulée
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
              choose.current?.('/tmp/delivery-fixture-download.zip');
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
        <WorkshopDelivery
          key={mode}
          data={data}
          native={native}
          busy={busy}
          unsaved={unsaved}
          perform={perform}
          save={save}
          copy={async (text) => {
            setCopied(text);
          }}
        />
      </section>
      <output hidden aria-label="Requêtes de recette">
        {JSON.stringify(requests)}
      </output>
      <output hidden aria-label="Résumé copié">
        {copied}
      </output>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
