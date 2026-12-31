import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

async function load() {
  const directory = mkdtempSync(fileURLToPath(new URL('../.coupon-photos-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/CouponPhotos.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'photos.mjs' } },
      },
    });
    return (await import(`${directory}/photos.mjs`)).default;
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}

const coupon = { id: 'coupon-' + 'a'.repeat(32), archive_sha256: 'b'.repeat(64), specimens: [{ id: 'P1' }] };
const photo = (id, change = {}) => ({
  id: 'photo-' + id.repeat(32),
  coupon_id: coupon.id,
  specimens: ['P1'],
  taken_on: '2026-12-20',
  person: 'Recette',
  permission: 'Accord fictif de recette',
  caption: '',
  original_name: 'vue.jpg',
  has_location: false,
  withdrawn_utc: null,
  ...change,
});

test('photos say who allowed them, what they show, and that they stay on this machine', async () => {
  const CouponPhotos = await load();
  const photos = [
    photo('1'),
    photo('2', { specimens: [], has_location: true, caption: 'Vue d’ensemble' }),
    photo('3', { withdrawn_utc: '2026-12-21T10:00:00Z', original_name: 'retiree.jpg' }),
    photo('4', { coupon_id: 'coupon-' + 'c'.repeat(32), original_name: 'ailleurs.jpg' }),
  ];
  const html = renderToStaticMarkup(
    React.createElement(CouponPhotos, {
      path: '/p',
      coupon,
      photos,
      busy: false,
      unsaved: false,
      perform: async () => undefined,
      pick: async () => null,
    }),
  );
  assert.match(html, /Photos du coupon \(2\)/);
  assert.match(html, /aucun dossier d’atelier/);
  assert.match(html, /Éprouvettes P1/);
  assert.match(html, /Coupon entier/);
  assert.match(html, /Autorisation : Accord fictif de recette/);
  assert.equal(html.match(/lieu de la prise de vue/g).length, 1);
  // Nothing is shown as sound before its file has been read.
  assert.equal(html.match(/Pas encore vérifiée/g).length, 2);
  assert.match(html, /1 photo retirée/);
  assert.doesNotMatch(html, /retiree\.jpg|ailleurs\.jpg/);
});
