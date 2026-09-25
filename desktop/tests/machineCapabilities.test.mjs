import {test} from 'node:test';
import assert from 'node:assert/strict';
import {capabilityRows} from '../src/machineCapabilities.ts';

test('no diagnosis or partial results are unknown, never tool absence',()=>{
 for(const data of [null,{}, {gmsh:{},docker:{available:null},solvers:{aster:{available:'false'}}}]){
  assert.ok(capabilityRows(data).every(row=>row.state==='unknown'&&row.label==='Non vérifié'));
 }
 const rows=capabilityRows({gmsh:{available:true}});
 assert.equal(rows[0].state,'available');assert.ok(rows.slice(1).every(row=>row.state==='unknown'));
});
test('actual unavailable results distinguish Docker, images and architecture',()=>{
 const rows=capabilityRows({gmsh:{available:false,detail:'library missing'},docker:{available:false},solvers:{
  aster:{available:false,reason:'native_linux_x86_required',image:'aster:stable'},
  calculix:{available:false,reason:'image_missing'}}});
 assert.deepEqual(rows.map(r=>r.label),['Indisponible','Indisponible','Linux x86 nécessaire','Image du solveur indisponible']);
 assert.equal(rows[2].detail,'Image : aster:stable');
 assert.equal(capabilityRows({solvers:{aster:{available:false,reason:'docker_unavailable'}}})[2].label,'Docker inaccessible');
});
test('available and unverified probes never inherit a stale failure reason',()=>{
 for(const available of [true,undefined]){
  const row=capabilityRows({solvers:{aster:{available,reason:'image_missing'}}})[2];
  assert.equal(row.reason,undefined);
  assert.equal(row.state,available?'available':'unknown');
 }
});

test('refresh removes earlier results, coalesces requests and recovers after failure',async()=>{
 const {createDiagnosticRefresh}=await import('../src/machineCapabilities.ts');
 const states=[];let resolveProbe,calls=0;
 const refresh=createDiagnosticRefresh(()=>{calls++;return new Promise(resolve=>{resolveProbe=resolve;});},s=>states.push(s));
 const first=refresh(),duplicate=refresh();assert.equal(first,duplicate);
 assert.deepEqual(states,[{phase:'loading',diagnostic:null}]);
 await Promise.resolve();assert.equal(calls,1);
 resolveProbe({gmsh:{available:true}});await first;
 assert.equal(states.at(-1).phase,'ready');
 const failed=refresh();assert.deepEqual(states.at(-1),{phase:'loading',diagnostic:null});
 await Promise.resolve();resolveProbe(undefined);await failed;
 assert.deepEqual(states.at(-1),{phase:'error',diagnostic:null});
 const retry=refresh();await Promise.resolve();resolveProbe({docker:{available:false}});await retry;
 assert.deepEqual(states.at(-1),{phase:'ready',diagnostic:{docker:{available:false}}});
});
test('a rejected diagnosis never restores a prior successful value',async()=>{
 const {createDiagnosticRefresh}=await import('../src/machineCapabilities.ts');
 const states=[];const refresh=createDiagnosticRefresh(()=>Promise.reject(Error('worker stopped')),s=>states.push(s));
 await refresh();assert.deepEqual(states,[{phase:'loading',diagnostic:null},{phase:'error',diagnostic:null}]);
});
test('invalid payloads and failures after a success do not restore it',async()=>{
 const {createDiagnosticRefresh}=await import('../src/machineCapabilities.ts');
 const states=[];
 const replies=[
  ()=>Promise.resolve({gmsh:{available:true}}),
  ()=>Promise.resolve(null),
  ()=>Promise.resolve([]),
  ()=>Promise.resolve('no'),
  ()=>Promise.resolve(0),
  ()=>{throw Error('probe crashed');},
  ()=>Promise.reject(Error('worker stopped')),
 ];
 const refresh=createDiagnosticRefresh(()=>replies.shift()(),s=>states.push(s));
 await refresh();
 assert.deepEqual(states.at(-1),{phase:'ready',diagnostic:{gmsh:{available:true}}});
 while(replies.length){await refresh();assert.deepEqual(states.at(-1),{phase:'error',diagnostic:null});}
});
