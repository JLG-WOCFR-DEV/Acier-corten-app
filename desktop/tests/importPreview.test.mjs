import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { createImportPreviewSession, IMPORT_PREVIEW_CACHE_BYTES } from '../src/services/importPreview.ts';
import { createEffectWorkerTransport } from '../src/services/workerService.ts';
import { createScheduledWorkerDriver } from '../src/services/workerScheduler.ts';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
import { WorkerContractError, WorkerTransportError } from '../src/services/workerErrors.ts';

const python=process.env.ACIER_CORTEN_BASE_PYTHON??fileURLToPath(new URL('../../.venv/bin/python',import.meta.url));
const fixture=JSON.parse(execFileSync(python,['-I',fileURLToPath(new URL('./importPreview.fixture.py',import.meta.url))],{encoding:'utf8',maxBuffer:5*1024*1024}));
const tick=()=>new Promise(r=>setImmediate(r));
const until=async read=>{for(let i=0;i<200;i++){if(read())return;await tick();}throw Error('request did not settle');};
const payload=(threshold=128)=>({...structuredClone(fixture.request),raster:{threshold,invert:false}});
const result=p=>({...structuredClone(fixture.preview),settings:p.settings,raster:p.raster,panel:p.panel,
  path:p.path,updated_utc:p.expected_updated_utc,source_sha256:p.expected_source_sha256,base_revision:p.expected_revision});
function mock(options={}){
  const requests=[],seen=[],cancels=[];
  const driver=createScheduledWorkerDriver({request:p=>new Promise((resolve,reject)=>requests.push({payload:p,resolve,reject})),
    cancel:async()=>{cancels.push(true);return {cancelled:true};},listen:async()=>()=>{}});
  const transport=createEffectWorkerTransport(driver,undefined,options);
  const session=createImportPreviewSession(transport,(value,error,request)=>seen.push({value,error,request}));
  return {requests,seen,cancels,session,transport};
}
test('all real transient and reused responses retain identity, mask and contour layers through Effect',async()=>{
  for(const {request,response} of fixture.records){
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)),request);
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(response,request.operation)),response);
  }
  assert.equal(fixture.records[1].response.reused_geometry,false);
  assert.equal(fixture.preview.reused_geometry,true);
});
test('invalid units, quota, revision kind and cleanup identities fail closed',async()=>{
  for(const change of [v=>v.units='px',v=>v.persisted=true,v=>v.layers.source_svg='a'.repeat(1024*1024+1),
    v=>v.panel=3,v=>v.cleanup.source_sha256='a'.repeat(64),v=>v.cleanup.options.smoothing_mm=.02]){
    const v=structuredClone(fixture.preview);change(v);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(v,'preview_import')),WorkerContractError);
  }
});
test('latest settings win after a late reply and stale geometry never reaches the receiver',async()=>{
  const f=mock(),a=payload(100),b=payload(150),c=payload(200);
  f.session.request({identity:'A',payload:a});await until(()=>f.requests.length===1);
  f.session.request({identity:'B',payload:b});f.session.request({identity:'C',payload:c});
  f.requests[0].resolve(result(a));await until(()=>f.requests.length===2);
  assert.equal(f.requests[1].payload.raster.threshold,200);assert.equal(f.seen.length,0);
  f.requests[1].resolve(result(c));await until(()=>f.seen.length===1);assert.equal(f.seen[0].request.identity,'C');
  f.session.dispose();
});
test('profile invalidation, pause and unmount cannot emit old or cached previews',async()=>{
  const f=mock(),p=payload();f.session.request({identity:'profile-A',payload:p});await until(()=>f.requests.length===1);
  f.session.invalidate();f.requests[0].resolve(result(p));await tick();assert.equal(f.seen.length,0);
  f.session.pause(true);f.session.request({identity:'profile-B',payload:p});await tick();assert.equal(f.requests.length,1);
  f.session.pause(false);await until(()=>f.requests.length===2);f.session.dispose();f.requests[1].resolve(result(p));
  await tick();assert.equal(f.seen.length,0);assert.equal(f.session.inspect().bytes,0);
});
test('an identical request during a pause waits for resume and cannot revive the running reply',async()=>{
  const f=mock(),p=payload();f.session.request({identity:'same',payload:p});await until(()=>f.requests.length===1);
  f.session.pause(true);f.session.request({identity:'same',payload:p});f.requests[0].resolve(result(p));
  await until(()=>!f.session.inspect().running);assert.equal(f.seen.length,0);assert.equal(f.requests.length,1);
  f.session.pause(false);await until(()=>f.requests.length===2);f.requests[1].resolve(result(p));
  await until(()=>f.seen.length===1);f.session.dispose();
});
test('exact cached inputs avoid conversion and byte quota evicts older entries',async()=>{
  const f=mock();
  for(let i=1;i<=6;i++){
    const p=payload(i);f.session.request({identity:'same-profile',payload:p});await until(()=>f.requests.length===i);
    const v=result(p);v.layers.source_svg='<svg>'+ 'a'.repeat(900000)+'</svg>';v.layers.contours_svg=v.layers.source_svg;
    f.requests[i-1].resolve(v);await until(()=>f.seen.length===i);
    assert.ok(f.session.inspect().bytes<=IMPORT_PREVIEW_CACHE_BYTES);
  }
  assert.ok(f.session.inspect().entries<=4);
  f.session.request({identity:'same-profile',payload:payload(6)});await until(()=>f.seen.length===7);
  assert.equal(f.requests.length,6);
  f.session.request({identity:'same-profile',payload:payload(1)});await until(()=>f.requests.length===7);
  f.requests[6].resolve(result(payload(1)));await until(()=>f.seen.length===8);f.session.dispose();
});
test('echo mismatches cannot pass a superficially valid response',async()=>{
  const f=mock(),p=payload();f.session.request({identity:'context',payload:p});await until(()=>f.requests.length===1);
  const v=result(p);v.updated_utc='foreign';f.requests[0].resolve(v);await until(()=>f.seen.length===1);
  assert.equal(f.seen[0].value,null);assert.ok(f.seen[0].error instanceof WorkerContractError);f.session.dispose();
});
test('cache quota includes long context keys, not only the rendered layers',async()=>{
  const f=mock(),p=payload();f.session.request({identity:'x'.repeat(100000),payload:p});await until(()=>f.requests.length===1);
  f.requests[0].resolve(result(p));await until(()=>f.seen.length===1);
  assert.ok(f.session.inspect().bytes>=100000);assert.ok(f.session.inspect().bytes<=IMPORT_PREVIEW_CACHE_BYTES);f.session.dispose();
});
test('Effect retries one transient read and times out without delivering a late result',async()=>{
  const f=mock(),p=payload();f.session.request({identity:'retry',payload:p});await until(()=>f.requests.length===1);
  f.requests[0].reject(new WorkerTransportError({operation:'preview_import',code:'worker_io',message:'Injected transient fault'}));
  await until(()=>f.requests.length===2);f.requests[1].resolve(result(p));await until(()=>f.seen.length===1);
  assert.equal(f.seen[0].request.identity,'retry');f.session.dispose();
  const slow=mock({previewTimeoutMs:20});slow.session.request({identity:'slow',payload:p});
  await until(()=>slow.requests.length===1);await new Promise(r=>setTimeout(r,50));
  assert.equal(slow.seen.length,1);assert.equal(slow.seen[0].value,null);assert.equal(slow.seen[0].error.code,'preview_timeout');
  assert.ok(slow.cancels.length);slow.requests[0].resolve(result(p));await tick();assert.equal(slow.seen.length,1);slow.session.dispose();
});
