import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';
import { protectedZonesKey, zonesFor } from '../src/protectedZones.ts';

// Recette 2.4: the leaf protected for the junction had to be drawn again for the reinforcement search.
test('protected zones belong to the open project and panel, not to a tool', () => {
  const leaf = [340, 1585, 100, 62];
  const key = protectedZonesKey('/projets/bambou', 1);
  const state = { key, zones: [leaf] };
  assert.deepEqual(zonesFor(state, protectedZonesKey('/projets/bambou', 1)), [leaf]);
  assert.deepEqual(zonesFor(state, protectedZonesKey('/projets/bambou', 2)), []);
  assert.deepEqual(zonesFor(state, protectedZonesKey('/projets/ramures', 1)), []);
  assert.deepEqual(zonesFor(state, protectedZonesKey(undefined, 1)), []);
  assert.deepEqual(zonesFor({ key: '', zones: [leaf] }, ''), []);
});

test('the junction, AI retouch and search tools all show the zones drawn in another one', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.protected-zones-test-', import.meta.url)));
  try {
    const entry = (name) => fileURLToPath(new URL(`../src/${name}.tsx`, import.meta.url));
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: true,
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: {
          input: {
            junction: entry('JunctionReinforcePanel'),
            retouch: entry('AiRetouchPanel'),
            search: entry('ReinforcementSearchPanel'),
          },
          output: { entryFileNames: '[name].mjs' },
        },
      },
    });
    const leaf = [340, 1585, 100, 62];
    const common = {
      path: '/projets/bambou',
      panel: 1,
      widthMm: 900,
      heightMm: 1800,
      previewSvg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 1800"/>',
      native: true,
      busy: false,
      usable: true,
      perform: async () => undefined,
      preserved: [leaf],
      onPreservedChange() {},
      onSelectProposal() {},
      onKeepOriginal() {},
    };
    const search = {
      mechanics: {
        support: 'simply_supported_perimeter',
        loads: { pressure_MPa: 0, gravity_m_s2: [0, 0, -9.80665], application: 'single_static' },
      },
      thicknessMm: 3,
      unsaved: false,
    };
    for (const [name, extra, count] of [
      ['junction', {}, /Protéger le dessin \(1 zone\)/],
      ['retouch', {}, /Zones de dessin protégées \(1 zone\)/],
      ['search', search, /Protéger le dessin \(1 zone\)/],
    ]) {
      const { default: Panel } = await import(`${directory}/${name}.mjs`);
      const html = renderToStaticMarkup(React.createElement(Panel, { ...common, ...extra }));
      assert.match(html, count, name);
      assert.match(html, /value="1585"/, name);
    }
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
