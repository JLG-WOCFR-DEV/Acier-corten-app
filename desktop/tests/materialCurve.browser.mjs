/** Actual React import regression checks. Run only on workshopBending.fixture.html.
 * Backs up its revision-scoped draft; restores File.text and storage even on failure.
 */
import {syntheticMaterialCurve} from '../src/materialCurve.ts';
export async function exerciseMaterialCurveImports(){
 if(location.pathname!=='/tests/workshopBending.fixture.html')throw Error('Recette synthétique obligatoire.');
 const key='oxypanel:bending-study:v1:["synthetic-bending-fixture",1,200,300,3]',backup=localStorage.getItem(key),originalText=File.prototype.text;
 const reports=[];let resolveDelayed;
 const check=(name,condition)=>{if(!condition)throw Error(`Échec : ${name}`);reports.push(name);};
 const until=async predicate=>{const end=performance.now()+3000;while(!predicate()){if(performance.now()>end)throw Error('Condition de recette non atteinte.');await new Promise(r=>setTimeout(r,15));}};
 const button=name=>[...document.querySelectorAll('button')].find(e=>(e.getAttribute('aria-label')??e.textContent)===name);
 const value=(label,text)=>{const e=document.querySelector(`[aria-label="${label}"]`);Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,text);e.dispatchEvent(new Event('input',{bubbles:true}));};
 const upload=(text,name='material-curve-test.json')=>{const e=document.querySelector('[aria-label="Fichier courbe JSON"]'),dt=new DataTransfer();dt.items.add(new File([text],name,{type:'application/json'}));e.files=dt.files;e.dispatchEvent(new Event('change',{bubbles:true}));};
 const saved=()=>JSON.parse(localStorage.getItem(key));
 const c={...syntheticMaterialCurve(),grade:'NUANCE FICTIVE QA',delivery_state:'ÉTAT FICTIF QA',source:'RECETTE LOGICIELLE EXTERNE FICTIVE',provenance:'declared_external',test_orientation:'longitudinal',temperature_C:20};
 try{
  if(!document.querySelector('dialog'))button('Ouvrir le panneau ajouré').click();
  await until(()=>document.querySelector('[aria-label="Fichier courbe JSON"]'));
  document.querySelector('.bend-study').open=true;
  upload(JSON.stringify(c));await until(()=>saved()?.study.materialCurve?.source===c.source);
  check('file import and schema-2 persistence',saved().schema_version===2&&document.querySelectorAll('.curve-points-table tbody tr').length===4);
  upload(JSON.stringify({...c,units:{stress:'Pa',strain:'1'}}));await until(()=>document.querySelector('.curve-import-status').textContent.includes('Import refusé'));
  check('invalid units retain previous curve',saved().study.materialCurve.source===c.source);
  upload('x'.repeat(100001));await until(()=>document.querySelector('.curve-import-status').textContent.includes('100 000'));
  check('oversized file retains previous curve',saved().study.materialCurve.points.length===4);
  File.prototype.text=function(){if(this.name==='material-curve-delayed-test.json')return new Promise(resolve=>{resolveDelayed=()=>resolve(JSON.stringify({...c,source:'RECETTE RETARDÉE'}))});return originalText.call(this);};
  upload('{}','material-curve-delayed-test.json');await until(()=>!!resolveDelayed);
  value('Nuance exacte','SAISIE CONSERVÉE PENDANT LECTURE');await until(()=>saved().study.grade==='SAISIE CONSERVÉE PENDANT LECTURE');
  resolveDelayed();await until(()=>saved().study.materialCurve.source==='RECETTE RETARDÉE');
  check('async import preserves concurrent dossier edits',saved().study.grade==='SAISIE CONSERVÉE PENDANT LECTURE');
  resolveDelayed=undefined;upload('{}','material-curve-delayed-test.json');await until(()=>!!resolveDelayed);
  upload(JSON.stringify({...c,source:'DERNIÈRE RECETTE'}));await until(()=>saved().study.materialCurve.source==='DERNIÈRE RECETTE');
  resolveDelayed();await new Promise(r=>setTimeout(r,30));check('late previous file cannot overwrite latest selection',saved().study.materialCurve.source==='DERNIÈRE RECETTE');
  button('Reporter nuance, état et source').click();await until(()=>saved().study.grade===c.grade);
  check('identity adoption affects preparatory dossier explicitly',saved().study.deliveryState===c.delivery_state&&saved().study.curveSource==='DERNIÈRE RECETTE');
  button('Fermer').click();await until(()=>!document.querySelector('dialog'));
  button('Ouvrir le panneau ajouré').click();await until(()=>document.querySelector('.curve-origin'));
  check('curve restored after reopening',document.querySelector('.curve-origin').textContent.includes('DERNIÈRE RECETTE'));
  document.querySelector('.bend-study').open=true;
  resolveDelayed=undefined;upload('{}','material-curve-delayed-test.json');await until(()=>!!resolveDelayed);
  button('Fermer').click();await until(()=>!document.querySelector('dialog'));const before=localStorage.getItem(key);resolveDelayed();await new Promise(r=>setTimeout(r,30));
  check('late import after dialog close cannot write storage',localStorage.getItem(key)===before);
  return {passed:reports.length,checks:reports};
 }finally{
  File.prototype.text=originalText;
  if(document.querySelector('dialog'))button('Fermer')?.click();
  if(backup===null)localStorage.removeItem(key);else localStorage.setItem(key,backup);
 }
}
