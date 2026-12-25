import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';
import { dayText, originState, takeBackRule } from '../src/thresholdOriginsModel.ts';

async function load() {
  const directory = mkdtempSync(fileURLToPath(new URL('../.threshold-origins-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/ThresholdOrigins.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'origins.mjs' } },
      },
    });
    return (await import(`${directory}/origins.mjs`)).ThresholdList;
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}

const row = (key, change = {}) => ({
  key,
  label: 'Seuil ' + key,
  value: 'au moins 9 mm',
  origin: 'workshop',
  origin_text: 'Profil atelier',
  confirmed: false,
  reference: '',
  date: '',
  note: '',
  ...change,
});
const report = (change = {}) => ({
  schema_version: 1,
  kind: 'ThresholdOrigins',
  workshop: 'Oxymax',
  etag: 'a'.repeat(64),
  rows: [row('bridges')],
  replaced: [],
  undo: null,
  conflict: false,
  to_analyse: false,
  unread_history: 0,
  ...change,
});

test('only a workshop rule can be shown as confirmed', () => {
  const said = (origin, confirmed) => originState({ origin, origin_text: 'Source', confirmed }).label;
  assert.equal(said('workshop', true), 'Source, confirmé');
  assert.equal(said('workshop', false), 'Source, non confirmé');
  assert.equal(said('default', false), 'Source, provisoire');
  for (const origin of ['brief', 'material', 'site', 'settings', 'published'])
    assert.doesNotMatch(said(origin, true), /confirmé/);
  assert.equal(dayText('2026-12-01'), '1er décembre 2026');
});

test('taking a rule back analyses again, and says when one of the two did not happen', async () => {
  const run = async (failing) => {
    const asked = [];
    const outcome = await takeBackRule(
      async (payload) => {
        asked.push(payload.operation);
        return payload.operation === failing ? undefined : {};
      },
      { path: '/p', expected: 'a'.repeat(64), rule: 'bridges', history: '1-x' },
    );
    return [outcome, asked];
  };
  assert.deepEqual(await run(), ['done', ['restore_workshop_rule', 'analyze']]);
  assert.deepEqual(await run('restore_workshop_rule'), ['unchanged', ['restore_workshop_rule']]);
  assert.deepEqual(await run('analyze'), ['to_analyse', ['restore_workshop_rule', 'analyze']]);
});

test('the list names each source, and puts a replaced workshop rule first with its way back', async () => {
  const List = await load();
  const html = (value, disabled = false) =>
    renderToStaticMarkup(React.createElement(List, { report: report(value), disabled, onTakeBack: () => {} }));
  const offer = {
    key: 'bridges',
    label: 'Largeur minimale des ponts',
    history: '1-x',
    current: '9 mm',
    confirmed: '12 mm',
    reference: 'Fiche fictive',
    date: '2026-12-01',
    confirmed_by: 'Opérateur fictif',
    note: '',
  };
  const replaced = html({ replaced: [offer] });
  assert.match(
    replaced,
    /9 mm\. L’atelier avait confirmé 12 mm \(Fiche fictive, 1er décembre 2026, Opérateur fictif\)/,
  );
  assert.ok(replaced.indexOf('Revenir à la règle de l’atelier') < replaced.indexOf('data-threshold="bridges"'));
  assert.match(html({ replaced: [offer] }, true), /<button[^>]*disabled/);
  assert.match(
    html({ undo: { key: 'bridges', label: 'Ponts', history: '2-x', current: '12 mm', previous: '9 mm' } }),
    /Annuler ce retour/,
  );
  const plain = html({ rows: [row('bridges', { confirmed: true, reference: 'Fiche', date: '2026-12-01' })] });
  assert.match(plain, /Profil atelier, confirmé/);
  assert.match(plain, /Fiche, 1er décembre 2026/);
  assert.doesNotMatch(plain, /<button|Relancez|illisible|plus stricte/);
  assert.match(html({ to_analyse: true }), /Relancez-la/);
  assert.match(html({ conflict: true }), /plus stricte/);
  assert.match(html({ unread_history: 2 }), /2 anciennes versions/);
});
