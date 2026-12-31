import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { transformSync } from 'rolldown/utils';
const names = [
  'viewSheet',
  'platesPreview',
  'journey',
  'siteDialog',
  'workshopMeasurementInput',
  'projectDialogs',
  'workbenchFlatness',
  'screenBoundary',
];
for (const name of names)
  test(name + ' browser recipe and fixture parse without a server', () => {
    for (const suffix of ['.browser.mjs', '.fixture.tsx']) {
      const path = new URL('./' + name + suffix, import.meta.url);
      const output = transformSync(path.pathname, readFileSync(path, 'utf8'), { jsx: { runtime: 'automatic' } });
      assert.deepEqual(output.errors, [], JSON.stringify(output.errors));
      assert.ok(output.code.length > 0);
    }
    const html = readFileSync(new URL('./' + name + '.fixture.html', import.meta.url), 'utf8');
    assert.ok(html.includes('/tests/' + name + '.fixture.tsx'));
  });
test('shared browser helpers and synthetic profile fixture parse without browser globals', () => {
  for (const name of ['browserHarness.mjs', 'viewSheetContrast.browser.mjs', 'workshopStateFixture.ts']) {
    const path = new URL('./' + name, import.meta.url);
    const output = transformSync(path.pathname, readFileSync(path, 'utf8'));
    assert.deepEqual(output.errors, []);
    // Keep each local import resolvable; syntax checks never execute document/window code.
    for (const match of output.code.matchAll(/(?:from|import\()\s*['"](\.[^'"]+)['"]/g)) {
      const target = new URL(match[1], path);
      assert.ok(['', '.ts', '.tsx', '.mjs'].some((ext) => existsSync(new URL(target.href + ext))));
    }
  }
});

// Server rendering checks actual JSX branches even when the sandbox cannot host
// a browser. These assertions complement, and do not replace, the DOM recipes.
await import('./sourceLoader.mjs');
const { createElement } = await import('react');
const { renderToStaticMarkup } = await import('react-dom/server');
const { default: ViewSheet } = await import('../src/ViewSheet.tsx');
const paired = JSON.parse(readFileSync(new URL('./pairedViews.fixture.json', import.meta.url), 'utf8'));
test('the actual sheet renders view titles, project/panel identity and first-angle symbol', () => {
  const html = renderToStaticMarkup(createElement(ViewSheet, { data: paired.scenes[0], project: paired.snapshot }));
  for (const text of [
    'Face',
    'Dos',
    'Dessus',
    'Chant gauche',
    'Coupe A-A',
    'paired-slots',
    'Panneau 1 / 3',
    '1ᵉʳ dièdre',
  ])
    assert.ok(html.includes(text), text);
  assert.match(html, /class="sheet-symbol"/);
  assert.match(html, /class="sheet-cartouche"/);
  assert.equal((html.match(/type="range"/g) ?? []).length, 1);
});
test('the actual sheet renders B-B and a second slider for a vertical provisional finding', () => {
  const scene = {
    ...paired.scenes[0],
    polygons: [
      {
        outer: [
          [0, 0],
          [900, 0],
          [900, 1800],
          [0, 1800],
          [0, 0],
        ],
        holes: [
          [
            [100, 100],
            [800, 100],
            [800, 898],
            [100, 898],
            [100, 100],
          ],
          [
            [100, 902],
            [800, 902],
            [800, 1700],
            [100, 1700],
            [100, 902],
          ],
        ],
      },
    ],
  };
  const html = renderToStaticMarkup(
    createElement(ViewSheet, {
      data: scene,
      project: paired.snapshot,
      findings: [{ code: 'THIN_METAL', position_mm: [450, 900], evidence: { ratio: 2 } }],
    }),
  );
  assert.ok(html.includes('Coupe B-B'));
  assert.equal((html.match(/type="range"/g) ?? []).length, 2);
  assert.ok(html.includes('THIN_METAL'));
});
