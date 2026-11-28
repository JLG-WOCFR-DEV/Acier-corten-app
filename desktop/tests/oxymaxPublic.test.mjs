import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  oxymaxPublic,
  publishedBriefLines,
  publishedCapacityLines,
  isOxymax,
  OXYMAX_LASER_SOURCE,
} from '../src/oxymaxPublic.ts';
import { buildCuttingPrompt, initialCuttingSpec } from '../src/cuttingPrompt.ts';
import { findingMessage } from '../src/journeyMessages.ts';

test('the interface reads the same published file as the worker, with its sources', () => {
  const python = JSON.parse(
    readFileSync(new URL('../../src/oxypanel/data/oxymax_public.json', import.meta.url), 'utf8'),
  );
  assert.deepEqual(oxymaxPublic, python);
  assert.equal(OXYMAX_LASER_SOURCE, 'https://www.oxymax.fr/nos-services/decoupe-laser/');
  const lines = publishedCapacityLines().join('\n');
  assert.match(lines, /12 000 × 2 500/);
  assert.match(lines, /0,5 mm au minimum, 50 mm au maximum en acier/);
  assert.match(lines, /S355J2WP/);
});

test('published capacities never pass for confirmed workshop rules', () => {
  const brief = publishedBriefLines();
  assert.match(brief, /ne publie ni largeur minimale de pont/);
  assert.doesNotMatch(brief, /confirm(é|ée)s? par Oxymax/);
  assert.ok(oxymaxPublic.not_published.includes('largeur minimale des ponts'));
});

test('only Oxymax or an unnamed workshop receives the published envelope in the AI brief', () => {
  assert.ok(isOxymax('') && isOxymax('Oxymax') && isOxymax(' Oxymax  (Bretagne) '));
  assert.ok(!isOxymax('Autre atelier') && !isOxymax('Oxymaxx'));
  const spec = initialCuttingSpec();
  assert.match(buildCuttingPrompt('Un feuillage', spec), /Capacités publiées par Oxymax/);
  assert.doesNotMatch(
    buildCuttingPrompt('Un feuillage', { ...spec, supplier: 'Autre atelier' }),
    /Capacités publiées par Oxymax/,
  );
});

test('capacity findings have a plain explanation', () => {
  for (const code of ['LASER_TABLE_EXCEEDED', 'THICKNESS_OUTSIDE_PUBLISHED_RANGE'])
    assert.notEqual(findingMessage(code).title, 'Observation à examiner');
});
