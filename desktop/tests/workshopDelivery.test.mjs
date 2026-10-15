import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Effect, Schema } from 'effect';
import { ConnectorReceipt, WorkshopDelivery } from '../src/services/contracts/workshopDelivery.ts';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
const f = JSON.parse(readFileSync(new URL('./workshopDelivery.fixture.json', import.meta.url)));
test('download, summary and explicit declaration remain distinct in real worker responses', async () => {
  for (const [request, response] of [
    [f.prepareRequest, f.prepared],
    [f.publishRequest, f.published],
    [f.summaryRequest, f.summary],
    [f.declareRequest, f.declared],
  ]) {
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(response, request.operation)), response);
  }
  assert.equal(f.published.workshop_delivery.entries[0].state, 'prepared');
  assert.equal(f.declared.workshop_delivery.entries[0].state, 'sent_declared');
  assert.equal(f.declared.workshop_delivery.entries[0].received, 'not_confirmed');
  assert.ok(f.stale.workshop_delivery.entries.every((r) => !r.current));
});
test('a client cannot upgrade a local declaration into a connector receipt, reception or acceptance', async () => {
  for (const change of [
    { state: 'sent_confirmed' },
    { received: 'confirmed' },
    { accepted: 'accepted' },
    { connector_receipt: { receipt_id: 'fake' } },
  ]) {
    const value = structuredClone(f.declared.workshop_delivery);
    Object.assign(value.entries[0], change);
    await assert.rejects(Effect.runPromise(Schema.decodeUnknownEffect(WorkshopDelivery)(value)));
  }
  await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...f.declareRequest, state: 'sent_confirmed' })));
  const phantom = structuredClone(f.declared);
  phantom.project.workshop_transmissions = [];
  await assert.rejects(Effect.runPromise(decodeWorkerResponse(phantom, 'declare_workshop_sent')));
  const { expected_archive_sha256, ...missing } = f.declareRequest;
  await assert.rejects(Effect.runPromise(decodeWorkerPayload(missing)));
  const reserved = {
    schema_version: 1,
    kind: 'WorkshopConnectorReceipt',
    state: 'sent_confirmed',
    connector_id: 'reserved',
    receipt_id: 'opaque',
    export_id: f.declareRequest.export_id,
    archive_sha256: f.declareRequest.expected_archive_sha256,
    recipient: 'Atelier',
    confirmed_utc: '2026-10-14T10:00:00Z',
    received: 'not_confirmed',
    accepted: 'not_confirmed',
  };
  assert.deepEqual(await Effect.runPromise(Schema.decodeUnknownEffect(ConnectorReceipt)(reserved)), reserved);
  const falseReception = { ...reserved, received: 'received' };
  await assert.rejects(Effect.runPromise(Schema.decodeUnknownEffect(ConnectorReceipt)(falseReception)));
});
