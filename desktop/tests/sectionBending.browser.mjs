/** Exercise the real React bench on a synthetic revision; restore storage and
 * download interception in finally. No panel solver or user project is used. */
import {syntheticMaterialCurve} from '../src/materialCurve.ts';
/** Mobile axis labels at the software dimension boundaries, including tiny
 * physical values requiring scientific notation. Uses its own scoped draft. */
export async function exerciseSectionShapeExtremes(){
 if(location.pathname!=='/tests/workshopBending.fixture.html')throw Error('Recette synthétique obligatoire.');
 const key='oxypanel:bending-study:v1:["synthetic-bending-fixture",1,200,300,3]',backup=localStorage.getItem(key),checks=[];
 const button=name=>[...document.querySelectorAll('button')].find(e=>(e.getAttribute('aria-label')??e.textContent)===name);
 const until=async p=>{const end=performance.now()+3000;while(!p()){if(performance.now()>end)throw Error('Condition de recette non atteinte.');await new Promise(r=>setTimeout(r,15));}};
 const field=(label,value)=>{const e=document.querySelector(`[aria-label="${label}"]`);Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,String(value));e.dispatchEvent(new Event('input',{bubbles:true}));};
 try{
  await until(()=>document.querySelector('dialog')||button('Ouvrir le panneau ajouré'));
  if(!document.querySelector('dialog'))button('Ouvrir le panneau ajouré').click();
  await until(()=>document.querySelector('.bend-study'));document.querySelector('.bend-study').open=true;
  const c={...syntheticMaterialCurve(),thickness_range_mm:[.001,100],source:'Recette dimensions extrêmes, matière fictive'},file=new File([JSON.stringify(c)],'shape-dimensions-test.json',{type:'application/json'}),dt=new DataTransfer();dt.items.add(file);
  const input=document.querySelector('[aria-label="Fichier courbe JSON"]');input.files=dt.files;input.dispatchEvent(new Event('change',{bubbles:true}));
  await until(()=>document.querySelector('.curve-origin')?.textContent.includes(c.source));await new Promise(r=>setTimeout(r,30));document.querySelector('.section-bench').open=true;
  const cases=[];
  for(const [thickness,length] of [[.001,.01],[3,60],[100,10000]]){
   field('Courbure imposée au coupon',0);field('Largeur du coupon',5);field('Épaisseur du coupon',thickness);field('Longueur de référence du coupon',length);
   await until(()=>document.querySelector('.coupon-chart'));await new Promise(r=>setTimeout(r,25));
   const s=document.querySelector('[aria-label="Amplification verticale de la forme"]');s.value='1';s.dispatchEvent(new Event('change',{bubbles:true}));await new Promise(r=>setTimeout(r,25));
   const svg=document.querySelector('.coupon-chart'),outside=[...svg.querySelectorAll('text')].filter(e=>{const b=e.getBBox();return b.x<0||b.x+b.width>560||b.y<0||b.y+b.height>310}).map(e=>e.textContent);
   const dialog=document.querySelector('dialog');if(outside.length||dialog.scrollWidth>dialog.clientWidth)throw Error(`Débordement pour ${thickness}/${length} mm : ${outside.join(', ')}`);
   cases.push({thicknessMm:thickness,lengthMm:length,clipped:outside});checks.push(`mobile shape axes fit for thickness ${thickness} mm / length ${length} mm`);
  }
  return {passed:checks.length,checks,cases};
 }finally{
  if(document.querySelector('dialog'))button('Fermer')?.click();
  if(backup===null)localStorage.removeItem(key);else localStorage.setItem(key,backup);
 }
}
export async function exerciseSectionBendingBench(){
 if(location.pathname!=='/tests/workshopBending.fixture.html')throw Error('Recette synthétique obligatoire.');
 const key='oxypanel:bending-study:v1:["synthetic-bending-fixture",1,200,300,3]',backup=localStorage.getItem(key);
 const create=URL.createObjectURL,revoke=URL.revokeObjectURL,click=HTMLAnchorElement.prototype.click;
 const checks=[];let captured;
 const check=(name,condition)=>{if(!condition)throw Error(`Échec : ${name}`);checks.push(name);};
 const until=async predicate=>{const end=performance.now()+3000;while(!predicate()){if(performance.now()>end)throw Error('Condition de recette non atteinte.');await new Promise(r=>setTimeout(r,15));}};
 const button=name=>[...document.querySelectorAll('button')].find(e=>(e.getAttribute('aria-label')??e.textContent)===name);
 const field=(label,text)=>{const e=document.querySelector(`[aria-label="${label}"]`);Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,text);e.dispatchEvent(new Event('input',{bubbles:true}));};
 const upload=c=>{const e=document.querySelector('[aria-label="Fichier courbe JSON"]'),dt=new DataTransfer();dt.items.add(new File([JSON.stringify(c)],'bench-test.json',{type:'application/json'}));e.files=dt.files;e.dispatchEvent(new Event('change',{bubbles:true}));};
 const bench=()=>document.querySelector('.section-bench'),result=()=>bench().querySelector('.bench-results');
 try{
  await until(()=>document.querySelector('dialog')||button('Ouvrir le panneau ajouré'));
  if(!document.querySelector('dialog'))button('Ouvrir le panneau ajouré').click();
  await until(()=>document.querySelector('.bend-study'));document.querySelector('.bend-study').open=true;
  button('Explorer une courbe fictive').click();await until(()=>bench());await new Promise(r=>setTimeout(r,30));bench().open=true;
  check('synthetic curve opens independent plastic section with residual stresses',bench().textContent.includes('Matière synthétique')&&bench().querySelector('.bench-state').textContent.includes('Plastification')&&!!bench().querySelector('.bench-unloaded'));
  const shape=()=>bench().querySelector('.coupon-preview'),tip=line=>line.getAttribute('points').trim().split(' ').at(-1).split(',').map(Number);
  const comparison=()=>bench().querySelector('.bench-comparison-results');
  check('comparison starts empty with clear action disabled',!comparison()&&button('Effacer l’étape mémorisée').disabled);
  check('coupon shape initially compares physical loaded and residual displacement',shape().textContent.includes('Forme après décharge complète')&&shape().querySelector('select').value==='1'&&Number.isFinite(tip(shape().querySelector('.coupon-current'))[1])&&shape().querySelectorAll('dd').length===2);
  const initialK=Number(document.querySelector('[aria-label="Courbure imposée au coupon"]').value),initialMoment=result().querySelector('dd').textContent;
  button('Mémoriser cette étape').click();await until(()=>comparison());
  field('Courbure imposée au coupon','0');await until(()=>bench().querySelector('.bench-state').textContent.includes('élastique'));
  check('changing coupon curvature immediately removes remembered comparison',!comparison()&&button('Effacer l’étape mémorisée').disabled);
  check('zero curvature displays elastic section and exact zero residual',result().textContent.includes('Courbure résiduelle du coupon0 mm⁻¹')&&result().querySelector('dd').textContent==='0 N·mm');
  check('undeformed coupon displays exact zero displacement at both states',[...shape().querySelectorAll('dd')].every(e=>e.textContent==='0 mm')&&shape().querySelector('.coupon-current').getAttribute('points')===shape().querySelector('.coupon-loaded').getAttribute('points'));
  field('Courbure imposée au coupon',String(-initialK));await until(()=>result().querySelector('dd').textContent.startsWith('-'));
  check('negative curvature reverses moment with stable profile',result().querySelector('dd').textContent===`-${initialMoment}`&&!!bench().querySelector('.bench-unloaded'));
  check('negative section curvature produces positive physical displacement',[...shape().querySelectorAll('dd')].every(e=>!e.textContent.startsWith('-')&&e.textContent!=='0 mm')&&tip(shape().querySelector('.coupon-loaded'))[1]<Number(shape().querySelector('.coupon-flat').getAttribute('y1')));
  field('Courbure imposée au coupon','');await until(()=>!result());
  check('empty input removes stale results and disables export',bench().querySelector('[role="alert"]').textContent.includes('nombres finis')&&button('Exporter le rapport du banc').disabled&&!bench().querySelector('.bench-chart,.coupon-chart'));
  field('Courbure imposée au coupon','.1');await until(()=>bench().querySelector('[role="alert"]').textContent.includes('1 %'));
  check('large strain is refused instead of presenting a result',!result()&&button('Exporter le rapport du banc').disabled);
  button('Rétablir le coupon de départ').click();await until(()=>!!result());
  field('Épaisseur du coupon','.4');await until(()=>!result());
  check('coupon outside imported thickness domain is refused',bench().querySelector('[role="alert"]').textContent.includes('intervalle déclaré'));
  button('Rétablir le coupon de départ').click();await until(()=>!!result());
  const cycle=document.querySelector('.bend-check input');if(!cycle.checked)cycle.click();await until(()=>bench().querySelector('.bench-cycle-note'));
  check('geometric repeat mode explicitly leaves mechanical cycles uncomputed',bench().querySelector('.bench-cycle-note').textContent.includes('Un seul chargement monotone'));
  button('Sous charge').click();await until(()=>bench().querySelector('.bench-unload-state').textContent.includes('charge initiale'));
  const currentMoment=()=>bench().querySelector('.bench-current-results dd').textContent;
  check('peak selection reproduces loaded moment without a false residual label',currentMoment()===result().querySelector('dd').textContent&&!!bench().querySelector('.bench-current')&&!bench().querySelector('.bench-unloaded'));
  check('loaded step overlays both coupon centrelines exactly',shape().querySelector('.coupon-current').getAttribute('points')===shape().querySelector('.coupon-loaded').getAttribute('points'));
  button('Mémoriser cette étape').click();await until(()=>comparison());
  check('remembering loaded step gives four exact zero signed differences',[...comparison().querySelectorAll('dd')].every(e=>e.textContent.startsWith('0 '))&&comparison().textContent.includes('Étape mémorisée : 0 %'));
  field('Avancement du déchargement admis','.5');await until(()=>bench().querySelector('.bench-unload-state').textContent.includes('50 %'));
  const halfMoment=currentMoment();
  check('partial unload has remaining moment and interactive stress profile',halfMoment!==initialMoment&&halfMoment!=='0 N·mm'&&!!bench().querySelector('.bench-current')&&bench().querySelector('.bench-unload-state').textContent.includes('moment extérieur'));
  check('moving unload cursor keeps peak reference and shows signed recovery',comparison().textContent.includes('Étape mémorisée : 0 %')&&comparison().textContent.includes('Étape consultée : 50 %')&&comparison().querySelector('dd').textContent.startsWith('-')&&!comparison().querySelectorAll('dd')[3].textContent.startsWith('-'));
  const {auditTextContrast}=await import('./themeContrast.browser.mjs'),theme=document.querySelector('[aria-label="Thème de la recette"]'),originalTheme=theme.value;
  try{for(const mode of ['light','dark']){theme.value=mode;theme.dispatchEvent(new Event('change',{bubbles:true}));await new Promise(r=>setTimeout(r,20));const audit=auditTextContrast(comparison());check(`remembered comparison has sufficient text contrast in ${mode} theme`,audit.checked>0&&audit.failures.length===0);}}
  finally{theme.value=originalTheme;theme.dispatchEvent(new Event('change',{bubbles:true}));await new Promise(r=>setTimeout(r,20));}
  const beforeComparison=comparison().textContent;
  const beforeShape=[...shape().querySelectorAll('dd')].map(e=>e.textContent),loadedBefore=shape().querySelector('.coupon-loaded').getAttribute('points'),mechanicsBefore=bench().querySelector('.bench-current-results').textContent;
  const select=shape().querySelector('select');select.value='20';select.dispatchEvent(new Event('change',{bubbles:true}));await until(()=>shape().querySelector('.coupon-scale-note').textContent.includes('×20'));
  check('visual amplification changes only projection, not physical shape values or mechanics',JSON.stringify([...shape().querySelectorAll('dd')].map(e=>e.textContent))===JSON.stringify(beforeShape)&&bench().querySelector('.bench-current-results').textContent===mechanicsBefore&&shape().querySelector('.coupon-loaded').getAttribute('points')!==loadedBefore&&shape().querySelector('.coupon-scale-note').textContent.includes('exagérée'));
  check('visual amplification preserves all remembered comparison values',comparison().textContent===beforeComparison);
  const stableLoaded=shape().querySelector('.coupon-loaded').getAttribute('points');
  button('Décharge complète').click();await until(()=>bench().querySelector('.bench-unload-state').textContent.includes('État libre'));
  check('complete unload shows zero external moment and residual stresses',currentMoment()==='0 N·mm'&&!!bench().querySelector('.bench-unloaded')&&bench().querySelector('.bench-current-results').textContent.includes(result().querySelectorAll('dd')[3].textContent));
  check('unload cursor leaves peak shape and plot frame fixed',shape().querySelector('.coupon-loaded').getAttribute('points')===stableLoaded&&shape().textContent.includes('Forme après décharge complète'));
  field('Avancement du déchargement admis','.5');await until(()=>bench().querySelector('.bench-unload-state').textContent.includes('50 %'));
  URL.createObjectURL=b=>{captured=b;return 'blob:bench-test';};URL.revokeObjectURL=()=>{};HTMLAnchorElement.prototype.click=function(){};
  button('Exporter le rapport du banc').click();await until(()=>!!captured);const report=JSON.parse(await captured.text());
  check('export includes full curve, source, dimensions and unqualified model scope',report.kind==='SectionBendingLabReport'&&report.schema_version===3&&report.curve.points.length===4&&report.result.qualification==='not_evaluated'&&report.result.spec.thicknessMm===3&&report.result.source.provenance==='synthetic'&&report.result.scope.includes('Ni panneau ajouré'));
  check('export keeps selected half-unload and full admissible path with explicit units',report.units.curvature==='mm^-1'&&report.units.rotation==='rad'&&report.selectedUnloadState.unloadFraction===.5&&report.unloadingPath.states.length===21&&report.unloadingPath.states.at(-1).appliedMomentNmm===0&&report.unloadingPath.states.every(s=>s.profile.at(-1).plasticStrain===report.result.peakSurfacePlasticStrain));
  const c=report.unloadComparison,near=(a,b)=>Math.abs(a-b)<=1e-10*Math.max(1,Math.abs(a),Math.abs(b));
  check('report comparison retains same history, convention and independent recovery values',c.reference.unloadFraction===0&&c.selected.unloadFraction===.5&&c.qualification==='not_evaluated'&&c.differenceConvention==='selected_minus_reference'&&near(c.difference.appliedMomentNmm,-.5*report.result.momentNmm)&&near(c.difference.curvaturePerMm,c.difference.appliedMomentNmm/(report.curve.E_MPa*report.result.inertiaMm4))&&near(c.difference.tipDisplacementMm,-c.difference.curvaturePerMm*report.result.spec.lengthMm**2/2)&&c.selected.curvaturePerMm===report.selectedUnloadState.curvaturePerMm);
  button('Remplacer l’étape mémorisée').click();await until(()=>comparison().textContent.includes('Étape mémorisée : 50 %'));
  check('replacing reference with current selection clears all differences',[...comparison().querySelectorAll('dd')].every(e=>e.textContent.startsWith('0 ')));
  button('Sous charge').click();await until(()=>comparison().textContent.includes('Étape consultée : 0 %'));
  check('consulting an earlier step reverses signed differences without a cyclic claim',!comparison().querySelector('dd').textContent.startsWith('-')&&comparison().querySelectorAll('dd')[3].textContent.startsWith('-')&&comparison().textContent.includes('ne calcule aucun rechargement'));
  button('Effacer l’étape mémorisée').click();await until(()=>!comparison());
  captured=undefined;button('Exporter le rapport du banc').click();await until(()=>captured);const cleared=JSON.parse(await captured.text());
  check('clearing reference removes comparison from view and export',cleared.unloadComparison===null&&button('Effacer l’étape mémorisée').disabled);
  button('Mémoriser cette étape').click();await until(()=>comparison());
  field('Largeur du coupon','16');await until(()=>!comparison());
  check('dimension changes invalidate comparison while new mechanics stay accessible',!!result()&&button('Effacer l’étape mémorisée').disabled);
  button('Mémoriser cette étape').click();await until(()=>comparison());
  upload({...syntheticMaterialCurve(),points:[[0,20],[.001,20],[.001001,900],[.01,1000]]});
  await until(()=>Number(document.querySelector('[aria-label="Courbure imposée au coupon"]').value)!==initialK);
  check('material curve replacement removes previous comparison',!comparison()&&button('Effacer l’étape mémorisée').disabled);
  field('Longueur de référence du coupon','30');await new Promise(r=>setTimeout(r,25));field('Courbure imposée au coupon',String(.004/1.5));
  await until(()=>bench().querySelector('[role="alert"]')?.textContent.includes('seuil inverse'));
  check('reverse yielding suppresses residual graph and predictions',!!result()&&result().textContent.includes('Non calculée')&&!bench().querySelector('.bench-unloaded')&&!button('Exporter le rapport du banc').disabled);
  check('reverse-yield case offers bounded partial unload and no complete-unload button',!!button('Limite de décharge élastique')&&!button('Décharge complète')&&bench().querySelector('.bench-unload').textContent.includes('La décharge complète reste non calculée')&&currentMoment()!=='0 N·mm'&&!!bench().querySelector('.bench-current'));
  button('Sous charge').click();await until(()=>bench().querySelector('.bench-unload-state').textContent.includes('charge initiale'));
  button('Mémoriser cette étape').click();await until(()=>comparison());button('Limite de décharge élastique').click();await until(()=>!bench().querySelector('.bench-unload-state').textContent.includes('charge initiale'));
  check('comparison at inverse-yield boundary retains intermediate external moment',comparison().textContent.includes('Un moment extérieur reste appliqué')&&!comparison().textContent.includes('est libre après'));
  captured=undefined;button('Exporter le rapport du banc').click();await until(()=>!!captured);const refused=JSON.parse(await captured.text());
  check('exported reverse-yield case retains loading and null residual values',refused.result.unloading.status==='reverse_yield_not_modelled'&&refused.result.unloading.residualCurvaturePerMm===null&&refused.result.profile.every(p=>p.residualStressMPa===null));
  check('export stops path at first inverse-yield event without fabricating unloaded freedom',refused.unloadingPath.status==='stopped_at_reverse_yield'&&refused.unloadingPath.maximumElasticUnloadFraction<1&&refused.unloadingPath.states.every(s=>s.unloadFraction<=refused.unloadingPath.maximumElasticUnloadFraction&&!s.completeUnloading&&s.appliedMomentNmm>0)&&refused.selectedUnloadState.unloadFraction===refused.unloadingPath.maximumElasticUnloadFraction);
  check('inverse-yield comparison report never fabricates a fully unloaded state',refused.unloadComparison.selected.unloadFraction===refused.unloadingPath.maximumElasticUnloadFraction&&!refused.unloadComparison.selected.completeUnloading&&refused.unloadComparison.selected.appliedMomentNmm>0);
  button('Fermer').click();await until(()=>!document.querySelector('dialog'));button('Ouvrir le panneau ajouré').click();await until(()=>bench());
  document.querySelector('.bend-study').open=true;bench().open=true;
  check('reopening keeps material dossier but never restores remembered comparison',bench().textContent.includes('Matière synthétique')&&!comparison()&&button('Effacer l’étape mémorisée').disabled);
  upload({...syntheticMaterialCurve(),points:[[0,250],[Number.MIN_VALUE,250]]});await until(()=>bench().querySelector('[role="alert"]')?.textContent.includes('nœuds'));
  check('unusable numerical knots keep dialog alive with no stale state or export',!!document.querySelector('dialog')&&!result()&&!bench().querySelector('.bench-current-results')&&button('Exporter le rapport du banc').disabled);
  button('Retirer la courbe').click();await until(()=>!bench());
  check('removing material curve removes the bench entirely',!document.querySelector('.section-bench'));
  return {passed:checks.length,checks};
 }finally{
  URL.createObjectURL=create;URL.revokeObjectURL=revoke;HTMLAnchorElement.prototype.click=click;
  if(document.querySelector('dialog'))button('Fermer')?.click();
  if(backup===null)localStorage.removeItem(key);else localStorage.setItem(key,backup);
 }
}
