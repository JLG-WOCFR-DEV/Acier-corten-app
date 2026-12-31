export async function exerciseWorkbenchLifecycle(){
 const {fixtureControl:f}=await import('/tests/workbenchLifecycle.fixture.tsx');
 const pause=()=>new Promise(resolve=>setTimeout(resolve,60));
 const checks=[];const check=(name,condition)=>{if(!condition)throw Error(name);checks.push(name);};
 const button=name=>[...document.querySelectorAll('button')].find(b=>b.textContent===name);
 const text=id=>document.getElementById(id)?.textContent;
 const input=()=>document.querySelector('[aria-label="Épaisseur de la copie"]');
 const resolveListeners=()=>{for(const l of f.listeners)l.resolve(()=>{l.stopped=true;});};
 check('real React harness ready',!!input());
 resolveListeners();await pause();check('StrictMode late listener cleaned up',f.listeners.filter(l=>!l.stopped).length===1);
 button('Charger A').click();button('Charger A').click();await pause();check('same-tick double launch invokes once',f.requests.length===1);check('pending request stays busy',text('worker-busy')==='occupé');
 for(const l of f.listeners)l.receive({message:'one'});await pause();check('one live listener delivers one event',text('progress-count')==='1');
 button('Sélectionner B localement').click();await pause();f.requests[0].resolve({path:'A',project:{settings:{thickness_mm:4}},runs:[]});await pause();check('late A does not replace B',text('project-path')==='B');check('completed stale request unlocks transport',text('worker-busy')==='libre');
 button('Charger A').click();await pause();button('Demander l’annulation').click();document.getElementById('toggle-session').click();await pause();check('close requests cancellation once',f.cancellations===1);
 f.requests[1].resolve({path:'A',project:{settings:{thickness_mm:4}},runs:[]});await pause();check('late result does not restore closed session',!input());
 document.getElementById('toggle-session').click();await pause();resolveListeners();await pause();check('remount has one active listener',f.listeners.filter(l=>!l.stopped).length===1);
 button('Charger A').click();await pause();const n=input();Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(n,'7');n.dispatchEvent(new Event('input',{bubbles:true}));await pause();
 f.requests[2].resolve({path:'A',project:{settings:{thickness_mm:4}},runs:[]});await pause();check('edit during response remains in real hook',input().value==='7');check('edit remains unsaved',text('draft-state')==='non enregistrée');
 document.getElementById('toggle-session').click();await pause();resolveListeners();await pause();check('all resolved subscriptions removed on close',f.listeners.every(l=>l.stopped));
 document.getElementById('toggle-session').click();await pause();resolveListeners();await pause();
 // A command disabled while it runs loses the focus: a refusal hands it back, unless the person moved on.
 for(const moved of [false,true]){
  button('Corriger').focus();button('Corriger').click();await pause();check(`command disabled while it runs${moved?' again':''}`,button('Corriger').disabled);
  if(moved)input().focus();f.requests.at(-1).reject(Error('refus'));await pause();
  check(moved?'focus moved meanwhile stays':'focus back on the command after a refusal',document.activeElement===(moved?input():button('Corriger')));
 }
 return {passed:checks.length,checks,native:false,scope:'real useWorker/useProject in React StrictMode with deferred transport'};
}
