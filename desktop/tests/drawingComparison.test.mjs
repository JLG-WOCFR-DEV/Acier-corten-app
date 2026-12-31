import './sourceLoader.mjs';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import {
  MAX_ZOOM,
  boundedWindow,
  changeSteps,
  commonFrame,
  wholeFrame,
  windowBox,
  windowOn,
} from '../src/comparisonWindow.ts';
import { comparedPair, signedDelta } from '../src/signedDelta.ts';
import { conflictText, refusalText, rulesRefusal } from '../src/comparisonConflicts.ts';

const cuttings = JSON.parse(readFileSync(new URL('./drawingComparison.fixture.json', import.meta.url), 'utf8'));
const plain = (text) => text.replace(/\s/g, ' ');

test('two formats share one sheet and one scale', () => {
  const frame = commonFrame({ width: 600, height: 1200 }, { width: 800, height: 900 });
  assert.deepEqual(frame, { width: 800, height: 1200 });
  const whole = windowBox(wholeFrame(frame), frame);
  assert.ok(whole.x < 0 && whole.y < 0 && whole.x + whole.width > 800 && whole.y + whole.height > 1200);
  assert.ok(Math.abs(whole.width / whole.height - 800 / 1200) < 1e-12);
});

test('the window stays on the sheet', () => {
  const frame = { width: 600, height: 900 };
  assert.deepEqual(boundedWindow({ x: -50, y: 5000, zoom: 0.1 }, frame), { x: 0, y: 900, zoom: 1 });
  assert.equal(boundedWindow({ x: 1, y: 1, zoom: 1e6 }, frame).zoom, MAX_ZOOM);
});

test('the bridge of the real engine is one added piece, where it was drawn', () => {
  const steps = changeSteps(cuttings.same.difference);
  assert.equal(steps.length, 1);
  const [bridge] = steps;
  assert.equal(bridge.kind, 'added');
  assert.ok(Math.abs(bridge.x - 470) < 0.5 && Math.abs(bridge.y - 80) < 0.5);
  const frame = { width: 600, height: 900 };
  const seen = windowBox(windowOn(bridge, frame), frame);
  assert.ok(seen.width >= 3 * bridge.width && seen.x < bridge.x && seen.x + seen.width > bridge.x);
  assert.deepEqual(changeSteps(null), []);
  // The two formats of the other pair have no difference to walk through.
  assert.equal(cuttings.sizes.difference, null);
});

test('a difference carries its sign and its unit', () => {
  assert.equal(plain(signedDelta(9.39671, 9.41555, 'kg')), '+0,0188 kg');
  assert.equal(plain(signedDelta(0.0186, 0, 'mm')), '−0,0186 mm');
  assert.equal(signedDelta(9, 8), '−1');
  assert.equal(plain(signedDelta(52.09, 65.92, 'point')), '+13,8 points');
  assert.equal(plain(signedDelta(52.06, 52.09, 'point')), '+0,03 point');
  assert.equal(signedDelta(0.1 + 0.2, 0.3, 'kg'), 'Aucun écart');
  assert.equal(signedDelta(null, 3, 'kg'), null);
  assert.equal(signedDelta(1, NaN, 'kg'), null);
});

test('two values keep the decimals that show their difference', () => {
  const pair = (...row) => comparedPair(...row).map(plain);
  assert.deepEqual(pair(26.4841, 26.4996, 'kg'), ['26,484 kg', '26,500 kg']);
  assert.deepEqual(pair(146.7992, 146.8407, 'm'), ['146,799 m', '146,841 m']);
  assert.deepEqual(pair(748, 749), ['748', '749']);
  assert.deepEqual(pair(0, 657.5, 'mm²', 3), ['0 mm²', '658 mm²']);
  assert.deepEqual(pair(0.0186, 0.0186, 'mm'), ['0,01860 mm', '0,01860 mm']);
  assert.deepEqual(pair(0, -0.1, 'mm'), ['0 mm', '−0,1000 mm']);
  assert.deepEqual(pair(null, 3.5, 'kg'), ['—', '3,500 kg']);
});

test('a refused difference names both values', () => {
  const conflicts = [
    { key: 'support', a: 'clamped_perimeter', b: 'clamped_bottom' },
    { key: 'loads.gravity_m_s2', a: [0, -9.80665, 0], b: [0, 0, 0] },
    { key: 'units', a: 'mm,N,MPa,s', b: 'm,N,Pa,s' },
    { key: 'material.yield_strength_MPa', a: null, b: 355 },
    { key: 'solver', a: 'aster', b: 'calculix' },
  ];
  assert.deepEqual(conflicts.map(conflictText).map(plain), [
    'Appuis : A pourtour encastré, B bord inférieur encastré',
    'Gravité : A 0 ; −9,80665 ; 0 m/s², B 0 ; 0 ; 0 m/s²',
    'Unités : A mm,N,MPa,s, B m,N,Pa,s',
    'Limite élastique : A non renseigné, B 355 MPa',
    'Solveur : A Code_Aster, B CalculiX',
  ]);
  assert.equal(refusalText(conflicts, []), 'Conditions différentes : appuis, gravité, unités, et 2 de plus');
  // An engine that gives no detail is still quoted.
  assert.equal(refusalText([], ['Appuis différents']), 'Appuis différents');
});

test('counts of findings compare under the same limits only', () => {
  const { limits, same_rules: same } = cuttings.sizes;
  assert.equal(plain(rulesRefusal(limits, same)), 'Seuils différents : ouverture minimale A 4,5 mm, B 6 mm');
  assert.equal(rulesRefusal([], true), undefined);
  assert.match(rulesRefusal([], false), /Règles de contrôle différentes/);
});
