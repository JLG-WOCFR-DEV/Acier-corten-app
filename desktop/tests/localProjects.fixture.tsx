import React,{useState} from 'react';
import {createRoot} from 'react-dom/client';
import LocalProjects,{type Draft} from '../src/LocalProjects';
import '../src/style.css';
import '../src/motifGallery.css';
const summary:NonNullable<Draft['summary']>={updated_utc:'2026-09-26T12:00:00Z',source_name:'ramures.svg',source_sha256:'a'.repeat(64),revision:'revision-test',dirty:false,settings:{thickness_mm:3,panels:1,panel_width_mm:900,panel_height_mm:1800,gap_mm:30,density_kg_m3:7850},material:{name:'Acier expérimental',E_MPa:210000,poisson:.3,density_kg_m3:7850},loads:{pressure_MPa:.001,gravity_m_s2:[0,-9.80665,0]},support:'clamped_perimeter',raster:{threshold:128,invert:false}};
const rows:Draft[]=[{path:'/fixture/original',name:'Ramures',state:'ready',summary},{path:'/fixture/variante',name:'Ramures — essai 1 mm',state:'ready',summary:{...summary,origin_name:'Ramures',dirty:true,settings:{...summary.settings,thickness_mm:1},material:{...summary.material,E_MPa:180000}}},{path:'/fixture/troisieme',name:'Troisième projet',state:'ready',summary},{path:'/fixture/ancien',name:'Ancien résumé',state:'ready'},{path:'/fixture/incomplet',name:'Copie interrompue',state:'incomplete',error:'Projet incomplet, fichiers conservés.'}];
function Fixture(){const [items,setItems]=useState(rows),[opened,setOpened]=useState('Aucun projet ouvert');return <main style={{padding:24,maxWidth:1100,margin:'auto'}}><h1>Recette projets locaux</h1><p>Données simulées, composant réel ; aucune écriture ni calcul.</p><p role="status">{opened}</p><LocalProjects drafts={items} busy={false} onOpen={path=>setOpened(path)} onRefresh={()=>setItems(items.filter(row=>row.path!=='/fixture/variante'))}/></main>}
createRoot(document.getElementById('root')!).render(<Fixture/>);
