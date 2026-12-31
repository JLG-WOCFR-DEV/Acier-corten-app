import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {stressColor, legendGradient, ratioGradient} from '../src/plateGeometry.ts';
import {formatSurface, probeFromVertices} from '../src/inspection.ts';
import {WEBGL_UNAVAILABLE} from '../src/sessionState.ts';
import {AXIS_COLORS, STRESS_MAP_FILTER, amplificationCaption, fieldNotice, resolvedSceneTheme, sceneChrome, viewSceneKey} from '../src/view3dChrome.ts';

const triangle = {
  kind: 'result', panel: 1, current: true, width_mm: 10, height_mm: 10, thickness_mm: 2,
  mass_kg: 0.001, weight_N: 0.01,
  positions_mm: [[0, 0, 0], [10, 0, 0], [0, 10, 0]], triangles: [[0, 1, 2]],
  displacements_mm: [[0, 0, 1], [0, 0, 1], [0, 0, 1]],
  stress: {location: 'node_faces', top_MPa: [4, 8, 12], bottom_MPa: [1, 2, 3], max_MPa: 12, display_method: 'Faces DKT de test', units: 'MPa'},
};

test('theme changes the stage and leaves the scientific palette in place', () => {
  const light = sceneChrome('light');
  const dark = sceneChrome('dark');
  assert.notEqual(light.clear, dark.clear);
  assert.notEqual(light.grid, dark.grid);
  assert.equal(light.clear, '#ffffff');
  assert.equal(dark.clear, '#0a0a0a');
  const before = stressColor(6, 12).toArray();
  const after = stressColor(6, 12).toArray();
  assert.deepEqual(before, after);
  assert.equal(legendGradient, 'linear-gradient(90deg,#2443a2,#1786ba,#54c7b7,#f1d45d,#df6e32,#a91d39)');
  assert.equal(ratioGradient, 'linear-gradient(90deg,#397092,#ddd1a1,#f1ad46,#b43242)');
  for (const chrome of [light, dark]) {
    assert.equal(legendGradient.includes(chrome.clear), false);
    assert.equal(ratioGradient.includes(chrome.grid), false);
  }
  assert.equal(STRESS_MAP_FILTER, 'none');
  assert.deepEqual(AXIS_COLORS, {x: '#ff0000', y: '#00ff00', z: '#0000ff'});
});

test('the scene key ignores the theme and a probe keeps its physical value', () => {
  const key = viewSceneKey('démonstration', '2026-09-30T00:00:00Z', 1, 'calculation-kept');
  assert.equal(key, 'démonstration:2026-09-30T00:00:00Z:1:calculation-kept');
  assert.equal(key.includes('dark'), false);
  assert.equal(key.includes('light'), false);
  assert.equal(resolvedSceneTheme('light dark'), 'dark');
  assert.equal(resolvedSceneTheme('light'), 'light');
  const reading = probeFromVertices(triangle, 1, 1, [1, 0, 0], [0, 1, 2]);
  assert.equal(reading.covered, true);
  if (reading.covered) assert.equal(reading.von_mises_MPa, 4);
  const again = probeFromVertices(triangle, 1, 1, [1, 0, 0], [0, 1, 2]);
  assert.deepEqual(again, reading);
});

test('amplification names the displacement, and a missing map is stated', () => {
  assert.match(amplificationCaption(0), /Déplacement non amplifié/);
  assert.match(amplificationCaption(0), /épaisseur réelle/);
  assert.match(amplificationCaption(1), /Déplacement réel ×1/);
  assert.match(amplificationCaption(12), /Déplacement amplifié ×12/);
  assert.match(amplificationCaption(12), /épaisseur réelle/);
  assert.match(fieldNotice('geometry', 'stress'), /Aucune carte de contraintes/);
  assert.match(fieldNotice('result', 'metal'), /Aucune carte de contraintes/);
  assert.match(fieldNotice('result', 'stress'), /von Mises/);
  assert.match(fieldNotice('result', 'stress'), /chants/);
  assert.match(fieldNotice('result', 'yield'), /ne prédit pas des zones plastifiées/);
  assert.match(formatSurface('wall'), /Chant : aucune contrainte calculée/);
  assert.match(WEBGL_UNAVAILABLE, /WebGL 2/);
  assert.ok(WEBGL_UNAVAILABLE.length < 120);
});

test('the 3D stylesheet does not invert the stress map', () => {
  const css = readFileSync(new URL('../src/view3d.css', import.meta.url), 'utf8');
  const workbench = readFileSync(new URL('../src/workbench.css', import.meta.url), 'utf8');
  assert.equal(/filter\s*:\s*invert/.test(css), false);
  assert.equal(/filter\s*:\s*hue-rotate/.test(css), false);
  assert.match(css, /filter:\s*none/);
  assert.equal(/filter\s*:\s*invert/.test(workbench), false);
  assert.match(css, /var\(--surface\)/);
  assert.match(css, /var\(--action\)/);
});

test('the scrollbars of the page never cross an open dialog, which keeps its own', () => {
  const css = readFileSync(new URL('../src/style.css', import.meta.url), 'utf8');
  const rule = css.slice(css.indexOf('@supports (hanging-punctuation: first)'));
  assert.match(rule, /^@supports[^{]*\{\s*\* \{\s*scrollbar-width: var\(--scrollbars-behind-dialog, auto\);/);
  // Native dialogs, and those of the component library, which have no `open`.
  const library = String.raw`\[data-slot='dialog-content'\], \[data-slot='sheet-content'\]`;
  assert.match(
    rule,
    new RegExp(
      String.raw`:root:has\(:is\(dialog\[open\], ${library}\)\),\s*dialog:has\(dialog\[open\]\) \{\s*--scrollbars-behind-dialog: none;`,
    ),
  );
  assert.match(
    rule,
    new RegExp(String.raw`:is\(dialog\[open\]:not\(:has\(dialog\[open\]\)\), ${library}\) \{\s*--scrollbars-behind-dialog: auto;`),
  );
});
