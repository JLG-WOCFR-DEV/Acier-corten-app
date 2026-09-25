// Browser integration fixture: real component, simulated worker; not native acceptance.
import React,{useState} from 'react';
import {createRoot} from 'react-dom/client';
import VariantNames from '../src/VariantNames';
import '../src/style.css';
import '../src/workbench.css';
function Fixture(){
 const [study,setStudy]=useState({id:'names-recovery-fixture',panel:1,name:'Lot enregistré',identity:{version:0},variants:[{index:1,thickness_mm:1,name:'Tôle fine'},{index:2,thickness_mm:3,name:'Tôle épaisse'}]});
 const [visible,setVisible]=useState(true),[fail,setFail]=useState(false),[busy,setBusy]=useState(false),[message,setMessage]=useState('');
 async function perform(payload:Record<string,any>){
  setBusy(true);await new Promise(resolve=>setTimeout(resolve,50));setBusy(false);
  if(fail){setMessage('Échec simulé : aucun nom enregistré.');return;}
  if(payload.operation!=='rename_variant_study')throw Error('Opération hors recette');
  const updated={...study,name:payload.names.name.trim(),identity:{version:study.identity.version+1},variants:study.variants.map(v=>({...v,name:payload.names.variants[String(v.index)].trim()}))};
  setStudy(updated);setMessage('Noms appliqués par le worker simulé.');
  return {path:'/fixture/names-recovery',variant_studies:[updated]};
 }
 return <main style={{maxWidth:750,margin:'24px auto',padding:20}}><h1>Recette — récupération des noms</h1><p>Composant réel, worker simulé. Cette page ne valide pas Tauri.</p>
  <button onClick={()=>setVisible(!visible)}>{visible?'Masquer le formulaire':'Rouvrir le formulaire'}</button>
  <button onClick={()=>setStudy({...study,name:'Nom modifié ailleurs',identity:{version:study.identity.version+1}})}>Modifier les noms enregistrés ailleurs</button>
  <label><input type="checkbox" checked={fail} onChange={e=>setFail(e.target.checked)}/>Simuler un échec de sauvegarde</label>
  <p role="status">{message}</p>
  {visible&&<VariantNames key={study.identity.version} study={study} path="/fixture/names-recovery" disabled={busy} perform={perform} onCopy={()=>{}}/>}
  <p>Noms enregistrés : {study.name} · {study.variants.map(v=>v.name).join(' · ')}</p>
 </main>;
}
createRoot(document.getElementById('root')!).render(<Fixture/>);
