import React,{useState} from 'react';
import {createRoot} from 'react-dom/client';
import ProjectVariantDialog from '../src/ProjectVariantDialog';
import '../src/style.css';
function Fixture(){
 const [open,setOpen]=useState(false),[busy,setBusy]=useState(false),[created,setCreated]=useState('');
 return <main style={{padding:24}}><h1>Recette variante indépendante</h1><p>Dialogue réel, création simulée ; aucun projet utilisateur modifié.</p>
 <button onClick={()=>setOpen(true)}>Créer une variante</button><p role="status">{created?`Nom transmis : ${created}`:'Aucune copie demandée'}</p>
 {open&&<ProjectVariantDialog name="Ramures" busy={busy} error="" onClose={()=>setOpen(false)} onCreate={name=>{setCreated(name);setBusy(true);}}/>}
 </main>;
}
createRoot(document.getElementById('root')!).render(<Fixture/>);
