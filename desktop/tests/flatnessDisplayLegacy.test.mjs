import { test } from 'node:test';
import assert from 'node:assert/strict';
import { flatnessRows } from '../src/flatnessDisplay.ts';
// Synthetic regression data, all physical values provisional and unconfirmed by Oxymax.
const flatness = {
  wind_pressure_kN_m2: 0.6,
  supports: {
    vertical_edges: {
      span_mm: 900,
      deflection_mm: 8,
      max_stress_MPa: 450,
      yield_ratio: 1.27,
    },
  },
};
test('a missing project yield strength suppresses even an obsolete stored ratio', () => {
  const [row] = flatnessRows({ flatness: { ...flatness, yield_source: 'missing_from_project_material' } });
  assert.equal(row.value, '450 MPa');
  assert.equal(row.alert, false);
  assert.doesNotMatch(row.detail, /%|Marge faible/);
  assert.match(row.detail, /comparée à aucune limite/);
});
test('legacy analyses without an all-metal stress omit that comparison while preserving the continuous-metal alert', () => {
  const [row] = flatnessRows({ flatness });
  assert.equal(row.alert, true);
  assert.equal(row.value, '127 % de la limite élastique');
  assert.match(row.detail, /métal continu/);
  assert.doesNotMatch(row.detail, /si tout le métal|undefined|NaN/);
  const [comparison] = flatnessRows({
    flatness: {
      ...flatness,
      supports: {
        vertical_edges: {
          ...flatness.supports.vertical_edges,
          all_metal_max_stress_MPa: 80,
        },
      },
    },
  });
  assert.match(comparison.detail, /80 MPa si tout le métal portait/);
  assert.equal(comparison.alert, true);
});
