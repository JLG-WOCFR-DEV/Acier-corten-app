import assert from 'node:assert/strict';
import test from 'node:test';
import { centreOn, zoomDrawing, measuredDistance, nearestFinding } from '../src/drawingTools.ts';
import { screenToPanel } from '../src/panelCoordinates.ts';
test('zoom preserves the drawing point under a panned viewport centre including clamped limits', () => {
  const frame = { left: 10, top: 20, width: 400, height: 600, panelWidthMm: 200, panelHeightMm: 300 };
  for (const initial of [
    { zoom: 1, panX: 40, panY: -60 },
    { zoom: 5.9, panX: 50, panY: 20 },
  ]) {
    const before = screenToPanel(210, 320, { ...frame, ...initial }, 2);
    const after = screenToPanel(210, 320, { ...frame, ...zoomDrawing(initial, 1.25) }, 2);
    assert.ok(Math.abs(before.x - after.x) < 1e-10 && Math.abs(before.y - after.y) < 1e-10);
    assert.equal(after.panel, 2);
  }
});
test('measurement stays in millimetres through non-square display, zoom and pan', () => {
  const frame = {
    left: 10,
    top: 20,
    width: 400,
    height: 600,
    panelWidthMm: 200,
    panelHeightMm: 300,
    zoom: 2,
    panX: 30,
    panY: -10,
  };
  const a = screenToPanel(240, 310, frame, 1),
    b = screenToPanel(252, 326, frame, 1);
  assert.equal(measuredDistance(a, b), 5);
});
test('selection retains the real report finding and ignores global, invalid and distant observations', () => {
  const selected = { position_mm: [20, 80], code: 'LOCAL' };
  const findings = [{ code: 'GLOBAL' }, { position_mm: [NaN, 0] }, { position_mm: [90, 80] }, selected];
  assert.equal(nearestFinding(findings, { x: 21, y: 81 }, 100, 300), selected);
  assert.equal(nearestFinding(findings, { x: 50, y: 50 }, 100, 300), null);
});
test('locating a finding brings its point to the viewport centre at the requested zoom', () => {
  const frame = { left: 10, top: 20, width: 400, height: 600, panelWidthMm: 200, panelHeightMm: 300 };
  for (const point of [
    { x: 20, y: 270 },
    { x: 100, y: 150 },
    { x: 195, y: 4 },
  ]) {
    const viewport = centreOn(point, 200, 300, 400, 600, 2.5);
    assert.equal(viewport.zoom, 2.5);
    const centre = screenToPanel(210, 320, { ...frame, ...viewport }, 1);
    assert.ok(Math.abs(centre.x - point.x) < 1e-9 && Math.abs(centre.y - point.y) < 1e-9);
  }
});
