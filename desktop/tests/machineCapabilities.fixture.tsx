// Real component and request coordinator; simulated worker, no native acceptance.
import React,{useState,useRef} from 'react';
import {createRoot} from 'react-dom/client';
import MachineCapabilities from '../src/MachineCapabilities';
import {createDiagnosticRefresh,emptyDiagnostic,type MachineDiagnostic} from '../src/machineCapabilities';
import '../src/style.css';
import '../src/workbench.css';
function Fixture(){
 const [state,setState]=useState(emptyDiagnostic),[calls,setCalls]=useState(0);
 const pending=useRef<((value:MachineDiagnostic|undefined)=>void)|null>(null);
 const [refresh]=useState(()=>createDiagnosticRefresh(()=>{setCalls(n=>n+1);return new Promise(resolve=>{pending.current=resolve;});},setState));
 function finish(value:MachineDiagnostic|undefined){pending.current?.(value);pending.current=null;}
 return <main style={{maxWidth:1000,margin:'20px auto',padding:16}}><h1>Recette du diagnostic</h1>
 <p>Composant et coordination réels, réponses simulées. Aucun outil local interrogé.</p>
 <MachineCapabilities diagnostic={state.diagnostic} native={true} diagnosing={state.phase==='loading'} busy={false} onRefresh={()=>void refresh()}/>
 <p>Requêtes lancées : {calls} · État : {state.phase}</p>
 <button disabled={!pending.current} onClick={()=>finish({host:{system:'Linux',architecture:'x86_64'},gmsh:{available:true},docker:{available:true},solvers:{aster:{available:true},calculix:{available:true}}})}>Répondre : outils disponibles</button>
 <button disabled={!pending.current} onClick={()=>finish(undefined)}>Répondre : échec du diagnostic</button>
 <button disabled={!pending.current} onClick={()=>finish({host:{system:'Linux',architecture:'aarch64'},gmsh:{available:true},docker:{available:true},solvers:{aster:{available:false,reason:'native_linux_x86_required',detail:'Architecture de recette : ARM'},calculix:{available:false,reason:'image_missing',image:'calculix:test'}}})}>Répondre : ARM et image absente</button>
 <button disabled={!pending.current} onClick={()=>finish({gmsh:{available:true}})}>Répondre : résultat partiel</button>
 </main>;
}
createRoot(document.getElementById('root')!).render(<Fixture/>);
