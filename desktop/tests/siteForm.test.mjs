import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SITE_DEFAULTS, SITE_FIELDS, designPressure, provisionalFields, siteIssue, siteOf } from '../src/siteForm.ts';

const site = (changes = {}) => ({ ...SITE_DEFAULTS, ...changes });

test('defaults match the provisional site of site_conditions.py and pass their own bounds', () => {
  assert.equal(siteIssue(site()), '');
  const python = readFileSync(new URL('../../src/oxypanel/site_conditions.py', import.meta.url), 'utf8');
  for (const field of SITE_FIELDS) {
    const bounds = python.match(new RegExp(`"${field.key}": \\(([\\d.]+), ([\\d.]+)\\)`));
    assert.ok(bounds, field.key);
    assert.deepEqual([Number(bounds[1]), Number(bounds[2])], [field.min, field.max], field.key);
    const fallback = python.match(new RegExp(`"${field.key}": ([\\d.]+),`));
    assert.equal(Number(fallback[1]), SITE_DEFAULTS[field.key], field.key);
  }
});

test('each numeric field is refused outside its bounds and accepted on them', () => {
  for (const field of SITE_FIELDS) {
    assert.equal(siteIssue(site({ [field.key]: field.min })), '', field.key);
    assert.equal(siteIssue(site({ [field.key]: field.max })), '', field.key);
    for (const wrong of [field.min / 2, field.max * 2, Number.NaN, Number.POSITIVE_INFINITY])
      assert.match(siteIssue(site({ [field.key]: wrong })), new RegExp(field.label.replace(/[()]/g, '.')), field.key);
  }
});

test('brackets belong to posts with brackets only, 2 to 12 per edge', () => {
  assert.equal(siteIssue(site({ supports: 'posts_with_brackets', brackets_per_edge: 3 })), '');
  for (const wrong of [null, 1, 13, 2.5])
    assert.equal(
      siteIssue(site({ supports: 'posts_with_brackets', brackets_per_edge: wrong })),
      'Pattes : 2 à 12 par bord.',
    );
  assert.equal(
    siteIssue(site({ supports: 'top_bottom_rails', brackets_per_edge: 4 })),
    'Pattes : réservées aux poteaux avec pattes.',
  );
  assert.equal(siteIssue(site({ supports: 'four_edges' })), '');
});

test('the source is bounded and vouches for default values', () => {
  assert.equal(siteIssue(site({ source: 'x'.repeat(1001) })), 'Source : 1 000 caractères au plus.');
  assert.deepEqual(
    provisionalFields(site()),
    SITE_FIELDS.map((field) => field.label),
  );
  assert.deepEqual(provisionalFields(site({ wind_pressure_kN_m2: 0.9 })).length, SITE_FIELDS.length - 1);
  assert.deepEqual(provisionalFields(site({ source: 'Étude de vent du 12 octobre' })), []);
  assert.deepEqual(provisionalFields(site({ source: '   ' })).length, SITE_FIELDS.length);
});

test('a project without site gets a copy of the defaults, never the shared object', () => {
  const fresh = siteOf(null);
  assert.deepEqual(fresh, SITE_DEFAULTS);
  fresh.cp_net = 2;
  assert.equal(SITE_DEFAULTS.cp_net, 1.3);
  const declared = site({ wind_pressure_kN_m2: 0.8 });
  const copy = siteOf({ site: declared });
  assert.deepEqual(copy, declared);
  assert.notEqual(copy, declared);
});

test('design pressure multiplies wind, cp_net and the load factor', () => {
  assert.ok(Math.abs(designPressure(site()) - 0.6 * 1.3 * 1.5) < 1e-12);
  assert.ok(Math.abs(designPressure(site({ wind_pressure_kN_m2: 0.8, load_factor: 1 })) - 1.04) < 1e-12);
});

test('a planted panel carries its depth, and only it does', async () => {
  const { withSupports, DEFAULT_EMBEDMENT_MM } = await import('../src/siteForm.ts');
  const planted = withSupports(site(), 'ground_stakes');
  assert.equal(planted.embedment_mm, DEFAULT_EMBEDMENT_MM);
  assert.equal(planted.brackets_per_edge, null);
  assert.equal(siteIssue(planted), '');
  assert.match(siteIssue({ ...planted, embedment_mm: 20 }), /Profondeur/);
  assert.match(siteIssue({ ...planted, embedment_mm: Number.NaN }), /Profondeur/);
  // Back to posts: the depth goes, the brackets come back for their own supports.
  const posts = withSupports({ ...planted, embedment_mm: 300 }, 'posts_with_brackets');
  assert.equal('embedment_mm' in posts, false);
  assert.equal(posts.brackets_per_edge, 3);
  assert.equal(withSupports(withSupports(planted, 'two_posts'), 'ground_stakes').embedment_mm, DEFAULT_EMBEDMENT_MM);
  assert.match(siteIssue({ ...site(), embedment_mm: 200 }), /réservée/);
  // With the panel height, the depth must leave part of the panel above ground.
  assert.equal(siteIssue({ ...planted, embedment_mm: 499 }, 500), '');
  assert.match(siteIssue({ ...planted, embedment_mm: 500 }, 500), /hors sol/);
  assert.match(siteIssue({ ...planted, embedment_mm: 1000 }, 500), /hors sol/);
  const python = readFileSync(new URL('../../src/oxypanel/site_conditions.py', import.meta.url), 'utf8');
  assert.match(python, /EMBEDMENT_BOUNDS = \(50\.0, 1000\.0\)/);
  assert.match(python, new RegExp(`DEFAULT_EMBEDMENT_MM = ${DEFAULT_EMBEDMENT_MM}\\.0`));
});

