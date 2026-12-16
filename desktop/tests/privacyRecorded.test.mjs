import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

test('the privacy panel says whether the recorded measurement still holds', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.privacy-recorded-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/PrivacySightlinePanel.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'privacy.mjs' } },
      },
    });
    const { default: PrivacySightlinePanel } = await import(directory + '/privacy.mjs');
    const render = (recorded) =>
      renderToStaticMarkup(
        React.createElement(PrivacySightlinePanel, {
          path: '/projet',
          native: true,
          busy: false,
          unsaved: false,
          dirty: false,
          gapMm: 0,
          recorded,
          perform: async () => undefined,
        }),
      );
    const base = { measured_utc: '2026-12-16T10:00:00Z', visible_fraction: 0.25 };
    const current = render({ ...base, current: true, stale_reason: null });
    assert.match(current, /data-privacy-recorded="current"/);
    assert.match(current, /alimente la fiche de décision/);
    const stale = render({ ...base, current: false, stale_reason: 'Dessin modifié depuis la mesure.' });
    assert.match(stale, /data-privacy-recorded="stale"/);
    assert.match(stale, /Périmée : Dessin modifié depuis la mesure\./);
    assert.doesNotMatch(render(null), /data-privacy-recorded/);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
