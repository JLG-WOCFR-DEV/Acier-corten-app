import {useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import WorkshopBending from '../src/WorkshopBending';
import type {ViewData} from '../src/plateGeometry';
import '../src/theme/atelier.css';
import '../src/style.css';
const data:ViewData={schema_version:1,kind:'geometry',panel:1,current:true,width_mm:200,height_mm:300,thickness_mm:3,mass_kg:1.37061,weight_N:13.4400946065,weight_reference_m_s2:9.80665,revision_id:'synthetic-bending-fixture',polygons:[{outer:[[0,0],[200,0],[200,300],[0,300]],holes:[[[85,120],[115,120],[115,180],[85,180]]]}]};
function Fixture(){
 const [open,setOpen]=useState(false),[fail,setFail]=useState(false),[theme,setTheme]=useState('dark');
 useEffect(()=>{document.documentElement.className=theme;},[theme]);
 useEffect(()=>{
  if(!fail)return;const original=HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext=function(type:string,...args:any[]):any{return type.startsWith('webgl')?null:original.apply(this,[type,...args] as any)} as typeof original;
  return()=>{HTMLCanvasElement.prototype.getContext=original;};
 },[fail]);
 return <main style={{padding:24}}><h1>Recette pliage atelier</h1><p>Données synthétiques ; aucun matériau qualifié, fichier utilisateur ou solveur.</p><label>Thème<select aria-label="Thème de la recette" value={theme} onChange={e=>setTheme(e.target.value)}><option value="dark">Sombre</option><option value="light">Clair</option></select></label><label><input type="checkbox" checked={fail} onChange={e=>setFail(e.target.checked)}/>Simuler WebGL indisponible</label><button onClick={()=>setOpen(true)}>Ouvrir le panneau ajouré</button>{open&&<WorkshopBending data={data} materialName="Matière fictive de recette" onClose={()=>setOpen(false)}/>}</main>;
}
createRoot(document.getElementById('root')!).render(<Fixture/>);
