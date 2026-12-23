import './sourceLoader.mjs';
import assert from 'node:assert/strict';
const { test } = await import('node:test');
const { loadPanelWidths, savePanelWidths, panelLayoutViewport, panelWidthKey } =
  await import('../src/hooks/usePanelLayout.ts');
test('stored widths are bounded and corrupt or private storage falls back to usable defaults', () => {
  for (const value of ['invalid', null, '{}'])
    assert.deepEqual(loadPanelWidths(1400, { getItem: () => value }), { parameters: 270, inspection: 290 });
  assert.deepEqual(
    loadPanelWidths(1400, {
      getItem() {
        throw Error('private');
      },
    }),
    { parameters: 270, inspection: 290 },
  );
  const widths = loadPanelWidths(1050, { getItem: () => '{"parameters":999,"inspection":999}' });
  assert.ok(widths.parameters >= 220 && widths.inspection >= 200);
  assert.ok(1050 - widths.parameters - widths.inspection - 16 >= 340);
});
test('keyboard resizing follows each panel edge, preserves canvas space and ignores unrelated keys', () => {
  const widths = { parameters: 270, inspection: 290 };
  assert.equal(panelWidthKey(widths, 'parameters', 'ArrowRight', 1400).parameters, 286);
  assert.equal(panelWidthKey(widths, 'inspection', 'ArrowRight', 1400).inspection, 274);
  assert.equal(panelWidthKey(widths, 'parameters', 'Home', 1400), null);
  assert.equal(panelWidthKey({ parameters: 220, inspection: 200 }, 'parameters', 'ArrowLeft', 800).parameters, 220);
  assert.equal(panelWidthKey({ parameters: 420, inspection: 420 }, 'inspection', 'ArrowLeft', 1600).inspection, 420);
});
test('width persistence writes only the panel preference and tolerates denied storage', () => {
  const calls = [],
    widths = { parameters: 280, inspection: 300 };
  savePanelWidths(widths, { setItem: (...args) => calls.push(args) });
  assert.deepEqual(calls, [['oxypanel.panels', JSON.stringify(widths)]]);
  assert.doesNotThrow(() =>
    savePanelWidths(widths, {
      setItem() {
        throw Error('private');
      },
    }),
  );
});
test('window classes use scaled CSS pixels and choose how many panes are open', () => {
  assert.deepEqual(panelLayoutViewport(1400, 799, 1), {
    width: 1400,
    height: 799,
    stackedLayout: false,
    shortWindow: true,
    panes: 'wide',
  });
  assert.equal(panelLayoutViewport(1400, 800, 1).shortWindow, false);
  assert.equal(panelLayoutViewport(1049, 1000, 1).panes, 'docked');
  assert.equal(panelLayoutViewport(1050, 540, 1).panes, 'wide');
  assert.equal(panelLayoutViewport(1400, 1000, 1.5).panes, 'docked');
  assert.equal(panelLayoutViewport(1400, 1000, 2.01).panes, 'cover');
  assert.equal(panelLayoutViewport(899, 1000, 1).stackedLayout, true);
  const scaled = panelLayoutViewport(1600, 1200, 1.5);
  assert.equal(scaled.shortWindow, false);
  assert.ok(Math.abs(scaled.width - 1600 / 1.5) < 1);
});
