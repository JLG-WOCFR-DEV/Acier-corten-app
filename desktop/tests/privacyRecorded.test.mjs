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
    const { measurement, situation } = await import('./privacyFixture.mjs');
    const current = render(measurement({ limit: { sense: 'at_most', visible_percent: 15, tolerance_points: 0 } }));
    assert.match(current, /data-privacy-recorded="current"/);
    assert.match(current, /<strong>Besoin non tenu\.<\/strong>/);
    assert.match(current, /alimente la fiche de décision/);
    assert.match(current, /25,0\u00a0%/);
    assert.match(current, /Au plus 15\u00a0%/);
    const undecided = render(measurement({}));
    assert.match(undecided, /Mesuré, objectif non défini/);
    assert.doesNotMatch(undecided, /Besoin (non )?tenu/);
    const stale = render({ ...measurement({}), current: false, stale_reason: 'Dessin modifié depuis la mesure.' });
    assert.match(stale, /data-privacy-recorded="stale"/);
    assert.match(stale, /Mesure périmée\.<\/strong> Dessin modifié depuis la mesure\./);
    // The need of a stale measurement stays, ready to be measured again.
    assert.match(stale, new RegExp(`value="${situation.name}"`));
    assert.doesNotMatch(render(null), /data-privacy-recorded/);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
