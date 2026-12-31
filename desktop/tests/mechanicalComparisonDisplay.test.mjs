import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  HANDLING_LABELS,
  STIFFENER_STATUS_LABELS,
  formatMm,
  formatMpa,
  formatReduction,
  formatYieldPercent,
  methodBadge,
} from '../src/mechanicalComparisonDisplay.ts';

test('mechanical comparison display formats units, reductions, and honest method badges', () => {
  assert.equal(formatMm(null), 'Non borné');
  assert.match(formatMm(11.013, 2), /11,01 mm/);
  assert.equal(formatMpa(undefined), 'Non borné');
  assert.match(formatMpa(195.74), /195,7 MPa/);
  assert.match(formatReduction(95.81), /−95,8 %/);
  assert.equal(formatReduction(null), '—');
  assert.equal(formatYieldPercent(null), 'Re non renseignée');
  assert.equal(formatYieldPercent(0.55), '55 % Re');
  assert.equal(HANDLING_LABELS.lifting_required, 'Levage requis');
  assert.match(STIFFENER_STATUS_LABELS.insufficient, /non comptée/i);

  assert.equal(
    methodBadge({ method: 'rapid_estimate', fea_covered: false, fea_match: null }),
    'Estimation rapide seule (hors EF)',
  );
  assert.equal(
    methodBadge({ method: 'rapid_estimate', fea_covered: true, fea_match: null }),
    'Estimation rapide (EF possible)',
  );
  assert.equal(
    methodBadge({ method: 'rapid_estimate', fea_covered: true, fea_match: { current: true, solver: 'aster' } }),
    'Estimation rapide + EF courant (aster)',
  );
  assert.equal(
    methodBadge({ method: 'rapid_estimate', fea_covered: true, fea_match: { current: false, solver: 'calculix' } }),
    'Estimation rapide + EF périmé (calculix)',
  );
});