test('the site contract keeps a planted depth and refuses it elsewhere', async () => {
  const { Schema } = await import('effect');
  const { Site } = await import('../src/services/contracts/primitives.ts');
  const decode = Schema.decodeUnknownSync(Site);
  assert.deepEqual(decode(site({ supports: 'ground_stakes', embedment_mm: 200 })).embedment_mm, 200);
  assert.equal('embedment_mm' in decode(site()), false);
  for (const wrong of [
    site({ supports: 'ground_stakes' }),
    site({ embedment_mm: 200 }),
    site({ supports: 'ground_stakes', embedment_mm: 20 }),
  ])
    assert.throws(() => decode(wrong));
});

test('horizontal stiffeners are bounded, stripped on ground stakes, and validated by the contract', async () => {
  const { withHorizontalStiffeners, withSupports, DEFAULT_STIFFENER_PROFILE, DEFAULT_STIFFENER_SECTION, stiffenerPresetIndex } =
    await import('../src/siteForm.ts');
  const { Schema } = await import('effect');
  const { Site } = await import('../src/services/contracts/primitives.ts');
  const decode = Schema.decodeUnknownSync(Site);

  const stiffened = withHorizontalStiffeners(site(), 1);
  // A new traverse starts on a section the app can check; a label-only one stays possible and valid.
  const withSection = { count: 1, profile: DEFAULT_STIFFENER_PROFILE, section: DEFAULT_STIFFENER_SECTION };
  assert.deepEqual(stiffened.horizontal_stiffeners, withSection);
  assert.equal(siteIssue(stiffened), '');
  assert.deepEqual(decode(stiffened).horizontal_stiffeners, withSection);
  assert.equal(stiffenerPresetIndex(stiffened.horizontal_stiffeners.section), 1);
  const labelOnly = withHorizontalStiffeners(stiffened, 1, 'Lisse existante', null);
  assert.deepEqual(labelOnly.horizontal_stiffeners, { count: 1, profile: 'Lisse existante' });
  assert.equal(siteIssue(labelOnly), '');
  assert.deepEqual(decode(labelOnly).horizontal_stiffeners, { count: 1, profile: 'Lisse existante' });
  assert.deepEqual(withHorizontalStiffeners(stiffened, 2).horizontal_stiffeners.section, DEFAULT_STIFFENER_SECTION);
  for (const section of [
    { shape: 'tube', depth_mm: 40, breadth_mm: 40, wall_mm: 20 },
    { shape: 'flat', depth_mm: 0, breadth_mm: 40 },
  ]) {
    const wrong = site({ horizontal_stiffeners: { count: 1, profile: 'Tube', section } });
    assert.notEqual(siteIssue(wrong), '');
    assert.throws(() => decode(wrong));
  }

  // Preserved across compatible supports, removed when switching to ground_stakes or count 0.
  assert.equal(withSupports(stiffened, 'four_edges').horizontal_stiffeners?.count, 1);
  assert.equal('horizontal_stiffeners' in withSupports(stiffened, 'ground_stakes'), false);
  assert.equal('horizontal_stiffeners' in withHorizontalStiffeners(stiffened, 0), false);

  for (const wrong of [
    site({ horizontal_stiffeners: { count: 0, profile: 'Tube 40' } }),
    site({ horizontal_stiffeners: { count: 4, profile: 'Tube 40' } }),
    site({ horizontal_stiffeners: { count: 1, profile: '   ' } }),
    site({ supports: 'ground_stakes', embedment_mm: 200, horizontal_stiffeners: { count: 1, profile: 'Tube 40' } }),
  ]) {
    assert.notEqual(siteIssue(wrong), '');
    assert.throws(() => decode(wrong));
  }
});

test('editing a section updates its suggested designation and preserves a workshop reference', async () => {
  const { withHorizontalStiffeners, withStiffenerSection, STIFFENER_PRESETS } = await import('../src/siteForm.ts');
  const flat = STIFFENER_PRESETS[4];
  const initial = withHorizontalStiffeners(site(), 1, flat.profile, flat.section);
  const resized = withStiffenerSection(initial, { ...flat.section, depth_mm: 52 });
  assert.equal(resized.horizontal_stiffeners.profile, 'Plat 52 × 5 mm sur chant');
  const tube = { shape: 'tube', depth_mm: 52, breadth_mm: 28, wall_mm: 2.5 };
  assert.equal(withStiffenerSection(resized, tube).horizontal_stiffeners.profile, 'Tube 52 × 28 × 2,5 mm');
  const named = withHorizontalStiffeners(resized, 1, 'Référence atelier 17');
  assert.equal(withStiffenerSection(named, tube).horizontal_stiffeners.profile, 'Référence atelier 17');
});
