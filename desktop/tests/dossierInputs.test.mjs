import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Effect, Schema } from 'effect';
import { DossierInputState, DossierInputs } from '../src/services/contracts/dossierInputs.ts';
import { ProjectSnapshot } from '../src/services/contracts/project.ts';
import { ResponseContracts, decodeWorkerPayload } from '../src/services/workerContracts.ts';
const fixture = JSON.parse(readFileSync(new URL('./dossierQuantities.fixture.json', import.meta.url)));
const decode = (schema, value) =>
  Effect.runPromise(Schema.decodeUnknownEffect(schema, { onExcessProperty: 'error' })(value));
test('saved quantities and archived local copy survive Effect without loss', async () => {
  for (const key of ['missing', 'saved', 'foreign'])
    assert.deepEqual(await decode(ProjectSnapshot, fixture[key]), fixture[key]);
  for (const key of ['response', 'importResponse'])
    assert.deepEqual(await decode(ResponseContracts.save_dossier_inputs, fixture[key]), fixture[key]);
  assert.equal(fixture.importResponse.inputs.imports[0].raw, fixture.raw);
  assert.equal(fixture.importResponse.qualification_status, 'not_evaluated');
});
test('quantities reject units, fractions, booleans, future schema, missing and contradictory states', async () => {
  for (const change of [
    (v) => (v.quantities.values[0] = true),
    (v) => (v.quantities.values[0] = 0),
    (v) => (v.quantities.values[0] = 1.5),
    (v) => (v.quantities.values[0] = 10001),
    (v) => (v.quantities.unit = 'kg'),
    (v) => (v.quantities.panel_count = 2),
    (v) => (v.schema_version = 2),
    (v) => (v.approved = true),
  ]) {
    const value = structuredClone(fixture.response.inputs);
    change(value);
    await assert.rejects(decode(DossierInputs, value));
  }
  await assert.rejects(decode(DossierInputState, { ...fixture.response, quantity_state: 'missing' }));
  const snapshot = structuredClone(fixture.saved);
  snapshot.dossier_inputs.quantity_state = 'stale';
  await assert.rejects(decode(ProjectSnapshot, snapshot));
  const response = structuredClone(fixture.response);
  response.inputs.quantities.values[0] = 99;
  await assert.rejects(decode(ResponseContracts.save_dossier_inputs, response));
});
test('per-panel exports and migration payloads refuse malformed values', async () => {
  const request = {
    operation: 'export_cutting_package',
    path: fixture.saved.path,
    destination: '/tmp/fixture.zip',
    expected_revision: fixture.saved.project.active_revision,
    quantities: [2, 4, 1],
  };
  assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
  for (const quantities of [[0], [true], [1.5], [10001], [1, 2, 3, 4]])
    await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...request, quantities })));
  const response = {
    file: '/tmp/fixture.zip',
    revision: request.expected_revision,
    sha256: 'a'.repeat(64),
    panels: 3,
    quantity_per_panel: null,
    quantities_by_panel: [2, 4, 1],
    archive_verified: true,
  };
  assert.deepEqual(await decode(ResponseContracts.export_cutting_package, response), response);
  await assert.rejects(decode(ResponseContracts.export_cutting_package, { ...response, quantity_per_panel: 1 }));
  await assert.rejects(decode(ResponseContracts.export_cutting_package, { ...response, panels: 2 }));
  await assert.rejects(
    decode(ResponseContracts.export_cutting_package, { ...response, quantities_by_panel: [2, 4, 10001] }),
  );
});
