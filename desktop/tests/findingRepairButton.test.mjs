import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

test('every cutting warning except an island offers a one-click repair', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.finding-repair-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/views/GeometryView.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'geometry.mjs' } },
      },
    });
    const { GeometryInspection } = await import(directory + '/geometry.mjs');
    const findings = [
      { code: 'CUTOUT_NECK', severity: 'warning', message: 'Col étroit', position_mm: [93, 125] },
      { code: 'OPEN_AREA', severity: 'warning', message: 'Ajour élevé' },
      { code: 'DISCONNECTED_METAL', severity: 'error', message: 'Îlot', position_mm: [10, 10] },
      // Recette 2.4: a stock warning was offered a drawing repair that cannot lift it.
      { code: 'STOCK_TO_CONFIRM', severity: 'warning', message: 'Disponibilité de tôle à confirmer' },
    ];
    const render = (prepareRepair) =>
      renderToStaticMarkup(
        React.createElement(GeometryInspection, {
          selected: { index: 1, findings, geometry_status: 'review_required' },
          original: null,
          native: true,
          busy: false,
          usable: true,
          proposal: null,
          livePreview: null,
          prepareBridges: async () => {},
          mode: 'geometry',
          finding: null,
          setFinding() {},
          setView() {},
          prepareBridge: async () => {},
          prepareRepair,
          setError() {},
        }),
      );
    const html = render(async () => {});
    assert.equal(html.match(/Corriger ce constat/g)?.length, 2);
    assert.match(html, /Relier l’îlot/);
    assert.doesNotMatch(render(undefined), /Corriger ce constat/);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
