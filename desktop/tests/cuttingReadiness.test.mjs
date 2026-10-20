import test from 'node:test';
import assert from 'node:assert/strict';
import { cuttingReadiness } from '../src/cuttingReadiness.ts';

const ready = {
  native: true,
  busy: false,
  unsaved: false,
  dirty: false,
  hasRevision: true,
  pendingPreview: false,
  panel: { geometry_status: 'checked_in_supported_scope', findings: [], dxf_roundtrip: { passed: true } },
};

test('a controlled applied revision enables exports without claiming workshop approval', () => {
  const value = cuttingReadiness(ready);
  assert.equal(value.canExport, true);
  assert.match(value.title, /revue/);
  assert.match(value.next, /atelier reste à confirmer/);
  // Only the DXF reread is a strong guarantee: the files are reread, not "verified".
  assert.match(value.next, /^Fichiers relus\./);
  assert.doesNotMatch(value.next, /vérifiés/);
});

test('every export blocker gives an actionable explanation', () => {
  for (const [patch, message] of [
    [{ native: false }, /installée/],
    [{ busy: true }, /Attendez/],
    [{ unsaved: true }, /Enregistrez/],
    [{ dirty: true }, /Analysez/],
    [{ hasRevision: false }, /Analysez/],
    [{ panel: undefined }, /Analysez/],
    [{ pendingPreview: true }, /Appliquez/],
    [{ panel: { ...ready.panel, dxf_roundtrip: { passed: false } } }, /Relancez/],
  ]) {
    const value = cuttingReadiness({ ...ready, ...patch });
    assert.equal(value.canExport, false);
    assert.match(value.next, message);
  }
});

test('islands give a bridge instruction; a preview never makes an unapplied shape exportable', () => {
  const panel = {
    ...ready.panel,
    geometry_status: 'rejected',
    findings: [{ code: 'DISCONNECTED_METAL', severity: 'error' }],
  };
  assert.match(cuttingReadiness({ ...ready, panel }).next, /Reliez les îlots/);
  assert.equal(cuttingReadiness({ ...ready, panel, pendingPreview: true }).canExport, false);
  assert.match(cuttingReadiness({ ...ready, panel, pendingPreview: true }).title, /Aperçu/);
});

test('warnings remain visible on an exportable file', () => {
  const panel = {
    ...ready.panel,
    geometry_status: 'review_required',
    findings: [{ code: 'CLOSE_CUTS', severity: 'warning' }],
  };
  const value = cuttingReadiness({ ...ready, panel });
  assert.equal(value.canExport, true);
  assert.equal(value.tone, 'warning');
  assert.match(value.next, /1 observation/);
});

test('an unconfirmed project snapshot cannot enable export', () => {
  const result = cuttingReadiness({ ...ready, unconfirmed: true });
  assert.equal(result.canExport, false);
  assert.equal(result.title, 'Projet à vérifier');
  assert.match(result.next, /Rouvrez/);
});
