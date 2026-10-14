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
