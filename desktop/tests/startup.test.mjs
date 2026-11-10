import test from 'node:test';
import assert from 'node:assert/strict';
import {startDesktop} from '../src/shell/startup.ts';

const later=(ms,value)=>new Promise(resolve=>setTimeout(()=>resolve(value),ms));
function engine(doctorMs=0){
 const log=[];let busy=false;
 // One request at a time, as the native engine: an overlapping request would be refused.
 const perform=async(payload)=>{
  assert.equal(busy,false,`${payload.operation} sent while another request runs`);
  busy=true;log.push(payload.operation);
  try{return payload.operation==='doctor'?await later(doctorMs,{}):payload.operation==='library'?{entries:[]}:{path:payload.path};}
  finally{busy=false;}
 };
 return {log,perform};
}
const base=(perform,extra={})=>({perform,libraryRequest:()=>({operation:'library'}),adoptLibrary:()=>{},initialProject:async()=>'/projets/a',current:()=>true,...extra});

test('the project opens before the machine diagnostic, which a slow probe cannot hold up',async()=>{
 const {log,perform}=engine(1500);
 let diagnosed;
 const refreshCapabilities=()=>(diagnosed=perform({operation:'doctor'}));
 const started=performance.now();
 await startDesktop(base(perform,{refreshCapabilities}));
 assert.ok(performance.now()-started<100,'opening waited for the diagnostic');
 assert.deepEqual(log,['library','open_project','doctor']);
 await diagnosed;
});

test('the diagnostic still runs when the opening fails, and not once the window has gone',async()=>{
 const {log,perform}=engine();
 const refreshCapabilities=()=>perform({operation:'doctor'});
 await assert.rejects(startDesktop(base(perform,{refreshCapabilities,initialProject:async()=>{throw Error('lecture')}})),/lecture/);
 await later(0);
 assert.deepEqual(log,['library','doctor']);
 let alive=true;const gone=engine();
 await startDesktop(base(gone.perform,{refreshCapabilities:()=>gone.perform({operation:'doctor'}),adoptLibrary:()=>{alive=false},current:()=>alive}));
 assert.deepEqual(gone.log,['library']);
});

test('without a project to open, the library is followed by the diagnostic',async()=>{
 const {log,perform}=engine();
 await startDesktop(base(perform,{refreshCapabilities:()=>perform({operation:'doctor'}),initialProject:async()=>null}));
 await later(0);
 assert.deepEqual(log,['library','doctor']);
});
