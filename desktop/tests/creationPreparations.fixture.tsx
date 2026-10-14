import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import CreationPreparations from '../src/CreationPreparations';
import recorded from './creationPreparations.fixture.json';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
import '../src/motifGallery.css';
const requests: Record<string, any>[] = [];
export const fixtureControl = { requests };
function Fixture() {
  const [unsaved, setUnsaved] = useState(false), [busy, setBusy] = useState(false), [size,setSize] = useState('100');
  const [lastRequest,setLastRequest] = useState('');
  const [longName,setLongName] = useState(false);
  return <main className="motif-library" style={{fontSize: Number(size)*.13+'px'}}>
    <h1>Bibliothèque</h1>
    <label>Taille du texte <select aria-label="Taille du texte" value={size} onChange={e=>{setSize(e.target.value);document.documentElement.style.fontSize=Number(e.target.value)*.13+'px';}}><option>100</option><option>200</option></select></label>
    <label><input type="checkbox" checked={unsaved} onChange={e=>setUnsaved(e.target.checked)}/>Saisie non enregistrée</label>
    <label><input type="checkbox" checked={busy} onChange={e=>setBusy(e.target.checked)}/>Action en cours</label>
    <label><input type="checkbox" checked={longName} onChange={e=>setLongName(e.target.checked)}/>Nom long</label>
    <CreationPreparations preparations={recorded.pending_creations.map(row=>({...row,name:longName?'V'.repeat(120):row.name}))} unreadable={recorded.unreadable_creations} busy={busy} unsaved={unsaved} perform={async request=>{requests.push(request);setLastRequest(JSON.stringify(request));return undefined;}} />
    <details><summary>Trace de recette</summary><output aria-label="Action demandée">{lastRequest}</output></details>
  </main>;
}
createRoot(document.getElementById('root')!).render(<Fixture/>);
