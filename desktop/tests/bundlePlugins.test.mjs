import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';
import { motifCatalogPlugin, trimThree } from '../bundlePlugins.ts';
import { expandCatalog, validateCatalog } from '../src/motifCatalog.ts';

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8');
const catalogPath = fileURLToPath(new URL('../../src/oxypanel/data/motifs/catalog.json', import.meta.url));

test('the shipped catalogue gives back every field the interface reads', () => {
  const full = validateCatalog(JSON.parse(readFileSync(catalogPath, 'utf8')));
  const shipped = motifCatalogPlugin().load(catalogPath);
  assert.ok(shipped.length < 0.65 * JSON.stringify(full).length);
  const expected = full.entries.map(({ thumbnailSha256, polarity, provenance, ...row }) => row);
  assert.deepEqual(expandCatalog(JSON.parse(shipped)).entries, expected);
  assert.equal(motifCatalogPlugin().load('/elsewhere/catalog.json'), null);
});

test('three keeps its code: only indentation and the unused animation statements go', () => {
  const source = read('../node_modules/three/build/three.core.js');
  const trimmed = trimThree(source);
  const lines = (code) => code.split('\n').map((line) => line.trim()).filter(Boolean);
  const kept = lines(trimmed);
  let next = 0;
  const removed = lines(source).filter((line) => (line === kept[next] ? (next++, false) : true));
  assert.equal(next, kept.length);
  const statement = /^(?:\w*KeyframeTrack|PropertyBinding)\.(?:prototype\.)?\w+ = /;
  assert.ok(!kept.some((line) => statement.test(line)));
  assert.equal(removed.filter((line) => statement.test(line)).length, 24);
  assert.ok(removed.length < 120, String(removed.length));
  assert.ok(removed.every((line) => !/^(?:class|function|export|import)\b/.test(line)));
});

test('nothing in the application uses the animation system left out of three', () => {
  const src = fileURLToPath(new URL('../src/', import.meta.url));
  for (const file of readdirSync(src, { recursive: true }).filter((name) => /\.tsx?$/.test(name)))
    assert.doesNotMatch(
      readFileSync(join(src, file), 'utf8'),
      /\b(?:Animation(?:Mixer|Clip|Action|Utils|Loader)|\w*KeyframeTrack|PropertyBinding|GLTFLoader)\b/,
      file,
    );
});

test('the direct webview calls name the only window of the application', () => {
  const { windows } = JSON.parse(read('../src-tauri/tauri.conf.json')).app;
  assert.deepEqual(windows.map((window) => window.label), ['main']);
  assert.match(read('../src/services/desktopService.ts'), /const WEBVIEW = 'main';/);
});
