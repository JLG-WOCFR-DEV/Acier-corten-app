import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Effect, Schema } from 'effect';
import { WorkshopExports } from '../src/services/contracts/workshopExports.ts';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
const fixture = JSON.parse(readFileSync(new URL('./workshopExports.fixture.json', import.meta.url)));
test('persisted preparation, publication, cancellation and stale states decode through Effect from the real dispatcher', async () => {
  for (const [request, response] of [
    [fixture.prepareRequest, fixture.prepared],
    [fixture.publishRequest, fixture.published],
    [fixture.cancelRequest, fixture.cancelled],
    [fixture.inspectRequest, fixture.inspection],
  ]) {
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(response, request.operation)), response);
  }
  assert.equal(fixture.prepared.workshop_exports.entries[0].current, true);
  assert.equal(fixture.published.workshop_exports.entries[0].state, 'published');
  assert.equal(fixture.cancelled.workshop_exports.entries.at(-1).current, false);
  assert.ok(fixture.stale.workshop_exports.entries.every((r) => !r.current));
});
test('inconsistent or future export records and phantom current projections are rejected before use', async () => {
  const decode = (value) => Effect.runPromise(decodeWorkerResponse(value, 'prepare_workshop_export'));
  for (const change of [
    { schema_version: 2 },
    { state: 'published' },
    { directory: 'outside' },
    { archive_sha256: null },
    { purpose: 'future' },
  ]) {
    const value = structuredClone(fixture.prepared);
    Object.assign(value.project.workshop_exports[0], change);
    await assert.rejects(decode(value));
  }
  const phantom = structuredClone(fixture.prepared);
  phantom.project.workshop_exports = [];
  await assert.rejects(decode(phantom));
  const uncertain = structuredClone(fixture.inspection);
  uncertain.entries[0].state = 'publishing';
  uncertain.entries[0].current = true;
  await assert.rejects(Effect.runPromise(Schema.decodeUnknownEffect(WorkshopExports)(uncertain)));
  const { expected_record_sha256, ...missing } = fixture.publishRequest;
  await assert.rejects(Effect.runPromise(decodeWorkerPayload(missing)));
});
