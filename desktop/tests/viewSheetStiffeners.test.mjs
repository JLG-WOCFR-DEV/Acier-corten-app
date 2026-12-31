import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';
import { sheetStiffeners } from '../src/viewSheetModel.ts';

const square = (x0, y0, x1, y1) => [
  [x0, y0],
  [x1, y0],
  [x1, y1],
  [x0, y1],
  [x0, y0],
];
const plate = {
  kind: 'geometry',
  panel: 1,
  width_mm: 900,
  height_mm: 1800,
  thickness_mm: 3,
  polygons: [{ outer: square(0, 0, 900, 1800), holes: [square(100, 300, 800, 1500)] }],
};
const site = (count, profile = 'Tube carré 40 × 40 × 3 mm') => ({
  project: { name: 'Essai', site: { supports: 'posts_with_brackets', horizontal_stiffeners: { count, profile } } },
});

test('stiffener axes split the height in equal spans, like the quick beam model', () => {
  assert.deepEqual(sheetStiffeners(site(1), 1800), { profile: 'Tube carré 40 × 40 × 3 mm', heights_mm: [900] });
  assert.deepEqual(sheetStiffeners(site(3), 1800).heights_mm, [450, 900, 1350]);
  for (const bad of [site(0), site(4), site(1.5), site(2, '  '), { project: { site: null } }, null])
    assert.equal(sheetStiffeners(bad, 1800), null);
  assert.equal(sheetStiffeners(site(2), 0), null);
});

test('the sheet draws each stiffener on the face and the back and cites it as provisional', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.view-sheet-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/ViewSheet.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'sheet.mjs' } },
      },
    });
    const { default: ViewSheet } = await import(directory + '/sheet.mjs');
    const html = renderToStaticMarkup(React.createElement(ViewSheet, { data: plate, project: site(2) }));
    assert.equal((html.match(/class="sheet-stiffener"/g) ?? []).length, 1);
    // SVG paint order: the metal on the back must not cover the rear axes.
    assert.ok(html.lastIndexOf('class="sheet-face"') < html.indexOf('class="sheet-stiffener"'));
    const longProfile = 'W'.repeat(120);
    const longSheet = renderToStaticMarkup(
      React.createElement(ViewSheet, { data: plate, project: site(3, longProfile) }),
    );
    assert.equal((longSheet.match(/<tspan[^>]*>W{60}<\/tspan>/g) ?? []).length, 2);
    // Two axes, each drawn across the face and across the back.
    const group = html.slice(html.indexOf('class="sheet-stiffener"'), html.indexOf('>Traverses T1'));
    assert.equal((group.match(/<line /g) ?? []).length, 4);
    assert.match(html, /Traverses T1 600, T2 1[\s\u00a0\u202f]200 mm du bas/);
    assert.match(html, /provisoire, liaison sans jeu supposée/);
    assert.match(
      html,
      /2 traverses horizontales \(Tube carré 40 × 40 × 3 mm, provisoire\) à 600, 1[\s\u00a0\u202f]200 mm du bas/,
    );
    const plain = renderToStaticMarkup(React.createElement(ViewSheet, { data: plate, project: { project: {} } }));
    assert.doesNotMatch(plain, /sheet-stiffener/);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
