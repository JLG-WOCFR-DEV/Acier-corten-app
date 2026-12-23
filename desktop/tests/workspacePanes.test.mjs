import './sourceLoader.mjs';
import assert from 'node:assert/strict';
const { test } = await import('node:test');
const { INITIAL_PANES, openPanes, paneContext, paneLayout, withPane } = await import('../src/workspacePanes.ts');
const { keepDrawing, resizeDrawing, restoreDrawing } = await import('../src/workspaceMemory.ts');
const { centreOn } = await import('../src/drawingTools.ts');
const { screenToPanel } = await import('../src/panelCoordinates.ts');

test('the window width decides between three panes, one beside the plate and one over it', () => {
  assert.equal(paneLayout(1440), 'wide');
  assert.equal(paneLayout(1050), 'wide');
  assert.equal(paneLayout(1049), 'docked');
  assert.equal(paneLayout(960), 'docked');
  assert.equal(paneLayout(700), 'docked');
  assert.equal(paneLayout(699), 'cover');
});

test('a wide window opens both panes, each on its own', () => {
  assert.deepEqual(openPanes(INITIAL_PANES, 'wide', 'motif'), { parameters: true, inspection: true });
  const closed = withPane(INITIAL_PANES, 'wide', 'motif', 'parameters', false);
  assert.deepEqual(openPanes(closed, 'wide', 'cutting'), { parameters: false, inspection: true });
});

test('a narrower window never opens two panes, and each step finds its own again', () => {
  assert.deepEqual(openPanes(INITIAL_PANES, 'docked', 'motif'), { parameters: true, inspection: false });
  assert.deepEqual(openPanes(INITIAL_PANES, 'docked', 'cutting'), { parameters: false, inspection: true });
  assert.deepEqual(openPanes(INITIAL_PANES, 'docked', 'results'), { parameters: false, inspection: true });
  const settings = withPane(INITIAL_PANES, 'docked', 'cutting', 'parameters', true);
  assert.deepEqual(openPanes(settings, 'docked', 'cutting'), { parameters: true, inspection: false });
  const both = withPane(settings, 'docked', 'motif', 'inspection', true);
  assert.deepEqual(openPanes(both, 'docked', 'motif'), { parameters: false, inspection: true });
  assert.deepEqual(openPanes(both, 'docked', 'cutting'), { parameters: true, inspection: false });
  const none = withPane(both, 'docked', 'motif', 'inspection', false);
  assert.deepEqual(openPanes(none, 'docked', 'motif'), { parameters: false, inspection: false });
  // Closing a pane that is not the open one changes nothing.
  assert.equal(withPane(both, 'docked', 'motif', 'parameters', false), both);
});

test('where a pane would hide the plate, the plate comes first', () => {
  assert.deepEqual(openPanes(INITIAL_PANES, 'cover', 'cutting'), { parameters: false, inspection: false });
  const beside = withPane(INITIAL_PANES, 'docked', 'cutting', 'parameters', true);
  assert.deepEqual(openPanes(beside, 'cover', 'cutting'), { parameters: false, inspection: false });
});

test('a pane belongs to the project step, or to the optional study', () => {
  assert.equal(paneContext('geometry', 'cutting'), 'cutting');
  assert.equal(paneContext('results', 'cutting'), 'results');
});

test('the point at the centre of the plate stays there when a pane opens or the drawing comes back', () => {
  const wide = { width: 240, height: 480 },
    small = { width: 150, height: 300 };
  const point = { x: 620, y: 1330 };
  const seen = (size, viewport) =>
    screenToPanel(
      size.width / 2,
      size.height / 2,
      { left: 0, top: 0, ...size, panelWidthMm: 900, panelHeightMm: 1800, ...viewport },
      1,
    );
  const viewport = centreOn(point, 900, 1800, wide.width, wide.height, 2.5);
  for (const next of [resizeDrawing(viewport, wide, small), restoreDrawing(keepDrawing(viewport, wide, null), small)]) {
    assert.equal(next.zoom, 2.5);
    const centre = seen(small, next);
    assert.ok(Math.abs(centre.x - point.x) < 1e-6 && Math.abs(centre.y - point.y) < 1e-6, JSON.stringify(centre));
  }
});
