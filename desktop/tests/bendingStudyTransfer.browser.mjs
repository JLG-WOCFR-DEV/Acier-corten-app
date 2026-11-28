/** Run in the synthetic fixture only. Restore scoped storage and all download/read mocks. */
import {emptyBendingStudy} from '../src/bendingStudy.ts';
import {readStudyTransfer,serializeStudyTransfer} from '../src/bendingStudyTransferModel.ts';
import {syntheticMaterialCurve} from '../src/materialCurve.ts';
export async function exerciseStudyTransfers(){
 if(location.pathname!=='/tests/workshopBending.fixture.html')throw Error('Recette synthétique obligatoire.');
 const key='oxypanel:bending-study:v1:["synthetic-bending-fixture",1,200,300,3]',backup=localStorage.getItem(key),originalText=File.prototype.text,originalClick=HTMLAnchorElement.prototype.click,originalCreate=URL.createObjectURL;
 const reports=[],blobs=new Map();let downloaded,resolveDelayed;
 const check=(name,condition)=>{if(!condition)throw Error(`Échec : ${name}`);reports.push(name);};
 const wait=()=>new Promise(r=>setTimeout(r,40));
 const until=async predicate=>{const end=performance.now()+4000;while(!predicate()){if(performance.now()>end)throw Error('Condition de recette non atteinte.');await new Promise(r=>setTimeout(r,15));}};
 const button=name=>[...document.querySelectorAll('button')].find(e=>(e.getAttribute('aria-label')??e.textContent)===name);
 const status=()=>document.querySelector('.study-transfer-status')?.textContent??'';
 const saved=()=>JSON.parse(localStorage.getItem(key));
 const value=(label,text)=>{const e=document.querySelector(`[aria-label="${label}"]`);Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,text);e.dispatchEvent(new Event('input',{bubbles:true}));};
 const upload=(text,name='dossier-test.json',label='Fichier dossier de pliage JSON')=>{const e=document.querySelector(`[aria-label="${label}"]`),dt=new DataTransfer();dt.items.add(new File([text],name,{type:'application/json'}));e.files=dt.files;e.dispatchEvent(new Event('change',{bubbles:true}));};
 const panel={width_mm:200,height_mm:300,thickness_mm:3};
 const incoming={...emptyBendingStudy(),grade:'MATIÈRE FICTIVE — RECETTE',deliveryState:'SYNTHÉTIQUE',certificate:'CERTIFICAT FICTIF',minRadiusMm:4,limitSource:'LIMITE FICTIVE',limitsApplicable:true,materialCurve:syntheticMaterialCurve()};
 const json=serializeStudyTransfer(incoming,panel),preview=()=>document.querySelector('.study-transfer-preview');
 const open=async()=>{button('Ouvrir le panneau ajouré').click();await until(()=>document.querySelector('dialog'));document.querySelector('.bend-study').open=true;};
 try{
  if(document.querySelector('dialog')){button('Fermer').click();await until(()=>!document.querySelector('dialog'));}
  await open();value('Nuance exacte','SAISIE INITIALE À CONSERVER');await until(()=>saved()?.study.grade==='SAISIE INITIALE À CONSERVER');
  const before=localStorage.getItem(key);upload(json);await until(preview);
  check('valid file shows preview without changing draft',localStorage.getItem(key)===before&&button('Remplacer le dossier courant')&&!button('Remplacer le dossier courant').disabled);
  document.querySelector('.study-transfer-preview details').open=true;
  check('comparison covers all fields and empty replacements',document.querySelectorAll('.study-transfer-preview tbody tr').length===16&&preview().textContent.includes('SAISIE INITIALE À CONSERVER')&&preview().textContent.includes('CERTIFICAT FICTIF'));
  button('Annuler l’import').click();await until(()=>!preview());check('cancel retains every previous value',localStorage.getItem(key)===before);
  upload(json);await until(preview);value('Nuance exacte','SAISIE APRÈS APERÇU');await until(()=>!preview()&&status().includes('a changé'));check('editing current dossier invalidates pending replacement',saved().study.grade==='SAISIE APRÈS APERÇU'&&status().includes('a changé'));
  upload(JSON.stringify({...JSON.parse(json),stock:{...panel,thickness_mm:4}}));await until(preview);
  check('incompatible stock prevents replacement',button('Remplacer le dossier courant').disabled&&preview().textContent.includes('Épaisseur du dossier : 4 mm')&&saved().study.grade==='SAISIE APRÈS APERÇU');
  upload('{');await until(()=>status().includes('Import refusé'));check('malformed JSON retains previous draft',!preview()&&saved().study.grade==='SAISIE APRÈS APERÇU');
  upload('x'.repeat(100001));await until(()=>status().includes('100 000'));check('oversized file retains previous draft',saved().study.grade==='SAISIE APRÈS APERÇU');
  upload(json.replace('"width_mm": 200','"width_mm": 200, "width_mm": 201'));await until(()=>status().includes('dupliquée'));check('duplicate keys refused in real file picker path',!preview()&&saved().study.grade==='SAISIE APRÈS APERÇU');
  File.prototype.text=function(){if(this.name==='delayed-dossier.json'||this.name==='delayed-curve.json')return new Promise(resolve=>{resolveDelayed=()=>resolve(this.name==='delayed-curve.json'?JSON.stringify({...syntheticMaterialCurve(),source:'COURBE RETARDÉE'}):json)});return originalText.call(this);};
  upload('{}','delayed-dossier.json');await until(()=>!!resolveDelayed);value('Nuance exacte','SAISIE PENDANT LECTURE');await until(()=>saved().study.grade==='SAISIE PENDANT LECTURE');resolveDelayed();await wait();
  check('late read cannot overwrite concurrent edit or leave a pending preview',!preview()&&saved().study.grade==='SAISIE PENDANT LECTURE'&&!button('Annuler la lecture'));
  resolveDelayed=undefined;upload('{}','delayed-dossier.json');await until(()=>!!resolveDelayed);button('Annuler la lecture').click();resolveDelayed();await wait();check('cancelled read cannot create replacement preview',!preview()&&status().includes('annulé'));
  resolveDelayed=undefined;upload('{}','delayed-dossier.json');await until(()=>!!resolveDelayed);const latest=serializeStudyTransfer({...incoming,certificate:'DERNIER FICHIER'},panel);upload(latest);await until(preview);resolveDelayed();await wait();
  check('latest file wins even if first selection finishes last',preview().textContent.includes('DERNIER FICHIER'));
  button('Remplacer le dossier courant').click();await until(()=>saved().study.certificate==='DERNIER FICHIER'&&!preview());
  check('explicit replacement persists complete dossier with applicability reset',saved().schema_version===2&&!saved().study.limitsApplicable&&saved().study.materialCurve.points.length===4&&document.querySelector('[aria-label="Nuance exacte"]').value===incoming.grade);
  check('successful import explains remaining confirmation',status().includes('Dossier importé')&&status().includes('reconfirmer'));
  URL.createObjectURL=function(blob){const url=originalCreate.call(URL,blob);blobs.set(url,blob);return url;};
  HTMLAnchorElement.prototype.click=function(){if(this.download.startsWith('dossier-pliage-')){downloaded={name:this.download,blob:blobs.get(this.href)};return;}return originalClick.call(this);};
  button('Exporter le dossier JSON').click();await until(()=>downloaded);const exported=readStudyTransfer(await downloaded.blob.text());
  check('download contains complete portable dossier with unchanged storage',downloaded.name==='dossier-pliage-panneau-1.json'&&exported.study.certificate==='DERNIER FICHIER'&&exported.stock.thickness_mm===3&&!exported.study.limitsApplicable);
  resolveDelayed=undefined;upload('{}','delayed-curve.json','Fichier courbe JSON');await until(()=>!!resolveDelayed);upload(serializeStudyTransfer({...incoming,materialCurve:null},panel));await until(preview);button('Remplacer le dossier courant').click();await until(()=>saved().study.materialCurve===null);resolveDelayed();await wait();
  check('complete dossier replacement cancels earlier curve-file read',saved().study.materialCurve===null&&!document.querySelector('.curve-origin'));
  button('Fermer').click();await until(()=>!document.querySelector('dialog'));await open();
  check('imported references survive reopening without applicability',document.querySelector('[aria-label="Référence du certificat matière"]').value==='CERTIFICAT FICTIF'&&!saved().study.limitsApplicable);
  resolveDelayed=undefined;upload('{}','delayed-dossier.json');await until(()=>!!resolveDelayed);button('Fermer').click();await until(()=>!document.querySelector('dialog'));const closed=localStorage.getItem(key);resolveDelayed();await wait();
  check('late read after closure cannot change storage',localStorage.getItem(key)===closed);
  return {passed:reports.length,checks:reports};
 }finally{
  File.prototype.text=originalText;HTMLAnchorElement.prototype.click=originalClick;URL.createObjectURL=originalCreate;
  if(document.querySelector('dialog'))button('Fermer')?.click();
  if(backup===null)localStorage.removeItem(key);else localStorage.setItem(key,backup);
 }
}
