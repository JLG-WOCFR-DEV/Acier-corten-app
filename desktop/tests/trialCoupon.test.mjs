import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

const specimens = [
  { id: 'P1', piece: 'graded', quantity: 'Largeur du pont', nominal: 4, unit: 'mm', side: 'below' },
  { id: 'P3', piece: 'graded', quantity: 'Largeur du pont', nominal: 8, unit: 'mm', side: 'at' },
];

async function load(entry, name) {
  const directory = mkdtempSync(fileURLToPath(new URL('../.trial-coupon-test-', import.meta.url)));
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

test('a reading keeps what is filled in, with a decimal comma and its doubt', async () => {
  const { readEntries } = await load('couponForm.ts', 'form.mjs');
  const typed = (value, uncertainty, observation = '') => ({ value, uncertainty, observation });
  assert.deepEqual(readEntries(specimens, { P1: typed('3,72', '0,05'), P3: typed('', '', ' ') }), {
    rows: [{ id: 'P1', value: 3.72, uncertainty: 0.05, observation: '' }],
    issue: '',
  });
  assert.deepEqual(readEntries(specimens, { P3: typed('', '', 'Pont fondu') }).rows, [
    { id: 'P3', value: null, uncertainty: null, observation: 'Pont fondu' },
  ]);
  assert.match(readEntries(specimens, {}).issue, /au moins une/);
  assert.match(readEntries(specimens, { P1: typed('4', '') }).issue, /P1 : indiquez la mesure et son incertitude/);
  assert.match(readEntries(specimens, { P1: typed('quatre', '1') }).issue, /P1 : mesure illisible/);
  assert.match(readEntries(specimens, { P1: typed('4', '0') }).issue, /toujours une incertitude/);
});

test('a kept coupon says which revision it came from and never calls a gap within the doubt a gap', async () => {
  const { default: TrialCoupon } = await load('TrialCoupon.tsx', 'coupon.mjs');
  const coupon = {
    id: 'coupon-' + 'a'.repeat(32),
    created_utc: '2026-12-24T10:00:00Z',
    revision_id: 'rev-1',
    scope: { grade: null, thickness_mm: 3, process: 'laser_fibre' },
    archive_name: 'Coupon.zip',
    archive_sha256: 'b'.repeat(64),
    specimens,
    readings: [
      {
        recorded_utc: '2026-12-24T11:00:00Z',
        measured_on: '2026-12-24',
        person: 'A. Martin',
        instrument: 'Pied à coulisse',
        rows: [
          { id: 'P1', value: 3.7, uncertainty: 0.05, observation: '' },
          { id: 'P3', value: 7.98, uncertainty: 0.05, observation: 'Net' },
        ],
      },
    ],
  };
  const html = renderToStaticMarkup(
    React.createElement(TrialCoupon, {
      path: '/p',
      revision: 'rev-2',
      coupons: [coupon],
      busy: false,
      unsaved: false,
      perform: async () => undefined,
      save: async () => null,
    }),
  );
  assert.match(html, /version précédente du panneau/);
  assert.match(html, /−0,3</);
  assert.match(html, /dans l’incertitude/);
  assert.match(html, /Nuance non déclarée, 3 mm/);
  assert.match(html, /ne valide aucune règle/);
});
