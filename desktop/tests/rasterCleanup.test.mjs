import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
import { WorkerContractError } from '../src/services/workerErrors.ts';
import { makeEditingCopy, readEditingCopy } from '../src/settingsRecoveryModel.ts';
import { dimensionMessage } from '../src/configurationForm.ts';
import { operationIssue } from '../src/actionableError.ts';

const python = process.env.ACIER_CORTEN_BASE_PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python', import.meta.url));
const data = JSON.parse(execFileSync(python, ['-I', fileURLToPath(new URL('./rasterCleanup.fixture.py', import.meta.url))], {encoding:'utf8',maxBuffer:5*1024*1024}));
test('12 real cleanup requests and snapshots survive Effect including current and stale receipts', async () => {
  assert.equal(data.records.length, 12);
  for(const {request,response} of data.records){
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)),request);
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(response,request.operation)),response);
  }
});
test('out of range, unknown and incomplete physical values cannot be sent', async () => {
  const base=data.records.find(r=>r.request.operation==='configure').request;
  for(const [key,value] of [['dust_area_mm2',101],['smoothing_mm',.151],['simplify_mm',null],['simplify_mm',true],['dust_area_px',10]]){
    const request=structuredClone(base); request.raster[key]=value;
    await assert.rejects(Effect.runPromise(decodeWorkerPayload(request)),WorkerContractError);
  }
});
test('changed sources, topology, units, limits and receipts inconsistent with current controls are rejected', async () => {
  const base=data.records.find(r=>r.request.operation==='analyze'&&r.response.project.raster.dust_area_mm2===10).response;
  for(const change of [
    c=>c.source_sha256='0'.repeat(64), c=>c.units='px', c=>c.options.smoothing_mm=.2,
    c=>c.after.holes=0, c=>c.stages[1].after.components=4, c=>c.limits.area_fraction=.5,
    c=>c.stages[0].removed_area_mm2=999, c=>c.difference_area_mm2_after_dust=1e9,
    c=>c.boundary_deviation_mm=1, c=>c.options.dust_area_mm2=5,
  ]){
    const altered=structuredClone(base); change(altered.source_import.contract.cleanup);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(altered,'open_project')),WorkerContractError);
  }
  const missing=structuredClone(base); delete missing.source_import.contract.cleanup;
  await assert.rejects(Effect.runPromise(decodeWorkerResponse(missing,'open_project')),WorkerContractError);
});
test('incomplete physical controls survive recovery and old raster shapes remain usable', () => {
  const project=structuredClone(data.snapshot.project); project.raster.smoothing_mm=NaN;
  const copy=makeEditingCopy(project,'a'.repeat(64),'00000000-0000-0000-0000-000000000000',1);
  assert.equal(readEditingCopy(JSON.stringify(copy),data.snapshot.project).values.raster.smoothing_mm,null);
  assert.equal(dimensionMessage(null,true,0,.15),'Saisie incomplète : complétez cette valeur.');
  assert.equal(dimensionMessage(.2,true,0,.15),'Saisissez au plus 0,15.');
  const issue=operationIssue(new WorkerContractError({operation:'configure',code:'schema',message:'Détails de la saisie'}));
  assert.equal(issue.title,'Réglages à compléter');
  assert.match(issue.next,/champs signalés/);
});
