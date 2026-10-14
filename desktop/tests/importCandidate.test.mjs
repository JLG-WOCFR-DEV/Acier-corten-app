import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
import { WorkerContractError, WorkerTransportError } from '../src/services/workerErrors.ts';
import { createEffectWorkerTransport } from '../src/services/workerService.ts';
import { projectNeedsVerification } from '../src/journeyMessages.ts';
const python = process.env.ACIER_CORTEN_BASE_PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python',import.meta.url));
const fixture = JSON.parse(execFileSync(python, ['-I', fileURLToPath(new URL('./importCandidate.fixture.py',import.meta.url))], {encoding:'utf8', maxBuffer:10*1024*1024}));

test('real candidate, normalization, all-panel application and undo/redo responses survive Effect losslessly', async () => {
  for (const row of fixture.records) {
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(row.request)),row.request);
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(row.response,row.request.operation)),row.response);
  }
  assert.equal(fixture.candidate.after_panels.length,3);
  assert.ok(fixture.candidate.after_panels[1].findings.some(f => f.code === 'DISCONNECTED_METAL' && f.position_mm));
  assert.equal(fixture.svg_candidate.normalization.roundtrip.passed,true);
});
test('wrong identities, incomplete panel coverage and ambiguous normalization never pass the response contract', async () => {
  const changes = [
    [fixture.candidate, v => v.after_panels.pop()], [fixture.candidate, v => v.after_panels[1].index=1],
    [fixture.candidate, v => v.before.source.sha256='a'.repeat(64)], [fixture.candidate, v => v.after.dirty=true],
    [fixture.svg_candidate, v => v.normalization.css_px_per_inch=72],
    [fixture.svg_candidate, v => v.normalization.roundtrip.passed=false],
  ];
  for (const [base,change] of changes) {
    const v=structuredClone(base); change(v);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(v,'prepare_import_candidate')),WorkerContractError);
  }
});
test('candidate mutations never retry a lost reply and application requires explicit project verification', async () => {
  for (const operation of ['prepare_import_candidate','apply_import_candidate']) {
    let calls=0;
    const row=fixture.records.find(r => r.request.operation===operation);
    const transport=createEffectWorkerTransport({request:async()=>{calls++;throw new WorkerTransportError({operation,code:'worker_io',message:'Lost reply'});},cancel:async()=>({cancelled:true}),listen:async()=>()=>{}});
    transport.mount();
    await assert.rejects(transport.request(row.request));
    assert.equal(calls,1);transport.dispose();
  }
  assert.equal(projectNeedsVerification('apply_import_candidate','worker_io','Lost reply'),true);
  assert.equal(projectNeedsVerification('prepare_import_candidate','worker_io','Lost reply'),false);
});
