// Deterministic React-level failures, without modifying the production loader.
import React,{lazy,Suspense,useState} from 'react';
import {createRoot} from 'react-dom/client';
import View3DBoundary from '../src/View3DBoundary';
import {currentDebug} from '../src/debugLog';
import '../src/style.css';
import '../src/workbench.css';
const Unavailable=lazy(()=>Promise.reject(new Error('PRO83: module 3D introuvable')));
function Broken():React.ReactNode{throw new Error('PRO83: rendu 3D interrompu');}
function Fixture(){
 const [view,setView]=useState('2d'),[name,setName]=useState('Panneau témoin'),[journal,setJournal]=useState('');
 return <main style={{padding:24}}><h1>Recette erreur de vue 3D</h1>
 <p>Erreurs simulées ; aucune panne de solveur ni donnée utilisateur.</p>
 <label>Nom conservé <input aria-label="Nom conservé" value={name} onChange={e=>setName(e.target.value)}/></label>
 <nav aria-label="Navigation témoin"><button onClick={()=>setView('module')}>Simuler un module absent</button><button onClick={()=>setView('render')}>Simuler une erreur de rendu</button><button onClick={()=>setView('valid')}>Ouvrir une vue valide</button></nav>
 <section aria-label="Résultats conservés"><h2>Résultats conservés</h2><p>Masse témoin : 12 kg</p></section>
 {view==='2d'?<p role="status">Dessin 2D disponible</p>:<View3DBoundary key={view} onExit={()=>setView('2d')}><Suspense fallback={<p role="status">Chargement…</p>}>
 {view==='module'?<Unavailable/>:view==='render'?<Broken/>:<p role="status">Vue valide disponible</p>}
 </Suspense></View3DBoundary>}
 <button onClick={()=>setJournal(currentDebug().map(e=>e.text).join('\n'))}>Lire le journal</button><pre aria-label="Journal témoin">{journal}</pre>
 </main>;
}
createRoot(document.getElementById('root')!).render(<Fixture/>);
