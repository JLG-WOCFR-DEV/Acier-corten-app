import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Effect, Schema } from 'effect';
import { FrozenCuttingPlan } from '../src/services/contracts/frozenPieces.ts';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
const fixture = JSON.parse(readFileSync(new URL('./cuttingPlan.fixture.json', import.meta.url)));
const decode = (value) =>
  Effect.runPromise(Schema.decodeUnknownEffect(FrozenCuttingPlan, { onExcessProperty: 'error' })(value));
test('a real pinned PDF plan response carries three panels and two views per page through Effect', async () => {
  assert.deepEqual(await decode(fixture.pdfResponse), fixture.pdfResponse);
  assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(fixture.pdfRequest)), fixture.pdfRequest);
  assert.deepEqual(
    await Effect.runPromise(decodeWorkerResponse(fixture.pdfResponse, 'export_frozen_plan')),
    fixture.pdfResponse,
  );
  assert.equal(fixture.pdfResponse.pages, 3);
  assert.equal(fixture.pdfResponse.authorizes_export, false);
});
test('incomplete plan requests and contradictory or future PDF declarations fail closed', async () => {
  const { expected_manifest_sha256, ...missing } = fixture.pdfRequest;
  await assert.rejects(Effect.runPromise(decodeWorkerPayload(missing)));
  for (const changes of [
    { pages: 1 },
    { unit: 'px' },
    { views_per_panel: 1 },
    { scale_denominators: [5] },
    { paper: 'unknown' },
    { schema_version: 2 },
    { authorizes_export: true },
  ])
    await assert.rejects(decode({ ...fixture.pdfResponse, ...changes }));
});
