import {useEffect,useState} from 'react';
import {currentDebug,formatDebug,subscribeDebug,type DebugEvent} from './debugLog';

export default function DebugPanel({onClose}:{onClose:()=>void}){
 const [rows,setRows]=useState<DebugEvent[]>(currentDebug);
 useEffect(()=>subscribeDebug(setRows),[]);
 async function copy(){
  const text=formatDebug(rows);
  try{await navigator.clipboard.writeText(text);}catch{/* presse-papiers refusé */}
 }
 return <aside className="debug-panel" aria-label="Journal de débogage">
  <header><strong>Journal de débogage</strong><span>{rows.length} ligne{rows.length>1?'s':''}</span><button onClick={copy}>Copier</button><button onClick={onClose}>Fermer</button></header>
  <p>Les opérations du worker et le rendu 3D. Avec <code>ACIER_CORTEN_DEBUG</code>, la même cause d’échec est aussi écrite dans le fichier indiqué.</p>
  <ol>{rows.length===0&&<li>Aucune trace pour l’instant.</li>}{rows.map((row,index)=><li key={`${row.at}-${index}`} data-level={row.level}><time>{row.at.slice(11,19)}</time> {row.text}</li>)}</ol>
 </aside>;
}