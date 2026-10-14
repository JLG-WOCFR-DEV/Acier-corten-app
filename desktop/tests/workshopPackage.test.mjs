import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Effect, Schema } from 'effect';
import { WorkshopPackageInspection } from '../src/services/contracts/frozenPieces.ts';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
const fixture = JSON.parse(readFileSync(new URL('./workshopPackage.fixture.json', import.meta.url)));
const decode = (value) =>
  Effect.runPromise(Schema.decodeUnknownEffect(WorkshopPackageInspection, { onExcessProperty: 'error' })(value));
test('real autonomous ZIP export and displaced inspection pass through Effect without modifying declarations', async () => {
  for (const [request, response] of [
    [fixture.request, fixture.response],
    [fixture.inspectRequest, fixture.inspection],
  ]) {
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(response, request.operation)), response);
  }
  assert.equal(fixture.response.panels, 3);
  assert.deepEqual(fixture.response.bending_panels, [1]);
  assert.equal(fixture.response.authorizes_export, false);
  assert.equal(fixture.response.sha256, fixture.inspection.sha256);
  const { expected_archive_sha256, ...unpinned } = fixture.inspectRequest;
  assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(unpinned)), unpinned);
});
test('future ZIP contracts, contradictory panel counts and fabrication authority are rejected before use', async () => {
  for (const change of [
    { schema_version: 3 },
    { purpose: 'future' },
    { archive_verified: false },
    { authorizes_export: true },
    { pages: 1 },
    { quantities_by_panel: [2] },
    { quantities_by_panel: [2, true, 2] },
    { bending_panels: [2, 1] },
    { bending_panels: [1, 1] },
    { bending_panels: [4] },
    { bending_panels: [0] },
  ])
    await assert.rejects(decode({ ...fixture.response, ...change }));
  const { expected_manifest_sha256, ...missing } = fixture.request;
  await assert.rejects(Effect.runPromise(decodeWorkerPayload(missing)));
});
