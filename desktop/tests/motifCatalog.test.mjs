import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { validateCatalog } from '../src/motifCatalog.ts';

const root = new URL('../../src/oxypanel/data/motifs/', import.meta.url);
const catalog = JSON.parse(readFileSync(new URL('catalog.json', root), 'utf8'));

test('frontend reads the packaged catalog and verifies sources and thumbnails', () => {
  const value = validateCatalog(catalog);
  assert.equal(value.entries.length, 38);
  for (const entry of value.entries) {
    for (const [field, hash] of [
      ['source', 'sourceSha256'],
      ['thumbnail', 'thumbnailSha256'],
    ]) {
      const bytes = readFileSync(new URL('sources/' + entry[field], root));
      assert.equal(createHash('sha256').update(bytes).digest('hex'), entry[hash]);
    }
  }
  const legacy = (kind) => value.entries.filter((x) => x.legacy?.kind === kind).map((x) => x.legacy.id);
  assert.deepEqual(legacy('preset'), [
    'solid',
    'rounds',
    'botanical',
    'island',
    'bridge',
    'slots',
    'dense',
    'triptych',
    'raster',
  ]);
  assert.deepEqual(legacy('trial'), ['sparse', 'leaves', 'fronds', 'tight', 'close', 'island']);
  // A decorative motif is never rejected; beyond 50 % open, the OPEN_AREA warning puts it under review.
  for (const x of value.entries.filter((x) => x.category === 'decorative')) {
    assert.notEqual(x.expectedGeometry, 'rejected', x.id);
    if (x.expectedGeometry === 'review_required') assert.ok(x.reference.openAreaPercent > 50, x.id);
  }
});

test('incomplete or incoherent metadata never enters the gallery', () => {
  for (const [key, bad] of [
    ['panelWidthMm', NaN],
    ['panelHeightMm', Infinity],
    ['panelWidthMm', true],
    ['panels', true],
    ['version', false],
    ['source', '../private.svg'],
    ['thumbnail', '/image.svg'],
    ['thumbnail', 'a.dxf'],
    ['sourceSha256', 'bad'],
    ['provenance', null],
    ['polarity', 'filled_is_void'],
  ]) {
    const value = structuredClone(catalog);
    value.entries[0][key] = bad;
    assert.throws(() => validateCatalog(value), Error, key);
  }
  const missing = structuredClone(catalog);
  delete missing.entries[0].thumbnailSha256;
  assert.throws(() => validateCatalog(missing));
  const future = structuredClone(catalog);
  future.schemaVersion = 2;
  assert.throws(() => validateCatalog(future));
  const duplicate = structuredClone(catalog);
  duplicate.entries.push(structuredClone(duplicate.entries[0]));
  assert.throws(() => validateCatalog(duplicate));
  duplicate.entries[duplicate.entries.length - 1] = structuredClone(duplicate.entries.find((x) => x.legacy));
  duplicate.entries.at(-1).id = 'other-id';
  assert.throws(() => validateCatalog(duplicate));
});

test('decorative metrics are tied to the exact source and dimensions', () => {
  const entries = catalog.entries.filter((x) => x.collection === 'atelier');
  assert.equal(entries.length, 23);
  assert.equal(
    entries.reduce((n, x) => n + x.panels, 0),
    29,
  );
  for (const [key, bad] of [
    ['sourceSha256', '0'.repeat(64)],
    ['massKg', 0],
    ['openAreaPercent', 99],
    ['metalAreaMm2', NaN],
    ['densityKgM3', 0],
    ['panelWidthMm', 800],
    ['dxfRoundtrip', 'yes'],
  ]) {
    const changed = structuredClone(catalog);
    changed.entries[0].reference[key] = bad;
    assert.throws(() => validateCatalog(changed), Error, key);
  }
});

test('a stake panel carries a planted mounting, and nothing else does', () => {
  const stakes = catalog.entries.filter((x) => x.mounting);
  assert.deepEqual(
    stakes.map((x) => x.id),
    ['atelier-piquet-fentes', 'atelier-piquet-bambou', 'atelier-piquet-graminees'],
  );
  assert.ok(
    stakes.every(
      (x) => x.mounting.supports === 'ground_stakes' && x.mounting.embedmentMm === 200 && x.reference.thicknessMm === 5,
    ),
  );
  for (const bad of [
    { supports: 'two_posts', embedmentMm: 200 },
    { supports: 'ground_stakes', embedmentMm: 20 },
    { supports: 'ground_stakes' },
  ]) {
    const changed = structuredClone(catalog);
    changed.entries.find((x) => x.mounting).mounting = bad;
    assert.throws(() => validateCatalog(changed), Error);
  }
});
