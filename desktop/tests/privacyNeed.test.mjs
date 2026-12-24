import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Schema } from 'effect';
import {
  leaks,
  limitText,
  needProblem,
  sameNeed,
  situationFrom,
  startingNeed,
  worstPlace,
} from '../src/privacyNeed.ts';
import { PrivacyMeasurement, PrivacyNeed } from '../src/services/contracts/geometry.ts';
import { SIGHTLINE_PRESETS } from '../src/situation.ts';
import { measured, measurement, situation } from './privacyFixture.mjs';

const spaces = (text) => text.replace(/[\u202f\u00a0]/g, ' ');
const need = (...situations) => ({ post_width_mm: 0, ground_clearance_mm: 0, situations });

test('a first need proposes one point of view and never invents a limit', () => {
  const first = startingNeed(null, 60);
  assert.equal(first.post_width_mm, 40);
  assert.equal(startingNeed(null, 0).post_width_mm, 0);
  assert.deepEqual([first.situations.length, first.situations[0].limit], [1, null]);
  assert.equal(needProblem(first), '');
  Schema.decodeUnknownSync(PrivacyNeed)(first);
});

test('sitting, standing, upstairs and passing by are offered, each measurable as it is', () => {
  const rows = [];
  for (const preset of [...SIGHTLINE_PRESETS, SIGHTLINE_PRESETS[0]]) rows.push(situationFrom(preset, rows));
  assert.equal(needProblem(need(...rows)), '');
  assert.equal(new Set(rows.map((row) => row.name)).size, rows.length);
  assert.ok(rows.some((row) => row.walk_mm > 0));
  assert.ok(rows.some((row) => row.observer_eye_mm < 1300) && rows.some((row) => row.observer_eye_mm > 3000));
});

test('a recorded need comes back as it was sent, whatever the measurement added to it', () => {
  const limit = { sense: 'at_most', visible_percent: 15, tolerance_points: 1 },
    recorded = measurement({ limit }, { name: 'Étage' });
  Schema.decodeUnknownSync(PrivacyMeasurement)(recorded);
  const again = startingNeed(recorded, 0);
  assert.deepEqual(again, need({ ...situation, limit }, { ...situation, name: 'Étage' }));
  assert.equal(sameNeed(again, startingNeed(recorded, 0)), true);
  again.situations[0] = { ...again.situations[0], limit: { ...limit, visible_percent: 20 } };
  assert.equal(sameNeed(again, startingNeed(recorded, 0)), false);
});

test('an empty or impossible value is named with its situation before the engine refuses it', () => {
  const row = (change) => need({ ...situation, ...change });
  for (const [value, message] of [
    [row({ name: ' ' }), /Situation 1 : donnez-lui un nom/],
    [need(situation, { ...situation, name: 'voisin DEBOUT ' }), /Deux situations portent le nom/],
    [row({ observer_eye_mm: NaN }), /« Voisin debout » : Hauteur des yeux .*entre 100 et 15 000/],
    [row({ target_top_mm: 400 }), /le haut de la cible doit dépasser son bas/],
    [row({ target_width_mm: 10 }), /Largeur de la cible/],
    [row({ limit: { sense: 'at_most', visible_percent: NaN, tolerance_points: 0 } }), /part visible limite/],
    [row({ limit: { sense: 'at_most', visible_percent: 10, tolerance_points: 60 } }), /tolérance/],
    [{ ...need(situation), post_width_mm: -1 }, /Largeur des poteaux/],
  ])
    assert.match(spaces(needProblem(value)), message);
});

test('limits, leaks and the worst place of a passage read in plain words', () => {
  const plain = (limit) => spaces(limitText(limit));
  assert.equal(limitText(null), 'Aucune limite');
  assert.equal(plain({ sense: 'at_most', visible_percent: 15, tolerance_points: 0 }), 'Au plus 15 %');
  assert.equal(plain({ sense: 'at_least', visible_percent: 12.5, tolerance_points: 2 }), 'Au moins 12,5 % ± 2 pts');
  const breakdown = { blocked_by_metal: 0.7, through_cutout: 0.1, through_gap: 0.2, around_frame: 0 };
  assert.equal(spaces(leaks({ breakdown })), '20,0 % par les joints, 10,0 % par les ajours');
  assert.equal(leaks(measured({ visible_fraction: 0 })), '');
  assert.equal(worstPlace(measured({})), '');
  assert.match(worstPlace(measured({ walk_mm: 4000, seen_from_offset_mm: -1200 })), /1,2 m vers la gauche/);
  assert.match(worstPlace(measured({ walk_mm: 4000, seen_from_offset_mm: 0 })), /face au milieu/);
});
