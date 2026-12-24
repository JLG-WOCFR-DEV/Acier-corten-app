import assert from 'node:assert/strict';
import test from 'node:test';
import { asked, consequences, edgesText, frameText, sameRequest, targetProblem } from '../src/formatAdaptation.ts';
import { formatPreview, hole } from './formatFixture.mjs';

test('a fixed element says the edge it is tied to, and only what changes', () => {
  const centred = {
    ...hole,
    y: 'center',
    edges_before_mm: { left: 20, top: 900, right: 868, bottom: 888 },
    edges_after_mm: { left: 20, top: 914.4, right: 882.4, bottom: 902.4 },
  };
  assert.equal(edgesText(centred), 'gauche 20 mm · haut 900 → 914,4 mm');
  assert.deepEqual(Object.keys(asked(centred)), ['panel', 'kind', 'rect_mm', 'x', 'y', 'position_mm']);
});

test('an even frame is said once', () => {
  assert.equal(frameText({ left: 60, top: 60, right: 60, bottom: 60 }), '60 mm partout');
  assert.match(frameText({ left: 60, top: 80, right: 60, bottom: 60 }), /haut 80/);
  assert.equal(frameText(null), 'plaque pleine');
});

test('lost bars, cut openings and a refused drawing are said', () => {
  const [panel] = formatPreview({ width_mm: 800, height_mm: 1800, mode: 'crop' }).panels;
  const drawing = { ...panel.drawing, merged_openings: 3, dropped_openings: 1, cut_openings: 2, scale: 1.02 };
  const lines = consequences({ ...panel, drawing, after: { ...panel.after, geometry_status: 'rejected' } });
  assert.equal(lines.length, 5);
  assert.match(lines[0], /pas découpable/);
  assert.match(lines[1], /3 ajours se rejoignent/);
  assert.match(lines[4], /2 %/);
  assert.deepEqual(consequences({ ...panel, after: null, drawing: null }), []);
});

test('the target must be another readable format', () => {
  assert.match(targetProblem(900, 1800, [900, 1800]), /différent/);
  assert.match(targetProblem(Number.NaN, 1800, [900, 1800]), /entre 50/);
  assert.equal(targetProblem(914.4, 1828.8, [900, 1800]), '');
  assert.ok(!sameRequest(null, { width_mm: 1, height_mm: 1, mode: 'crop' }));
});
