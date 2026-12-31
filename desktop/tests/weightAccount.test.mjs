import './sourceLoader.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
const { weightAccount } = await import('../src/weightAccount.ts');
const { CALCULABLE_CASES, caseLoads, completedCases, enteredCase, siteCase } = await import('../src/loadCases.ts');
const { SITE_DEFAULTS, withSupports } = await import('../src/siteForm.ts');
const { default: WeightCard } = await import('../src/WeightCard.tsx');
const { default: LoadCaseCards } = await import('../src/LoadCaseCards.tsx');

// Net areas of feuille-fin.svg and feuille-renforce.svg, measured by the engine (tests/test_weight_pilot.py).
const THIN = 47047.890625;
const REINFORCED = 47347.890625;
const flat = { pressure_MPa: 0, gravity_m_s2: [0, 0, -9.80665] };
const sheet = (areaMm2, loads = flat, more = {}) => ({
  areaMm2,
  thicknessMm: 3,
  densityKgM3: 7850,
  loads,
  widthMm: 400,
  ...more,
});
const text = (node) =>
  renderToStaticMarkup(node)
    .replace(/<[^>]+>/g, ' ')
    .replace(/[\s\u00a0\u202f]+/g, ' ');

test('300 mm² more metal on the pilot sheet weighs 7.065 g more', () => {
  const [a, b] = [THIN, REINFORCED].map((area) => weightAccount(sheet(area)));
  assert.ok(Math.abs((b.massKg - a.massKg) * 1000 - 7.065) < 1e-9);
  assert.ok(Math.abs(b.referenceN - a.referenceN - 0.007065 * 9.80665) < 1e-9);
});

test('the reference weight is a landmark: gravity alone puts the weight in the case, once', () => {
  const lying = weightAccount(sheet(THIN));
  assert.ok(Math.abs(lying.totalN[2] + lying.referenceN) < 1e-9);
  assert.equal(lying.doubled, false);
  const weightless = weightAccount(sheet(THIN, { pressure_MPa: 1e-5, gravity_m_s2: [0, 0, 0] }));
  assert.equal(weightless.gravityShare, 0);
  assert.ok(Math.abs(weightless.totalN[2] - 1e-5 * THIN) < 1e-9);
});

test('a pressure that already stands for the weight is reported beside gravity', () => {
  const pressure = -3 * 7850e-9 * 9.80665;
  assert.equal(weightAccount(sheet(THIN, { ...flat, pressure_MPa: pressure })).doubled, true);
  // Upward pressure against the weight, or gravity in the plane of the sheet, is not a second weight.
  assert.equal(weightAccount(sheet(THIN, { ...flat, pressure_MPa: -pressure })).doubled, false);
  const standing = { pressure_MPa: pressure, gravity_m_s2: [0, -9.80665, 0] };
  assert.equal(weightAccount(sheet(THIN, standing)).doubled, false);
});

test('the mass of a run wins over a drawing that moved on, and gaps give no figure', () => {
  const run = weightAccount(sheet(THIN, flat, { massKg: 1 }));
  assert.equal(run.massKg, 1);
  assert.ok(Math.abs(run.areaMm2 - 1 / (3 * 7850e-9)) < 1e-6);
  assert.equal(weightAccount(sheet(null)), null);
  assert.equal(weightAccount(sheet(THIN, flat, { densityKgM3: NaN })), null);
  assert.equal(weightAccount(sheet(THIN, { pressure_MPa: NaN, gravity_m_s2: [0, 0, 0] })), null);
});

test('a traverse is weighed from its section only, and the installed mass stays unknown', () => {
  const section = { shape: 'tube', depth_mm: 40, breadth_mm: 40, wall_mm: 3 };
  const [known] = weightAccount(sheet(THIN, flat, { stiffeners: { count: 2, profile: 'T', section } })).accessories;
  assert.ok(Math.abs(known.massKg - 2 * (1600 - 34 * 34) * 400 * 7850e-9) < 1e-9);
  const [unknown] = weightAccount(sheet(THIN, flat, { stiffeners: { count: 1, profile: 'T' } })).accessories;
  assert.equal(unknown.massKg, null);
  const shown = text(
    createElement(WeightCard, { input: sheet(THIN), material: 'S355J2W', proposed: true, source: 'dessin analysé' }),
  );
  assert.match(shown, /Masse de la tôle 1,108 kg/);
  assert.match(shown, /Masse totale posée Inconnue au moins 1,11 kg/);
  assert.match(shown, /S355J2W, proposée par défaut, à confirmer/);
  const named = 'S355J2W (nuance proposée par défaut, à confirmer avec Oxymax)';
  const once = text(
    createElement(WeightCard, { input: sheet(THIN), material: named, proposed: true, source: 'dessin analysé' }),
  );
  assert.equal(once.match(/à confirmer/g).length, 1);
});

test('only the two weight cases are recognised, whatever else is entered', () => {
  for (const item of CALCULABLE_CASES)
    assert.equal(enteredCase({ support: item.support, loads: caseLoads(item) })?.id, item.id);
  assert.equal(enteredCase({ support: 'clamped_perimeter', loads: flat }), null);
  assert.equal(enteredCase({ support: 'simply_supported_perimeter', loads: { ...flat, pressure_MPa: 1e-5 } }), null);
});

const metrics = {
  flatness: {
    site_supports: 'two_posts',
    wind_pressure_kN_m2: SITE_DEFAULTS.wind_pressure_kN_m2,
    design_pressure_kN_m2: 0.7,
    governing_support: 'vertical_edges',
    supports: { vertical_edges: { deflection_mm: 12.34, deflection_limit_mm: 9, yield_ratio: 0.5 } },
  },
};
const cards = (mechanics, runs = []) =>
  createElement(LoadCaseCards, { mechanics, site: null, metrics, runs, onChoose() {}, onShowRun() {}, onSite() {} });

test('the site case is an estimate for its own supports and never a clamped perimeter', () => {
  const site = siteCase(SITE_DEFAULTS, false, metrics);
  assert.deepEqual(site.edges, ['left', 'right']);
  assert.equal(site.clamped, false);
  const shown = text(cards({ support: 'clamped_perimeter', loads: flat }));
  assert.match(shown, /Pose de site estimation seulement/);
  assert.match(shown, /valeur provisoire, soit 0,7 kN\/m² de calcul/);
  assert.match(shown, /flèche 12,3 mm pour 9 mm visés, 50 % de la limite élastique/);
  assert.match(shown, /Cas saisi actuellement Pourtour encastré/);
  assert.equal(siteCase(withSupports(SITE_DEFAULTS, 'ground_stakes'), false, metrics).estimate, null);
  assert.equal(siteCase({ ...SITE_DEFAULTS, wind_pressure_kN_m2: 0.9 }, true, metrics).estimate, null);
});

test('a finished run of a case can be opened again', () => {
  const [handling] = CALCULABLE_CASES;
  const mechanics = { support: handling.support, loads: caseLoads(handling) };
  const run = { id: 'r1', current: true, execution_status: 'completed', results: {}, data: { case: mechanics } };
  const runs = [{ ...run, id: 'r3', current: false }, { ...run, id: 'r2', results: null }, run];
  assert.deepEqual(completedCases(runs), { handling: 'r1' });
  const markup = renderToStaticMarkup(cards(mechanics, runs));
  assert.equal(markup.match(/Revoir son calcul/g).length, 1);
  assert.match(markup, /data-case="handling" data-chosen/);
  assert.doesNotMatch(markup, /data-case="other"/);
});
