import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cuttingReviewSelection } from '../src/cuttingReviewSelection.ts';
test('review localization selects the stored object in the target panel, independent of the old panel', () => {
  const first = { code: 'W', severity: 'warning', message: 'First', position_mm: [10, 20] };
  const second = { ...first, message: 'Second' };
  const data = {
    path: '/owned',
    project: { active_revision: 'revision-2' },
    panels: [
      { index: 1, findings: [first] },
      { index: 2, findings: [second] },
    ],
  };
  const selected = cuttingReviewSelection(data, 2, structuredClone(second));
  assert.equal(selected.value, second);
  assert.equal(selected.context, JSON.stringify(['/owned', 'revision-2', 2]));
  assert.equal(cuttingReviewSelection(data, 1, second), null);
  assert.equal(cuttingReviewSelection(data, 3, first), null);
  assert.equal(cuttingReviewSelection(data, 2, null), null);
});
test('a grouped finding is examined as one zone, told apart by its extent', () => {
  const zone = {
    code: 'CLOSE_CUTS',
    severity: 'warning',
    message: '128 écarts entre découpes sous le seuil de démonstration dans cette zone.',
    position_mm: [40, 50],
    cluster_bounds_mm: [10, 20, 300, 400],
    evidence: { count: 128, min_gap_mm: 2.9, max_gap_mm: 3.8 },
  };
  const other = { ...zone, cluster_bounds_mm: [10, 20, 90, 80] };
  const data = { path: '/owned', project: { active_revision: 'r' }, panels: [{ index: 1, findings: [other, zone] }] };
  assert.equal(cuttingReviewSelection(data, 1, structuredClone(zone)).value, zone);
  assert.equal(cuttingReviewSelection(data, 1, { ...zone, cluster_bounds_mm: undefined }), null);
});
