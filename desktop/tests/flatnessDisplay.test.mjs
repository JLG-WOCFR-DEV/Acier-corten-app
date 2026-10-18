import { test } from 'node:test';
import assert from 'node:assert/strict';
import { flatnessRows } from '../src/flatnessDisplay.ts';

const flatness = {
  wind_pressure_kN_m2: 0.6,
  supports: {
    vertical_edges: {
      span_mm: 900,
      deflection_mm: 10.8,
      deflection_limit_mm: 9,
      max_stress_MPa: 40.5,
      yield_ratio: 0.114,
    },
  },
  max_local_cut_density_m_per_m2: 13.3,
  cut_density_limit_m_per_m2: 60,
  max_local_open_percent: 67.8,
  window_mm: 150,
  mass_kg: 38.2,
  handling_limit_kg: 25,
};

test('indicators read in plain French with the wind case first', () => {
  const rows = flatnessRows({ flatness });
  assert.deepEqual(
    rows.map((row) => row.label),
    ['Vent entre deux poteaux', 'Densité de coupe', 'Ajour local', 'Manutention'],
  );
  assert.equal(rows[0].value, '11 % de la limite élastique');
  assert.match(rows[0].detail, /flèche 10,8 mm \(portée \/ 83\)/);
  assert.equal(rows[3].value, 'À deux personnes');
  assert.ok(rows.every((row) => !row.alert));
});

test('a wind ratio above two thirds is an alert even below the elastic limit', () => {
  const rows = flatnessRows({
    flatness: { ...flatness, supports: { vertical_edges: { ...flatness.supports.vertical_edges, yield_ratio: 0.82 } } },
  });
  assert.ok(rows[0].alert);
  assert.match(rows[0].detail, /Marge faible/);
});

test('yield beyond the limit, dense cuts and an unsupported section are alerts', () => {
  const rows = flatnessRows({
    flatness: {
      ...flatness,
      max_local_cut_density_m_per_m2: 70,
      supports: { vertical_edges: { ...flatness.supports.vertical_edges, max_stress_MPa: 454, yield_ratio: 1.28 } },
    },
  });
  assert.ok(rows[0].alert && rows[1].alert);
  const open = flatnessRows({
    flatness: { ...flatness, supports: { vertical_edges: { span_mm: 900, deflection_mm: null, yield_ratio: null } } },
  });
  assert.equal(open[0].value, 'Non porté');
  assert.ok(open[0].alert);
});

test('older analyses without indicators show nothing', () => {
  assert.equal(flatnessRows({ mass_kg: 3 }), null);
  assert.equal(flatnessRows(undefined), null);
});
