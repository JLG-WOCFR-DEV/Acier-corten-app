import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

async function load() {
  const directory = mkdtempSync(fileURLToPath(new URL('../.width-map-k1-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/LaserZones.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'laserZones.mjs' } },
      },
    });
    return (await import(`${directory}/laserZones.mjs`)).default;
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}

test('K1 LaserZones exposes the continuous metal-width map action alongside zone inspection', async () => {
  const LaserZones = await load();
  const html = renderToStaticMarkup(
    React.createElement(LaserZones, {
      path: '/p',
      revision: 'rev-0001',
      panel: 1,
      disabled: false,
      perform: async () => undefined,
      onLocate: () => {},
    }),
  );
  assert.match(html, /Mesurer le métal par zone/);
  assert.match(html, /Carte continue des largeurs de métal/);
});
