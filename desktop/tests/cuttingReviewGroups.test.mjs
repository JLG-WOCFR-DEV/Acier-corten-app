import { test } from 'node:test';
import assert from 'node:assert/strict';
import { reviewGroups } from '../src/cuttingReviewGroups.ts';

const point = (id, code, evidence, extra = {}) => ({
  id,
  panel: 1,
  kind: 'finding',
  examined: false,
  finding: { code, severity: 'warning', message: 'Fictive', evidence },
  ...extra,
});
const tip = (id, width, extra) =>
  point(id, 'CUTOUT_TIP', { mean_width_mm: width, threshold_mm: 3, rule_status: 'provisional' }, extra);

test('findings of one kind make one group, the narrowest first, under the numbers of the drawing', () => {
  const contours = { id: 'panel:1', panel: 1, kind: 'panel', finding: null, examined: false };
  const elsewhere = tip('z', 1, { panel: 2 });
  const items = [contours, elsewhere, tip('a', 2.9), point('b', 'CUT_DENSITY', {}), tip('c', 0.42, { examined: true })];
  const groups = reviewGroups(items, 1);
  assert.deepEqual(
    groups.map((group) => [group.code, group.points.map(({ item, number }) => [item.id, number]), group.examined]),
    [
      [
        'CUTOUT_TIP',
        [
          ['c', 3],
          ['a', 1],
        ],
        1,
      ],
      ['CUT_DENSITY', [['b', 2]], 0],
    ],
  );
  assert.equal(groups[0].reach, 'de 0,4 mm à 2,9 mm, pour un seuil provisoire de 3 mm');
});

test('an error and a warning of the same code are never answered together', () => {
  const error = tip('b', 1);
  error.finding.severity = 'error';
  assert.equal(reviewGroups([tip('a', 1), error], 1).length, 2);
});

test('a group says nothing of a measure one of its points lacks, nor of thresholds that differ', () => {
  assert.equal(reviewGroups([tip('a', 1), point('b', 'CUTOUT_TIP', {})], 1)[0].reach, '');
  const other = point('b', 'CUTOUT_TIP', { mean_width_mm: 2, threshold_mm: 5, rule_status: 'confirmed' });
  assert.equal(reviewGroups([tip('a', 1), other], 1)[0].reach, 'de 1 mm à 2 mm');
});
