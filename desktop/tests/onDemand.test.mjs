import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React, { Suspense } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';

const source = (name) => fileURLToPath(new URL('../src/' + name, import.meta.url));

async function helper() {
  const directory = mkdtempSync(fileURLToPath(new URL('../.on-demand-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: source('onDemand.tsx'),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'onDemand.mjs' } },
      },
    });
    return (await import(`${directory}/onDemand.mjs`)).onDemand;
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}

const h = React.createElement;
const drawn = (Screen) => renderToStaticMarkup(h(Suspense, { fallback: 'attente' }, h(Screen, { name: 'dossier' })));
const settled = () => new Promise((done) => setTimeout(done, 0));

test('a screen fetched in advance is drawn at once, without its waiting text', async () => {
  const onDemand = await helper();
  let fetched = 0;
  const Screen = onDemand(async () => {
    fetched += 1;
    return { default: ({ name }) => h('p', null, name) };
  });
  assert.equal(fetched, 0, 'nothing is fetched before it is asked for');
  assert.match(drawn(Screen), /attente/);
  Screen.preload();
  await settled();
  assert.equal(drawn(Screen), '<p>dossier</p>');
  const before = fetched;
  Screen.preload();
  assert.equal(fetched, before, 'a fetched screen is not fetched again');
});

test('a failed advance fetch stays quiet and does not prevent a later one', async () => {
  const onDemand = await helper();
  let failing = true;
  const Screen = onDemand(async () => {
    if (failing) throw new Error('absent');
    return { default: ({ name }) => h('p', null, name) };
  });
  Screen.preload();
  await settled();
  failing = false;
  Screen.preload();
  await settled();
  assert.equal(drawn(Screen), '<p>dossier</p>');
});

test('the dossier and the recipe stay out of the startup code', () => {
  for (const [file, screen] of [
    ['shell/Workspace.tsx', 'DossierView'],
    ['views/GeometryView.tsx', 'RecipePanel'],
  ]) {
    const text = readFileSync(source(file), 'utf8');
    assert.doesNotMatch(text, new RegExp(`import ${screen} from`));
    assert.match(text, new RegExp(`${screen} = onDemand\\(`));
  }
});
