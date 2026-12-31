import { test } from 'node:test';
import assert from 'node:assert/strict';
import { describeSearchCase } from '../src/searchCase.ts';

test('the default case of a new project is recognised and described', () => {
  const described = describeSearchCase(
    {
      support: 'clamped_perimeter',
      loads: { pressure_MPa: 1e-5, gravity_m_s2: [0, 0, 0], application: 'unspecified' },
    },
    3,
  );
  assert.deepEqual(described, {
    support: 'Pourtour encastré idéal',
    loads: ['pression 10 Pa vers +Z', 'usage non précisé'],
    thickness: '3 mm',
    isDefault: true,
  });
});

test('a declared pose is not the default case', () => {
  const standing = describeSearchCase(
    {
      support: 'clamped_bottom',
      loads: { pressure_MPa: 0, gravity_m_s2: [0, -9.80665, 0], application: 'single_static' },
    },
    4,
  );
  assert.equal(standing.isDefault, false);
  assert.equal(standing.support, 'Bord inférieur encastré idéal');
  assert.deepEqual(standing.loads, ['poids propre 9,81 m/s², axe Y (plaque dressée)', 'charge statique isolée']);
  const wind = describeSearchCase(
    { support: 'clamped_perimeter', loads: { pressure_MPa: -6e-4, gravity_m_s2: [0, 0, 0] } },
    4,
  );
  assert.equal(wind.isDefault, false);
  assert.equal(wind.loads[0], 'pression 600 Pa vers −Z');
});
