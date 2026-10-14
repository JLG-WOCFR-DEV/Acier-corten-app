import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
import { createEffectWorkerTransport } from '../src/services/workerService.ts';
import { createScheduledWorkerDriver } from '../src/services/workerScheduler.ts';
import { createImportPreviewSession } from '../src/services/importPreview.ts';
const python=process.env.ACIER_CORTEN_BASE_PYTHON??fileURLToPath(new URL('../../.venv/bin/python',import.meta.url));
const fixture=JSON.parse(execFileSync(python,['-I',fileURLToPath(new URL('./importInspector.fixture.py',import.meta.url))],{encoding:'utf8',maxBuffer:12*1024*1024}));
const preview=(threshold)=>fixture.records.find(r=>r.request.operation==='preview_import' && r.request.expected_updated_utc===fixture.snapshot.project.updated_utc && r.request.raster.threshold===threshold);
const until=async read=>{for(let i=0;i<300;i++){if(read())return;await new Promise(r=>setImmediate(r));}throw Error('Request did not settle');};

test('inspector raster edits, candidate application and framing preserve all real requests and replies through Effect',async()=>{
  for(const {request,response} of fixture.records){
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)),request);
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(response,request.operation)),response);
  }
  assert.deepEqual(fixture.applied.project.raster,fixture.final_raster);
  assert.equal(fixture.applied.project.source.sha256,fixture.snapshot.project.source.sha256);
});
test('three successive edits discard the old response and keep only the latest real mask and parameters',async()=>{
  const requests=[],seen=[];
  const transport=createEffectWorkerTransport(createScheduledWorkerDriver({request:payload=>new Promise(resolve=>requests.push({payload,resolve})),cancel:async()=>({}),listen:async()=>()=>{}}));
  const session=createImportPreviewSession(transport,(value,error,request)=>seen.push({value,error,request}));
  for(const threshold of [140,160,180]){
    const row=preview(threshold);session.request({identity:String(threshold),payload:row.request});
    if(threshold===140)await until(()=>requests.length===1);
  }
  requests[0].resolve(preview(140).response);await until(()=>requests.length===2);
  assert.equal(requests[1].payload.raster.threshold,180);assert.equal(seen.length,0);
  requests[1].resolve(preview(180).response);await until(()=>seen.length===1);
  assert.equal(seen[0].request.identity,'180');assert.deepEqual(seen[0].value.layers,preview(180).response.layers);
  assert.notEqual(preview(140).response.layers.mask_svg,preview(180).response.layers.mask_svg);
  session.dispose();
});
test('framing changes the physical preview mapping and cannot reuse the old source context',async()=>{
  const before=fixture.snapshot.source_import.contract,after=fixture.framed.source_import.contract;
  assert.deepEqual(before.physical_mapping.matrix,[.5,0,0,.5,0,0]);
  assert.deepEqual(after.physical_mapping.matrix,[.4,0,0,.4,32,16]);
  assert.deepEqual(after.physical_mapping.inverse,[2.5,0,0,2.5,-80,-40]);
  assert.equal(before.original.sha256,after.original.sha256);
  assert.notEqual(before.context_sha256,after.context_sha256);
  const framed=fixture.records.find(r=>r.request.operation==='preview_import' && r.request.expected_updated_utc===fixture.framed.project.updated_utc);
  assert.match(framed.response.layers.mask_svg,/matrix\(0\.4 0 0 0\.4 32\.0 16\.0\)/);
});
