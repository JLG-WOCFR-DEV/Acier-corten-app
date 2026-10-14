import assert from 'node:assert/strict';
import test from 'node:test';
import { JOURNEY_STEPS, journeyPrimary, journeyState } from '../src/journeyContract.ts';

const ready = {
  hasProject: true,
  native: true,
  busy: false,
  unsaved: false,
  dirty: false,
  hasRevision: true,
  pendingPreview: false,
  canExport: true,
  packagePanelsReady: true,
  packageQuantityReady: true,
  error: false,
};
test('journey has three business steps and navigation never approves a review', () => {
  assert.deepEqual(
    JOURNEY_STEPS.map((step) => step.label),
    ['Motif', 'Découpe', 'Dossier atelier'],
  );
  assert.equal(journeyPrimary('motif', ready).id, 'go-cutting');
  assert.equal(journeyPrimary('cutting', ready).id, 'go-dossier');
  assert.equal(journeyPrimary('dossier', ready).id, 'export-cutting-package');
  assert.deepEqual(ready, {
    hasProject: true,
    native: true,
    busy: false,
    unsaved: false,
    dirty: false,
    hasRevision: true,
    pendingPreview: false,
    canExport: true,
    packagePanelsReady: true,
    packageQuantityReady: true,
    error: false,
  });
});
test('an unsaved copy, preview, partial triptych and invalid quantity cannot use the package action', () => {
  assert.equal(journeyPrimary('dossier', { ...ready, unsaved: true }).id, 'save-config');
  assert.equal(journeyPrimary('cutting', { ...ready, canExport: false, pendingPreview: true }).enabled, false);
  assert.equal(journeyPrimary('dossier', { ...ready, packagePanelsReady: false }).enabled, false);
  assert.equal(journeyPrimary('dossier', { ...ready, packageQuantityReady: false }).enabled, false);
  assert.equal(journeyPrimary('cutting', { ...ready, canExport: false }).id, 'analyze');
});
test('presentation distinguishes an active job, error, missing project and stale analysis', () => {
  for (const [changes, expected] of [
    [{ busy: true, error: true }, 'loading'],
    [{ error: true }, 'error'],
    [{ hasProject: false }, 'empty'],
    [{ unsaved: true }, 'stale'],
    [{ dirty: true }, 'stale'],
    [{ hasRevision: false }, 'stale'],
    [{ pendingPreview: true }, 'preview'],
    [{}, 'ready'],
  ])
    assert.equal(journeyState({ ...ready, ...changes }), expected);
});
test('read-only projects can be explored while mutations remain unavailable', () => {
  const context = { ...ready, native: false, canExport: false };
  assert.equal(journeyPrimary('motif', context).enabled, true);
  assert.equal(journeyPrimary('cutting', context).enabled, false);
  assert.equal(journeyPrimary('dossier', context).enabled, false);
  assert.equal(journeyPrimary('motif', { ...context, hasProject: false }).id, 'create-project');
});
