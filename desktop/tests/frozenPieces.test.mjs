import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Effect, Schema } from 'effect';
import { ProjectSnapshot } from '../src/services/contracts/project.ts';
import {
  WorkshopPreparation,
  FrozenPiecesInspection,
  FrozenPiecesReferences,
} from '../src/services/contracts/frozenPieces.ts';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
const f = JSON.parse(readFileSync(new URL('./frozenPieces.fixture.json', import.meta.url)));
const decode = (schema, value) =>
  Effect.runPromise(Schema.decodeUnknownEffect(schema, { onExcessProperty: 'error' })(value));
test('real frozen pieces are typed while a later project edit leaves their historical reference readable', async () => {
  for (const key of ['snapshot', 'changed']) assert.deepEqual(await decode(ProjectSnapshot, f[key]), f[key]);
  for (const key of ['blocked', 'ready']) assert.deepEqual(await decode(WorkshopPreparation, f[key]), f[key]);
  for (const key of ['inspection', 'historical'])
    assert.deepEqual(await decode(FrozenPiecesInspection, f[key]), f[key]);
  assert.deepEqual(f.inspection, f.historical);
  assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(f.request)), f.request);
  assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(f.snapshot, 'freeze_workshop_pieces')), f.snapshot);
});
test('future purposes, contradictory readiness and unsafe references fail closed', async () => {
  for (const bad of [
    { ...f.ready, purpose: 'future' },
    { ...f.ready, approval_sha256: null },
    { ...f.blocked, state: 'ready' },
    { ...f.inspection, authorizes_export: true },
    { ...f.inspection, schema_version: 2 },
  ])
    await assert.rejects(decode('state' in bad ? WorkshopPreparation : FrozenPiecesInspection, bad));
  const refs = structuredClone(f.snapshot.project.frozen_pieces);
  refs[0].directory = '../outside';
  await assert.rejects(decode(FrozenPiecesReferences, refs));
  refs[0].directory = `frozen-pieces/${refs[0].id}`;
  refs.push(refs[0]);
  await assert.rejects(decode(FrozenPiecesReferences, refs));
  await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...f.request, expected_approval_sha256: 'missing' })));
});
