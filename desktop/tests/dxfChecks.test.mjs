import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

test('each property read back from the DXF is listed, and an older analysis says what it lacks', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.dxf-checks-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/DxfChecks.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'checks.mjs' } },
      },
    });
    const { default: DxfChecks } = await import(directory + '/checks.mjs');
    const show = (checks) => renderToStaticMarkup(React.createElement(DxfChecks, { checks }));
    const html = show([
      { id: 'unit', passed: true, detail: 'millimètres' },
      { id: 'layers', passed: false, detail: 'Calque masqué' },
      { id: 'direction', passed: null, detail: 'non contrôlé' },
    ]);
    assert.match(html, /Unité : millimètres<\/li>/);
    assert.match(html, /Calques : Calque masqué \(à corriger\)/);
    assert.match(html, /aucune compensation du trait/);
    assert.match(show(undefined), /Réanalysez/);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
