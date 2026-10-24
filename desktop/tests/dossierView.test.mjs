import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

test('the dossier content announces the quotation PDF and JSON alongside the panel drawings', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.quotation-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/views/DossierView.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'dossier.mjs' } },
      },
    });
    const { default: DossierView } = await import(directory + '/dossier.mjs');
    const fixture = JSON.parse(readFileSync(new URL('./dossierReview.fixture.json', import.meta.url)));
    for (const state of ['empty', 'accepted']) {
      const data = fixture[state];
      const html = renderToStaticMarkup(
        React.createElement(DossierView, {
          data,
          settings: data.project.settings,
          native: false,
          busy: false,
          exportState: { ready: false, title: '', reason: '', action: 'export', tone: 'warning' },
          packagePanelsReady: false,
          packageQuantity: 2,
          packageQuantityReady: true,
          quantityIssue: '',
          setPackageQuantity() {},
          onCutting() {},
          onWorkshop() {},
        }),
      );
      assert.match(html, /<li>Demande de devis \(PDF\)<\/li>/);
      assert.match(html, /<li>Demande de devis \(JSON\)<\/li>/);
      assert.match(html, /DXF et SVG/);
      assert.match(html, /autorisation de fabrication reste à obtenir/);
    }
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
