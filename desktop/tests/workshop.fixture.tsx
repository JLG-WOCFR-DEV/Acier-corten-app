import {useState} from 'react';
import {createRoot} from 'react-dom/client';
import WorkshopProfile from '../src/WorkshopProfile';
import type {WorkshopState} from '../src/workshopForm';
import initial from './workshop.fixture.json';
import '../src/style.css';
import '../src/workbench.css';
function Fixture(){
 const [open,setOpen]=useState(false),[data,setData]=useState(initial as WorkshopState),[fail,setFail]=useState(false);
 async function perform(payload:Record<string,any>){
  if(payload.operation==='load_workshop_profile')return structuredClone(data);
  if(fail)return undefined;
  const next={...data,etag:String(data.profile.revision+1).repeat(64),profile:{...payload.profile,revision:data.profile.revision+1}};
  setData(next);return structuredClone(next);
 }
 return <main style={{padding:24}}><h1>Profil atelier — recette</h1><p>Composant réel ; worker simulé. Aucune règle atelier réelle ni calcul.</p>
 <label><input type="checkbox" checked={fail} onChange={e=>setFail(e.target.checked)}/>Simuler un échec d’enregistrement</label>
 <button onClick={()=>setOpen(true)}>Ouvrir le profil</button><p>Révision simulée enregistrée : {data.profile.revision}</p>
 {open&&<WorkshopProfile path="fixture-workshop-pro96" perform={perform} onClose={()=>setOpen(false)}/>}
 </main>;
}
createRoot(document.getElementById('root')!).render(<Fixture/>);
