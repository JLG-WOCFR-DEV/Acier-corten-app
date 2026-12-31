import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Schema } from 'effect';
import { byJoint, change, limitingText, outcome, signed, unheld } from '../src/densification.ts';
import { PrivacyVariants } from '../src/services/contracts/geometry.ts';
import { measurement } from './privacyFixture.mjs';
import { found, incompatible, limited, nothing } from './densificationFixture.mjs';

const spaces = (text) => text.replace(/[\u202f\u00a0]/g, ' ');

test('the simulated answers are answers of the engine', () => {
  for (const answer of [found, limited, incompatible, nothing]) Schema.decodeUnknownSync(PrivacyVariants)(answer);
});

test('only a view that shows too much calls for metal', () => {
  const at = (sense, visible_percent) => ({ limit: { sense, visible_percent, tolerance_points: 0 } });
  const names = (...rows) => unheld(measurement(...rows)).map((row) => row.name);
  assert.deepEqual(names({ name: 'A', ...at('at_most', 15) }, { name: 'B', ...at('at_most', 40) }), ['A']);
  assert.deepEqual(names({ name: 'Vue', ...at('at_least', 60) }, { name: 'Libre' }), []);
  assert.deepEqual(names({ name: 'A', limit: { sense: 'at_most', visible_percent: 26, tolerance_points: 3 } }), ['A']);
});

test('each way says what it does, in millimetres and openings', () => {
  const [shrink, bars] = found.variants;
  assert.match(spaces(change(shrink)), /^3 ajours resserrés de 7,4 mm/);
  assert.match(spaces(change(bars)), /de 28 mm, une tous les 58 mm, dans 3 ajours/);
  assert.match(change({ ...shrink, kind: 'close', openings_changed: 1 }), /^1 ajour fermé, /);
  assert.equal(signed(-1.24, 2), '−1,24');
  assert.equal(signed(0.921, 2), '+0,92');
});

test('a need no drawing holds within the rules is said to be incompatible', () => {
  assert.match(outcome(found), /^2 façons de tenir le besoin \(Voisin debout\)/);
  assert.match(outcome({ ...found, variants: [found.variants[0], incompatible.variants[1]] }), /^1 façon de tenir/);
  assert.match(outcome(incompatible), /les règles sont incompatibles sur ce panneau/);
  assert.match(outcome(nothing), /^Aucune façon de densifier/);
});

test('the limit names the way that stays open, the largest first', () => {
  const row = limited.limiting;
  assert.equal(byJoint(row), true);
  assert.match(
    spaces(limitingText(row)),
    /13,3 % de la cible restent visibles \(13,3 % par les joints\), pour 10,0 % au plus/,
  );
  const around = { ...row, through_gap_percent: 2, around_frame_percent: 11.3 };
  assert.equal(byJoint(around), false);
  assert.match(spaces(limitingText(around)), /\(11,3 % par le tour du panneau, 2,0 % par les joints\)/);
});
