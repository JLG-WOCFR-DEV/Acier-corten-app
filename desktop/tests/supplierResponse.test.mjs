import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

test('the reply form records Oxymax’s answer and asks before copying its rules', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.supplier-response-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/SupplierResponse.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'reply.mjs' } },
      },
    });
    const { default: SupplierResponse, confirmedRules } = await import(directory + '/reply.mjs');
    assert.deepEqual(confirmedRules({ bridges: '6,5', holes: ' ', open_area: '40' }), {
      bridges: { value: 'Largeur minimale des ponts : 6.5 mm', measurement: { unit: 'mm', value: 6.5 } },
      open_area: { value: 'Ajour global maximal : 40 %', measurement: { unit: '%', value: 40 } },
    });
    const render = (replies) =>
      renderToStaticMarkup(
        React.createElement(SupplierResponse, {
          replies,
          locked: false,
          record: async () => true,
          apply: async () => {},
        }),
      );
    const empty = render([]);
    assert.match(empty, /Enregistrer la réponse de l’atelier/);
    assert.match(empty, /ne vaut que pour la révision envoyée/);
    const reply = {
      id: 'response-' + 'a'.repeat(32),
      response_date: '2026-12-16',
      reference: 'OXY-118',
      quantity: 6,
      decision: 'accepted_with_reservations',
      reservations: 'Ponts trop fins en bas.',
      current: true,
      rules_pending: ['bridges'],
      rules_applied: [],
    };
    const pending = render([reply]);
    assert.match(pending, /data-supplier-decision="accepted_with_reservations"/);
    assert.match(pending, /Réserves : Ponts trop fins en bas\./);
    assert.match(pending, /Reporter au profil atelier/);
    assert.match(pending, /relance l’analyse/);
    const applied = render([{ ...reply, current: false, rules_pending: [], rules_applied: ['bridges'] }]);
    assert.doesNotMatch(applied, /Reporter au profil atelier/);
    assert.match(applied, /1 règle\(s\) reportée\(s\)/);
    assert.match(applied, /ne vaut plus pour lui/);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
