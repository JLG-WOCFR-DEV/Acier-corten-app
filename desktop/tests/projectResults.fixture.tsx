import React,{useState} from 'react';
import {createRoot} from 'react-dom/client';
import ProjectResultsComparison from '../src/ProjectResultsComparison';
import data from './projectResults.data.json';
import '../src/style.css';
import '../src/workbench.css';
import '../src/localProjects.css';
function Fixture(){const [busy,setBusy]=useState(false),[mode,setMode]=useState('normal');
 async function perform(payload:Record<string,any>){setBusy(true);try{
  if(mode==='failure')throw new Error('Échec de lecture simulé');
  if(payload.operation==='project_result_choices')return structuredClone(data.choices);
  const comparison=structuredClone(data.comparison);
  if(mode==='incompatible')return {...comparison,compatible:false,delta_b_minus_a:null,views:null,differences:['Charges différentes'],view_reasons:['Charges différentes']};
  return comparison;
 }finally{setBusy(false)}}
 return <main style={{padding:24,maxWidth:1200,margin:'auto'}}><h1>Recette résultats de projets</h1><p>Deux lectures du même calcul réel conservé dans deux projets ; écarts nuls attendus. Transport simulé, aucun calcul.</p><label>Scénario <select value={mode} onChange={e=>setMode(e.target.value)}><option value="normal">Résultats conservés</option><option value="failure">Échec de lecture</option><option value="incompatible">Cas incompatibles</option></select></label><ProjectResultsComparison paths={['/fixture/0','/fixture/1']} busy={busy} perform={perform}/></main>}
createRoot(document.getElementById('root')!).render(<Fixture/>);
