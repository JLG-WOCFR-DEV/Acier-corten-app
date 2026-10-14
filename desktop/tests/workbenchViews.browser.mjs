/** Run on the actual Vite app, with a demonstration project and no native worker. */
export async function exerciseWorkbenchViews() {
 const checks=[];
 const check=(name,condition)=>{if(!condition)throw Error(name);checks.push(name);};
 const pause=()=>new Promise(r=>{const channel=new MessageChannel();channel.port1.onmessage=()=>{channel.port1.close();channel.port2.close();r();};channel.port2.postMessage(0);});
 const until=async(read)=>{for(const deadline=Date.now()+10000;Date.now()<deadline;){if(read())return;await pause();}throw Error('View did not settle');};
 const button=name=>[...document.querySelectorAll('button')].find(b=>b.getClientRects().length&&b.textContent.trim()===name);
 const click=async(name)=>{const b=button(name);check('available: '+name,!!b&&!b.disabled);b.click();await pause();};
 const mode=async(id,label)=>{
  if (id !== 'geometry') {
    await click('Avancé'); await until(()=>document.querySelector('[role=menuitem]'));
    const item=[...document.querySelectorAll('[role=menuitem]')].find(node=>node.textContent===label); check('available advanced: '+label,!!item); item.click(); await pause();
  } else await click(label);
  check('view: '+id,!!document.querySelector('.mode-'+id));
 };
 const inputValue=(node,value)=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(node,value);node.dispatchEvent(new Event('input',{bubbles:true}));};
 const theme=document.querySelector('[aria-label="Thème"]');theme.value='light';theme.dispatchEvent(new Event('change',{bubbles:true}));await pause();
 check('library has 12 atelier motifs',document.querySelectorAll('.motif-card').length===12);
 const search=document.querySelector('input[type="search"]');inputValue(search,'Ramures');await pause();check('library search filters cards',document.querySelectorAll('.motif-card').length===1);inputValue(search,'');await pause();
 await click('Voir un projet de démonstration');await until(()=>document.querySelector('.workspace'));
 await mode('geometry','Motif');await click('Dessin 2D');
 const width=()=>[...document.querySelectorAll('.parameters label.field')].find(e=>e.textContent.includes('Largeur / panneau'))?.querySelector('input');
 const original=width().value;inputValue(width(),String(Number(original)+5));await pause();check('geometry edit marked unsaved',document.querySelector('[data-save-state]').dataset.saveState==='unsaved');
 await mode('mechanics','Mécanique');check('mechanical support and loads present',!!document.querySelector('[data-form-group="appuis"]')&&!!document.querySelector('[data-form-group="charges"]'));
 await mode('geometry','Motif');check('navigation preserves edited width',width().value===String(Number(original)+5));await click('Abandonner');check('abandon restores saved width',width().value===original);
 await mode('results','Résultats');await click('Dessin 2D');await until(()=>document.querySelector('[data-result="f07"]'));
 check('selected result identity shown',!!document.querySelector('[data-result="f07"]').dataset.calculation);
 check('results history available',!!document.getElementById('run-history'));await click('Historique conservé');check('history collapses',!document.getElementById('run-history'));await click('Historique conservé');
 await click('3D · masse & contraintes');await until(()=>document.querySelector('.canvas-area canvas')||document.querySelector('.view3d-error'));
 check('3D canvas mounted without boundary error',!!document.querySelector('.canvas-area canvas')&&!document.querySelector('.view3d-error'));
 await mode('variants','Épaisseurs');check('variants view present',!!document.querySelector('[data-comparison="f10"]'));
 await click('Bibliothèque');check('library restored',!!document.querySelector('[data-library="f05"]'));await click('Projets');check('project preserved from library',!!document.querySelector('.workspace'));
 return {passed:checks.length,checks,native:false,scope:'actual app library, geometry edit/abandon, mechanics, results/history/3D, variants and project return; no solver or export invoked'};
}
