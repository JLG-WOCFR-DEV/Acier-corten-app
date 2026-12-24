import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createWorkerSession} from '../src/workerSession.ts';
const deferred=()=>{let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no});return {promise,resolve,reject};};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
function fixture(activity){
 let context=0,cancels=0,unsubscribes=0;
 const requests=[],subscriptions=[],busy=[],results=[],errors=[],progress=[],started=[];
 const session=createWorkerSession({
  request:payload=>{const pending=deferred();requests.push({payload,...pending});return pending.promise;},
  cancel:async()=>{cancels++;},
  listen:receive=>{const pending=deferred();subscriptions.push({receive,...pending});return pending.promise;},
 },{activity,capture:()=>context,current:c=>c===context,busy:(v,background)=>busy.push(background?[v,'background']:v),start:p=>started.push(p),result:v=>{results.push(v);return true;},error:e=>errors.push(e),progress:v=>progress.push(v)});
 return {session,requests,subscriptions,busy,results,errors,progress,started,changeContext:()=>context++,counts:()=>({cancels,unsubscribes}),stop:()=>unsubscribes++};
}
test('late subscription is removed even if it resolves after unmount',async()=>{
 const f=fixture();f.session.mount();f.session.dispose();f.subscriptions[0].resolve(f.stop);await tick();
 assert.equal(f.counts().unsubscribes,1);f.subscriptions[0].receive({message:'late'});assert.equal(f.progress.length,0);
});
test('double launch invokes one worker and cannot clear busy prematurely',async()=>{
 const f=fixture();f.session.mount();const first=f.session.perform({operation:'calculate'});
 assert.equal(await f.session.perform({operation:'calculate'}),undefined);assert.equal(f.requests.length,1);assert.deepEqual(f.busy,[true]);
 f.requests[0].resolve({id:'first'});assert.deepEqual(await first,{id:'first'});assert.deepEqual(f.busy,[true,false]);f.session.dispose();
});
test('a response for A cannot replace selection B or expose an old error',async()=>{
 for(const reject of [false,true]){
  const f=fixture();f.session.mount();const a=f.session.perform({operation:'open_project',path:'A'});f.changeContext();
  if(reject)f.requests[0].reject(Error('old failure'));else f.requests[0].resolve({path:'A'});
  assert.equal(await a,undefined);assert.equal(f.results.length,0);assert.equal(f.errors.length,0);assert.deepEqual(f.busy,[true,false]);f.session.dispose();
 }
});
test('close requests cancellation once and rejects late state updates',async()=>{
 const f=fixture();f.session.mount();const request=f.session.perform({operation:'calculate'});
 await f.session.cancel();await f.session.cancel();f.session.dispose();assert.equal(f.counts().cancels,1);
 f.requests[0].resolve({done:true});assert.equal(await request,undefined);assert.equal(f.results.length,0);assert.deepEqual(f.busy,[true]);
});
test('success after a cancellation request still reflects the actual worker outcome',async()=>{
 const f=fixture();f.session.mount();const request=f.session.perform({operation:'calculate'});await f.session.cancel();
 f.requests[0].resolve({execution_status:'cancelled'});assert.deepEqual(await request,{execution_status:'cancelled'});assert.equal(f.results.length,1);f.session.dispose();
});
test('repeated mounts deliver each event once and release every subscription',async()=>{
 const f=fixture();
 for(let i=0;i<4;i++){
  f.session.mount();f.session.mount();assert.equal(f.subscriptions.length,i+1);f.subscriptions[i].resolve(f.stop);await tick();
  const request=f.session.perform({operation:'analyze'});for(const s of f.subscriptions)s.receive({message:'one'});
  assert.equal(f.progress.length,i+1);f.requests[i].resolve({done:true});await request;f.session.dispose();
 }
 assert.equal(f.counts().unsubscribes,4);
});
test('remount ignores the previous request without clearing the new busy state',async()=>{
 const f=fixture();f.session.mount();const old=f.session.perform({operation:'analyze'});f.session.dispose();f.session.mount();
 const current=f.session.perform({operation:'analyze'});f.requests[0].resolve({old:true});assert.equal(await old,undefined);assert.deepEqual(f.busy,[true,true]);
 f.requests[1].resolve({current:true});assert.deepEqual(await current,{current:true});assert.deepEqual(f.results,[{current:true}]);assert.deepEqual(f.busy,[true,true,false]);f.session.dispose();
});
test('background persistence shares the lock and retains its own error handling',async()=>{
 const f=fixture();f.session.mount();const save=f.session.background({operation:'save_settings_draft'});
 assert.equal(await f.session.perform({operation:'analyze'}),undefined);assert.equal(f.started.length,0);
 f.requests[0].reject(Error('disk refused'));await assert.rejects(save,/disk refused/);assert.equal(f.errors.length,0);
 // The mark is what keeps the field being typed in alive during its recovery copy.
 assert.deepEqual(f.busy,[[true,'background'],[false,'background']]);f.session.dispose();
});
test('a request that waits for the background write is sent right after it, even when it fails',async()=>{
 for(const fails of [false,true]){
  const f=fixture();f.session.mount();await f.session.settled();
  const copy=f.session.background({operation:'save_settings_draft'}).catch(()=>{});
  const save=f.session.settled().then(()=>f.session.perform({operation:'configure'}));
  await tick();assert.equal(f.requests.length,1);
  if(fails)f.requests[0].reject(Error('disk refused'));else f.requests[0].resolve({saved:true});
  await copy;await tick();assert.deepEqual(f.requests.map(r=>r.payload.operation),['save_settings_draft','configure']);
  f.requests[1].resolve({project:{}});assert.deepEqual(await save,{project:{}});f.session.dispose();
 }
});
test('a subscription failure is structured for the caller and never unhandled',async()=>{
 const f=fixture();f.session.mount();f.subscriptions[0].reject(Error('listen failed'));await tick();assert.equal(f.errors.length,1);f.session.dispose();
});

test('window progress follows an ongoing calculation after the selected project changes', async () => {
  const stages = [], f = fixture(event => stages.push(event.stage));
  f.session.mount();
  const running = f.session.perform({operation: 'calculate'});
  f.changeContext();
  f.subscriptions[0].receive({stage:'solver'});
  assert.deepEqual(stages, ['solver']);
  assert.deepEqual(f.progress, []);
  f.requests[0].resolve({path:'A'});
  await running;
  f.subscriptions[0].receive({stage:'fields'});
  assert.deepEqual(stages, ['solver']);
  f.session.dispose();
});
