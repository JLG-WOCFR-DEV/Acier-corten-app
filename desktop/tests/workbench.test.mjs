import './sourceLoader.mjs';
const { test } = await import('node:test');
import assert from 'node:assert/strict';
const { workbenchModel } = await import('../src/shell/workbenchModel.ts');
const { isShortWindow } = await import('../src/shellFrame.ts');
import { modelInput } from './modelFixture.mjs';
// workbench.ts is the panes' TypeScript contract, with no runtime exports.
// Exercise the composition supplied through that contract to preview/inspection.
test('the composition retains all plates while inspection selects one applied panel', () => {
  const input = modelInput({ panel: 2 });
  const value = workbenchModel(input);
  assert.equal(value.selected.index, 2);
  assert.equal(value.platesConfig.panels, 3);
  assert.equal(value.platesMotif.kind, 'panels');
  assert.equal(value.platesMotif.hrefs.length, 3);
  assert.equal(value.drawn, input.data.project.revisions[0].settings);
});
test('an unsaved size changes the composition but preserves the applied drawing dimensions', () => {
  const input = modelInput({ unsaved: true });
  input.config.settings.panel_width_mm += 100;
  const value = workbenchModel(input);
  assert.equal(value.platesConfig.panel_width_mm, 1000);
  assert.equal(value.drawn.panel_width_mm, 900);
  assert.equal(value.usable, false);
});
test('short windows move settings to a sheet independently of project state', () => {
  assert.equal(isShortWindow(799), true);
  assert.equal(isShortWindow(800), false);
  const input = modelInput();
  const before = structuredClone(input);
  workbenchModel(input);
  assert.deepEqual(input, before);
});
