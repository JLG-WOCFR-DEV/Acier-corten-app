import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

async function load(entry, name) {
  const directory = mkdtempSync(fileURLToPath(new URL('../.sheet-lot-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL(`../src/${entry}`, import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: name } },
      },
    });
    return await import(`${directory}/${name}`);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}

test('a quote keeps absent amounts as unknown and drops the amount of a line not included', async () => {
  const { emptyQuote, readQuote } = await load('quoteForm.ts', 'quote.mjs');
  const entry = { ...emptyQuote('2026-12-24'), supplier: ' Atelier ', reference: 'D-1', total: '1 480,50' };
  const read = readQuote(entry);
  assert.equal(read.issue, '');
  assert.equal(read.quote.total, 1480.5);
  assert.equal(read.quote.supplier, 'Atelier');
  assert.equal(read.quote.sheets, null);
  assert.deepEqual(read.quote.lines.transport, { state: 'unknown', amount: null });
  const line = (state, amount) => ({ ...entry, lines: { ...entry.lines, material: { state, amount } } });
  assert.deepEqual(readQuote(line('included', '120')).quote.lines.material, { state: 'included', amount: 120 });
  assert.deepEqual(readQuote(line('excluded', '120')).quote.lines.material, { state: 'excluded', amount: null });
  assert.match(readQuote(line('included', 'abc')).issue, /Matière : montant illisible/);
  assert.match(readQuote({ ...entry, total: '' }).issue, /au moins le total/);
  assert.match(readQuote({ ...entry, sheets: '1,5' }).issue, /entier/);
});

test('a kept quote stays readable and asks to count the sheets before calling it current', async () => {
  const { default: SheetLot } = await load('SheetLot.tsx', 'lot.mjs');
  const unknown = { state: 'unknown', amount: null };
  const quote = {
    id: 'quote-' + 'a'.repeat(32),
    supplier: 'Atelier fictif',
    reference: 'ESSAI-1',
    received_on: '2026-12-22',
    recorded_utc: '2026-12-24T10:00:00Z',
    currency: 'EUR',
    tax: 'excluded',
    total: 480,
    sheets: null,
    lines: {
      fixed: unknown,
      material: { state: 'included', amount: 120 },
      cutting: unknown,
      finish: unknown,
      transport: { state: 'excluded', amount: null },
    },
    pieces: [{ id: 'P1', quantity: 2 }],
    estimate: { nominal_sheets: 2, mixed_sheets: null },
  };
  const html = renderToStaticMarkup(
    React.createElement(SheetLot, {
      path: '/p',
      revision: 'rev-1',
      coupons: [],
      quotes: [quote],
      busy: false,
      unsaved: false,
      perform: async () => undefined,
    }),
  );
  assert.match(html, /480 EUR · hors taxes/);
  assert.match(html, /Matière : 120 EUR · Découpe : inconnu/);
  assert.match(html, /Transport : exclu/);
  assert.match(html, /Tôles annoncées : inconnu/);
  assert.match(html, /Comptez les tôles pour savoir/);
});
