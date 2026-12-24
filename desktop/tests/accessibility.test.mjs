import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';
import * as THREE from 'three';
import { describeDirection } from '../src/inspection.ts';
import { sceneDescription } from '../src/view3d/sceneDescription.ts';
import { legendGradient, ratioGradient } from '../src/plateGeometry.ts';
import { markerRadius, readableRadius } from '../src/findingPlaces.ts';
import { arrowTurn, turnCamera } from '../src/view3d/orbitKeys.ts';

const tokens = readFileSync(new URL('../src/theme/tokens.css', import.meta.url), 'utf8');
/** The neutral tokens of a theme, as luminances; a translucent one is laid over `under`. */
function theme(selector) {
  const block = tokens.slice(tokens.indexOf(`\n${selector} {`)).split('}')[0];
  return (name, under = 0) => {
    const [, light, alpha] = block.match(new RegExp(`--${name}: oklch\\(([\\d.]+) 0 0(?: / (\\d+)%)?\\)`));
    if (!alpha) return Number(light) ** 3;
    // Browsers blend the encoded values.
    const encode = (y) => (y <= 0.0031308 ? 12.92 * y : 1.055 * y ** (1 / 2.4) - 0.055),
      mixed = (encode(Number(light) ** 3) * alpha + encode(under) * (100 - alpha)) / 100;
    return mixed <= 0.04045 ? mixed / 12.92 : ((mixed + 0.055) / 1.055) ** 2.4;
  };
}
const contrast = (a, b) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);

for (const [name, selector] of [
  ['light', ':root'],
  ['dark', '.dark'],
])
  test(`${name} theme: secondary text reaches 4.5:1, field edges and focus 3:1, on each surface`, () => {
    const colour = theme(selector);
    for (const surface of ['background', 'card', 'muted']) {
      const under = colour(surface);
      assert.ok(contrast(colour('muted-foreground'), under) >= 4.5, `text on ${surface}`);
      assert.ok(contrast(colour('input', under), under) >= 3, `field edge on ${surface}`);
      assert.ok(contrast(colour('ring'), under) >= 3, `focus on ${surface}`);
    }
  });

test('the scales of the fields do not depend on the theme', () => {
  for (const scale of [legendGradient, ratioGradient]) assert.doesNotMatch(scale, /var\(/);
});

test('a direction is told from the face seen', () => {
  assert.equal(describeDirection([0, 0, 1]), 'Face avant');
  assert.equal(describeDirection([1, 0, 1]), 'Face avant · vue 45° à droite du panneau');
  assert.equal(describeDirection([-1, 0, -1]), 'Face arrière · vue 45° à gauche du panneau');
  assert.equal(describeDirection([0, -1, 1]), 'Face avant · 45° au-dessous');
});

test('the 3D view is described with its panel, its field and its peak', () => {
  const data = {
    panel: 2,
    width_mm: 900,
    height_mm: 1800,
    thickness_mm: 3,
    peak_normal: { signed_mm: -4.2, position_mm: [450, 0, 0] },
  };
  const text = sceneDescription({ data, view: 'front', field: 'stress', maximum: 84, fixed: false });
  assert.match(text, /^Panneau 2, 900 × 1\s800 mm, épaisseur 3 mm\. Vu de face\./);
  assert.match(text, /von Mises, de 0 en bleu à 84 MPa en rouge/);
  assert.match(text, /Flèche normale la plus grande : -4,2 mm, à X 450 et Y 0 mm/);
  assert.match(text, /Entrée pour sonder au centre\.$/);
  const metal = sceneDescription({
    data,
    view: null,
    caption: 'Acier Corten',
    field: 'metal',
    maximum: 0,
    fixed: true,
  });
  assert.doesNotMatch(metal, /MPa|Flèche/);
  assert.match(metal, /Point de vue fixé par la photo\.$/);
});

test('the numbers of the findings follow the size of the interface, up to a share of the drawing', () => {
  // 900 × 1800 mm on 360 pixels: the usual radius is 8 pixels.
  assert.equal(markerRadius(900, 1800, 1, readableRadius(0.2, 12)), 40);
  assert.equal(markerRadius(900, 1800, 1, readableRadius(0.2, 26)) * 0.2, 0.62 * 26);
  assert.equal(markerRadius(900, 1800, 1, readableRadius(0.05, 26)), 150);
});

test('the arrows turn the camera around the panel at the same distance', () => {
  const camera = new THREE.PerspectiveCamera(),
    controls = { target: new THREE.Vector3(10, 0, 0), maxPolarAngle: Math.PI, update() {} };
  camera.position.set(10, 0, 100);
  assert.equal(arrowTurn({ key: 'a', shiftKey: false }), undefined);
  for (let i = 0; i < 9; i++) turnCamera({ camera, controls }, arrowTurn({ key: 'ArrowRight', shiftKey: false }));
  assert.ok(camera.position.distanceTo(new THREE.Vector3(110, 0, 0)) < 1e-6);
  for (let i = 0; i < 20; i++) turnCamera({ camera, controls }, arrowTurn({ key: 'ArrowUp', shiftKey: false }));
  assert.ok(Math.abs(camera.position.y - 100) < 1e-3, 'it stops above the panel');
});

test('the bar announces how an action ended, not each of its steps', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.status-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      resolve: { alias: { '@': fileURLToPath(new URL('../src', import.meta.url)) } },
      build: {
        ssr: fileURLToPath(new URL('../src/shell/StatusBar.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'status.mjs' } },
      },
    });
    const { StatusBar } = await import(directory + '/status.mjs');
    const said = (messages, step) =>
      renderToStaticMarkup(
        React.createElement(StatusBar, { status: { tone: 'neutral', text: 'Prêt' }, busy: false, messages, step }),
      ).match(/data-announcement="true">([^<]*)</)[1];
    assert.equal(said([], ''), '', 'the region waits, empty');
    assert.equal(said(['Maillage'], 'Maillage'), '');
    assert.equal(said(['Maillage', 'Calcul terminé.'], 'Maillage'), 'Calcul terminé.');
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
