import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Effect, Schema } from 'effect';
import { bendingBinding, savedBending } from '../src/bendingDossier.ts';
import {
  enableNumericWorkshop,
  changeWorkshopMeasurement,
  workshopInputsValid,
  readWorkshopDraft,
} from '../src/workshopForm.ts';
import { WorkshopProfile } from '../src/services/contracts/workshop.ts';
import { ResponseContracts, decodeWorkerPayload } from '../src/services/workerContracts.ts';
const fixture = JSON.parse(readFileSync(new URL('./dossierBending.fixture.json', import.meta.url)));
const decode = (schema, value) =>
  Effect.runPromise(Schema.decodeUnknownEffect(schema, { onExcessProperty: 'error' })(value));
const project = { snapshot: fixture.saved, native: true, busy: false, unsaved: false, perform: async () => undefined };
test('bending binding follows applied geometry and preserves the saved row', () => {
  const row = fixture.saved.dossier_inputs.inputs.bending[0];
  assert.equal(savedBending(fixture.view, project), row);
  assert.equal(bendingBinding({ ...fixture.view, current: false }, project), null);
  assert.equal(bendingBinding({ ...fixture.view, width_mm: 201 }, project), null);
  assert.equal(bendingBinding({ ...fixture.view, revision_id: 'other' }, project), null);
  const foreign = { ...project, snapshot: structuredClone(project.snapshot) };
  foreign.snapshot.cutting_review.context.bindings.panels[0].wkt_sha256 = '0'.repeat(64);
  assert.equal(savedBending(fixture.view, foreign), null);
  assert.equal(savedBending(fixture.view), null);
});
test('real saved and imported bending snapshots decode without qualifying material', async () => {
  for (const key of ['saveResponse', 'migrationResponse'])
    assert.deepEqual(await decode(ResponseContracts.save_dossier_inputs, fixture[key]), fixture[key]);
  const copied = fixture.migrationResponse.inputs;
  assert.equal(copied.imports[0].raw, fixture.raw);
  assert.equal(copied.bending[0].study.limitsApplicable, false);
  const request = {
    operation: 'save_dossier_inputs',
    path: fixture.saved.path,
    expected_dossier_sha256: fixture.saved.dossier_inputs.etag,
    inputs: copied,
    local_copy: { kind: 'bending', key: fixture.localKey, raw: fixture.raw, panel: 1 },
  };
  assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
  await assert.rejects(
    Effect.runPromise(decodeWorkerPayload({ ...request, local_copy: { ...request.local_copy, panel: true } })),
  );
});
test('numeric profile upgrade preserves original and revokes old numeric confirmations', () => {
  const old = structuredClone(fixture.workshopInitial.profile);
  old.rules.bridges.status = 'confirmed';
  const next = enableNumericWorkshop(old);
  assert.equal(old.schema_version, 2);
  assert.equal(old.rules.bridges.status, 'confirmed');
  assert.equal(next.schema_version, 5);
  assert.equal(next.rules.bridges.status, 'provisional');
  const edited = changeWorkshopMeasurement(next, 'bridges', { unit: 'mm', value: 8 });
  assert.equal(edited.rules.bridges.status, 'provisional');
  assert.equal(workshopInputsValid(edited), true);
  const partial = changeWorkshopMeasurement(edited, 'thicknesses', { unit: 'mm', minimum: 2, maximum: null });
  assert.equal(workshopInputsValid(partial), false);
  assert.deepEqual(
    readWorkshopDraft(JSON.stringify({ base: 'a'.repeat(64), profile: partial }), fixture.workshopInitial.fields)
      .profile,
    partial,
  );
});
test('numeric workshop contracts retain provenance and refuse impossible units or confirmation', async () => {
  const profile = fixture.workshopResponse.profile;
  assert.deepEqual(await decode(WorkshopProfile, profile), profile);
  assert.deepEqual(
    await decode(ResponseContracts.save_workshop_profile, fixture.workshopResponse),
    fixture.workshopResponse,
  );
  for (const change of [
    (p) => (p.rules.bridges.measurement.unit = 'cm'),
    (p) => (p.rules.bridges.measurement.value = true),
    (p) => (p.rules.bridges.measurement.value = 0),
    (p) => (p.rules.material.measurement = { unit: 'mm', value: 2 }),
    (p) => (p.rules.thicknesses.measurement = { unit: 'mm', minimum: 6, maximum: 2 }),
    (p) => (p.rules.holes.status = 'confirmed'),
    (p) => (p.schema_version = 4),
  ]) {
    const p = structuredClone(profile);
    change(p);
    await assert.rejects(decode(WorkshopProfile, p));
  }
});

test('quantity, review and profile metadata do not remount 3D, while physical changes do', async () => {
  const { projectSceneKey } = await import('../src/view3dChrome.ts');
  const p = fixture.empty.project,
    key = projectSceneKey('/owned', p, 1, 'geometry');
  for (const snapshot of [fixture.saved, fixture.foreign, fixture.workshopResponse.project_snapshot])
    assert.equal(projectSceneKey('/owned', snapshot.project, 1, 'geometry'), key);
  for (const change of [
    (p) => (p.dirty = true),
    (p) => (p.settings.thickness_mm = 4),
    (p) => (p.source.sha256 = '0'.repeat(64)),
    (p) => (p.mechanical.material.E_MPa = 100),
    (p) => (p.revisions.find((r) => r.id === p.active_revision).report_sha256 = '0'.repeat(64)),
  ]) {
    const next = structuredClone(p);
    change(next);
    assert.notEqual(projectSceneKey('/owned', next, 1, 'geometry'), key);
  }
  assert.notEqual(projectSceneKey('/owned', p, 2, 'geometry'), key);
  assert.notEqual(projectSceneKey('/owned', p, 1, 'other-run'), key);
});

test('clearing both numeric range bounds restores an optional blank declaration', () => {
  const profile = enableNumericWorkshop(fixture.workshopInitial.profile);
  const partial = changeWorkshopMeasurement(profile, 'thicknesses', { unit: 'mm', minimum: 2, maximum: null });
  assert.equal(workshopInputsValid(partial), false);
  const cleared = changeWorkshopMeasurement(partial, 'thicknesses', { unit: 'mm', minimum: null, maximum: null });
  assert.equal(cleared.rules.thicknesses.measurement, null);
  assert.equal(cleared.rules.thicknesses.status, 'provisional');
  assert.equal(workshopInputsValid(cleared), true);
});
