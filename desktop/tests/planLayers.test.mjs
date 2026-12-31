import './sourceLoader.mjs';
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { bridgeContours } from '../src/bridgeSnap.ts';
import { screenToPanel, viewedFrame } from '../src/panelCoordinates.ts';
import {
  DEFAULT_LAYERS,
  changePlaces,
  drawableZones,
  findingSummary,
  localWidth,
  loupeSpan,
  measuredChord,
  metalPath,
  readLayers,
} from '../src/planLayers.ts';

const plan = JSON.parse(readFileSync(new URL('planLayers.fixture.json', import.meta.url), 'utf8'));
const finding = (code) => plan.panel.findings.find((row) => row.code === code);

test('stored layers keep the known choices and ignore the rest', () => {
  assert.deepEqual(readLayers(null), DEFAULT_LAYERS);
  assert.deepEqual(readLayers('not json'), DEFAULT_LAYERS);
  assert.deepEqual(readLayers('null'), DEFAULT_LAYERS);
  const read = readLayers('{"mono":true,"risk":"no","other":true}');
  assert.equal(read.mono, true);
  assert.equal(read.risk, DEFAULT_LAYERS.risk);
  assert.equal('other' in read, false);
});
test('a measured width is shown, an undetermined one is to be measured and a mean never replaces it', () => {
  assert.deepEqual(localWidth(finding('CLOSE_CUTS')), {
    across: 'metal',
    widthMm: 5,
    meanMm: null,
    minimumMm: 8,
    provisional: true,
  });
  const tongue = localWidth(finding('THIN_METAL'));
  assert.equal(tongue.widthMm, null);
  assert.ok(tongue.meanMm > 4.9 && tongue.meanMm < 5);
  assert.equal(findingSummary(finding('THIN_METAL'), 3), 'Observation 4 : Métal fin · À mesurer');
  assert.match(findingSummary(finding('CLOSE_CUTS'), 1), / · 5 mm$/);
  assert.equal(localWidth(finding('DISCONNECTED_METAL')).widthMm, null);
  assert.equal(localWidth(finding('SMALL_CUTOUT')).across, 'opening');
  assert.equal(localWidth({ code: 'OPEN_AREA', evidence: { threshold_mm: 3 } }), null);
  assert.equal(localWidth({ code: 'THIN_METAL', evidence: { measured_width_mm: 0 } }).widthMm, null);
  assert.equal(localWidth({ code: 'THIN_METAL', evidence: { rule_status: 'confirmed' } }).provisional, false);
});
test('arrows are drawn only between two edges that the drawing confirms', () => {
  const rings = bridgeContours(plan.panel.preview_svg);
  const [x, y] = finding('CLOSE_CUTS').position_mm;
  const chord = measuredChord({ x, y }, 5, rings);
  assert.deepEqual(chord.map((point) => point.x).sort(), [200, 205]);
  assert.ok(chord.every((point) => Math.abs(point.y - y) < 1e-9));
  // The same place with another width, then a place beside the neck.
  assert.equal(measuredChord({ x, y }, 7, rings), null);
  assert.equal(measuredChord({ x: x + 1, y }, 5, rings), null);
  assert.equal(measuredChord({ x, y }, 5, []), null);
});
test('the magnifier shows the measured place with its surroundings, within the panel', () => {
  assert.equal(loupeSpan(localWidth(finding('CLOSE_CUTS')), 600), 40);
  assert.equal(loupeSpan(null, 600), 24);
  assert.equal(loupeSpan(localWidth(finding('CLOSE_CUTS')), 30), 30);
});
test('added and removed metal are read from the difference drawings, larger pieces first', () => {
  assert.ok(metalPath(plan.differences.added_svg).startsWith('M '));
  assert.equal(metalPath(undefined), '');
  assert.deepEqual(changePlaces(plan.differences.removed_svg), [{ x: 130, y: 780 }]);
  const added = changePlaces(plan.differences.added_svg);
  assert.equal(added.length, 2);
  assert.ok(added.every(({ x, y }) => y === 120 && x > 195 && x < 211));
  assert.equal(changePlaces(plan.differences.added_svg, 1).length, 1);
});
test('only complete zones are drawn', () => {
  assert.deepEqual(
    drawableZones([
      [0, 0, 5, 5],
      [0, 0, 0, 5],
      [0, 0, NaN, 5],
      [1, 2, 3],
    ]),
    [[0, 0, 5, 5]],
  );
  assert.deepEqual(drawableZones(null), []);
});
test('a point of the zoomed panel outside its resting plate is found where it is drawn', () => {
  const frame = { left: 100, top: 50, width: 200, height: 400, panelWidthMm: 100, panelHeightMm: 200 };
  const view = { zoom: 3, panX: 40, panY: -30 };
  const inside = [180, 200];
  const cut = screenToPanel(...inside, { ...frame, ...view }, 1),
    open = screenToPanel(...inside, viewedFrame({ ...frame, ...view }), 1);
  assert.ok(Math.abs(cut.x - open.x) < 1e-9 && Math.abs(cut.y - open.y) < 1e-9);
  const beyond = [20, 200];
  assert.equal(screenToPanel(...beyond, { ...frame, ...view }, 1), null);
  assert.ok(Math.abs(screenToPanel(...beyond, viewedFrame({ ...frame, ...view }), 1).x - 40 / 3) < 1e-9);
  assert.equal(screenToPanel(-1000, 200, viewedFrame({ ...frame, ...view }), 1), null);
});
