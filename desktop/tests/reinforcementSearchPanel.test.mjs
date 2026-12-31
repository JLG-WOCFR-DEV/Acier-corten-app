import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

const DEFAULT_CASE = {
  support: 'clamped_perimeter',
  loads: { pressure_MPa: 1e-5, gravity_m_s2: [0, 0, 0], application: 'unspecified' },
};
const STANDING = {
  support: 'clamped_bottom',
  loads: { pressure_MPa: 0, gravity_m_s2: [0, -9.80665, 0], application: 'single_static' },
};

test('the search panel states the calculated case and lets leaves be protected', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.reinforcement-panel-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/ReinforcementSearchPanel.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'panel.mjs' } },
      },
    });
    const { default: Panel, capacityNote } = await import(directory + '/panel.mjs');
    assert.equal(capacityNote(undefined), '', 'a search recorded before C4 has no capacity');
    const batch = (slots, reduced_by) => ({ mesh_mm: 6, wanted: 3, slots, reduced_by });
    assert.equal(capacityNote({ batches: [batch(3, null)], repeated_alone: [] }), '');
    assert.equal(
      capacityNote({ batches: [batch(2, 'processors'), batch(1, 'memory')], repeated_alone: [] }),
      'Recherche ralentie : 1 calcul à la fois au lieu de 3 (mémoire libre insuffisante pour plus). Le choix des renforts n’en dépend pas.',
    );
    assert.match(capacityNote({ batches: [], repeated_alone: [{}, {}] }), /^2 calculs interrompus .* repris seuls\./);
    const render = (mechanics, unsaved = false) =>
      renderToStaticMarkup(
        React.createElement(Panel, {
          path: '/projet',
          panel: 1,
          widthMm: 400,
          heightMm: 400,
          previewSvg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400"/>',
          mechanics,
          thicknessMm: 3,
          unsaved,
          native: true,
          busy: false,
          usable: true,
          perform: async () => undefined,
          preserved: [],
          onPreservedChange() {},
          onSelectProposal() {},
          onKeepOriginal() {},
        }),
      );
    const search = (html) => html.match(/<button[^>]*>Chercher des renforts<\/button>/)[0];

    const fresh = render(DEFAULT_CASE);
    assert.match(fresh, /Pourtour encastré idéal/);
    assert.match(fresh, /pression 10 Pa vers \+Z · usage non précisé/);
    assert.match(fresh, /<dd>3 mm<\/dd>/);
    assert.match(fresh, /Cas par défaut d’un projet neuf/);
    assert.match(search(fresh), /disabled/, 'the default case needs an explicit confirmation');
    assert.match(fresh, /Protéger le dessin \(0 zone\)/);
    assert.match(fresh, /class="zone-backdrop"/, 'the analysed panel is drawn under the zone plan');

    const declared = render(STANDING);
    assert.doesNotMatch(declared, /Cas par défaut/);
    assert.match(declared, /poids propre 9,81 m\/s², axe Y \(plaque dressée\)/);
    assert.doesNotMatch(search(declared), /disabled/);

    const pending = render(STANDING, true);
    assert.match(pending, /Enregistrez la configuration/);
    assert.match(search(pending), /disabled/);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
