import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

test('B4 CompositionVariantsPanel renders safely without mutating the project on mount', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.b4-variants-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/CompositionVariantsPanel.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'panel.mjs' } },
      },
    });
    const { default: CompositionVariantsPanel } = await import(directory + '/panel.mjs');
    const calls = [];
    const html = renderToStaticMarkup(
      React.createElement(CompositionVariantsPanel, {
        path: '/tmp/project',
        panel: 1,
        revision: 'rev-1',
        hasRecipe: false,
        widthMm: 900,
        heightMm: 1800,
        native: true,
        busy: false,
        usable: true,
        preserved: [],
        onPreservedChange() {},
        perform: async (payload) => {
          calls.push(payload);
          return undefined;
        },
        onKeepOriginal() {},
      }),
    );
    assert.equal(calls.length, 0);
    assert.match(html, /Comparer des compositions \(bambou\)/);
    assert.match(html, /raccord reconstruit/);
    assert.match(html, /Ramures/);
    assert.match(html, /Feuillage/);
    assert.match(html, /Vagues/);
    assert.match(html, /Treillis/);
    assert.match(html, /Bibliothèque locale de compositions retenues/);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
