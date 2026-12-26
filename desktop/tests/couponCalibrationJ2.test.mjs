import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

async function load() {
  const directory = mkdtempSync(fileURLToPath(new URL('../.coupon-j2-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/TrialCoupon.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'coupon.mjs' } },
      },
    });
    return (await import(`${directory}/coupon.mjs`)).default;
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}

const coupon = {
  id: 'coupon-' + 'a'.repeat(32),
  created_utc: '2026-12-20T10:00:00Z',
  revision_id: 'rev-0001',
  scope: { grade: 'S355J2W', thickness_mm: 3, process: 'laser_fibre' },
  choices: { series: ['bridges', 'slots'], step: 'wide' },
  pieces: [],
  series: [
    {
      key: 'bridges',
      code: 'P',
      title: 'Ponts',
      unit: 'mm',
      threshold: 4,
      rule: { source: 'default', status: 'provisional', label: 'Provisoire', reference: '', date: '' },
    },
    {
      key: 'slots',
      code: 'F',
      title: 'Fentes',
      unit: 'mm',
      threshold: 3,
      rule: { source: 'default', status: 'provisional', label: 'Provisoire', reference: '', date: '' },
    },
  ],
  specimens: [
    { id: 'M1', piece: 'references', quantity: 'Côté du carré ajouré', nominal: 20, unit: 'mm', side: null },
    { id: 'P1', piece: 'graded', quantity: 'Largeur du pont', nominal: 2, unit: 'mm', side: 'below' },
    { id: 'P2', piece: 'graded', quantity: 'Largeur du pont', nominal: 4, unit: 'mm', side: 'at' },
    { id: 'F1', piece: 'graded', quantity: 'Largeur de la fente', nominal: 3, unit: 'mm', side: 'at' },
  ],
  archive_name: 'Coupon-essai.zip',
  archive_sha256: 'b'.repeat(64),
  readings: [
    {
      recorded_utc: '2026-12-21T10:00:00Z',
      measured_on: '2026-12-21',
      person: 'Jérôme',
      instrument: 'Pied à coulisse',
      rows: [{ id: 'P1', value: 2.0, uncertainty: 0.05, observation: 'OK' }],
    },
  ],
};

test('J2 TrialCoupon shows series-by-series stepping controls and the explicit profile-proposal trigger', async () => {
  const TrialCoupon = await load();
  const html = renderToStaticMarkup(
    React.createElement(TrialCoupon, {
      path: '/p',
      revision: 'rev-0001',
      coupons: [coupon],
      busy: false,
      unsaved: false,
      perform: async () => undefined,
      save: async () => null,
    }),
  );
  assert.match(html, /Saisie série par série/);
  assert.match(html, /Références \(0\/1\)/);
  assert.match(html, /P · Ponts \(0\/2\)/);
  assert.match(html, /F · Fentes \(0\/1\)/);
  assert.match(html, /Série suivante/);
  assert.match(html, /Tout afficher/);
  assert.match(html, /Proposer une mise à jour du profil atelier/);
});
