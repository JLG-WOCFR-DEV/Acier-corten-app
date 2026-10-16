import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  canvasSize,
  compositionWidth,
  darkIsOpaque,
  motifKey,
  overviewMotif,
  panelOffsets,
  summary,
  validPlates,
} from '../src/platesPreview.ts';

const config = { panels: 3, panel_width_mm: 900, panel_height_mm: 1800, gap_mm: 30, thickness_mm: 3 };
const image = (svg) => 'data:' + svg;

test('plates are laid out side by side with their gaps and a readable summary', () => {
  assert.equal(compositionWidth(config), 2760);
  assert.deepEqual(panelOffsets(config), [0, 930, 1860]);
  assert.deepEqual(canvasSize(2760, 1800), { width: 1024, height: 668 });
  const n = (v) => v.toLocaleString('fr-FR');
  assert.equal(summary(config), `3 plaques 900 × ${n(1800)} mm · ép. 3 mm · écart 30 mm · ensemble ${n(2760)} mm`);
  assert.equal(validPlates({ ...config, panels: 4 }), false);
  assert.equal(validPlates({ ...config, thickness_mm: 0 }), false);
});
test('dark drawing areas are metal unless the motif is cut out of the plate', () => {
  const base = { kind: 'composition', href: 'x', x: 0, y: 0, width: 1, height: 1 };
  assert.equal(darkIsOpaque({ ...base, motif: 'metal' }), true);
  assert.equal(darkIsOpaque({ ...base, motif: 'cut' }), false);
  assert.equal(darkIsOpaque({ ...base, motif: 'cut', invert: true }), true);
  assert.equal(darkIsOpaque({ kind: 'panels', hrefs: [] }), true);
});
test('the overview prefers current analysed panels, then the saved placement, then the whole source', () => {
  const settings = { panels: 3, panel_width_mm: 900, panel_height_mm: 1800, gap_mm: 30 };
  const panels = [3, 1, 2].map((index) => ({ index, preview_svg: `<svg>${index}</svg>` }));
  const analysed = { project: { settings, dirty: false, raster: { invert: false } }, panels };
  assert.deepEqual(overviewMotif(config, analysed, null, image), {
    kind: 'panels',
    hrefs: ['data:<svg>1</svg>', 'data:<svg>2</svg>', 'data:<svg>3</svg>'],
  });
  const source = {
    project: { settings, dirty: true, raster: { invert: false } },
    panels,
    input_metadata: { status: 'known', format: 'svg', viewport: [0, 0, 100, 100] },
    original_image: 'data:logo',
  };
  const placed = overviewMotif(
    config,
    source,
    { mode: 'place', position_x: 0.5, position_y: 0.5, zoom: 0.5, margin: 0, motif: 'cut' },
    image,
  );
  assert.deepEqual(placed, {
    kind: 'composition',
    href: 'data:logo',
    x: 930,
    y: 450,
    width: 900,
    height: 900,
    motif: 'cut',
    invert: false,
  });
  assert.equal(overviewMotif({ ...config, panel_width_mm: 950 }, analysed, null, image), null);
  assert.equal(overviewMotif({ ...config, panel_width_mm: 950 }, analysed, null, image, 'thumb').href, 'thumb');
  assert.equal(overviewMotif({ ...config, panels: 0 }, analysed, null, image), null);
});
test('a motif identity does not depend on serialising its whole drawing', () => {
  const a = { kind: 'panels', hrefs: ['data:' + 'a'.repeat(500000)] };
  assert.equal(motifKey(a), motifKey(structuredClone(a)));
  assert.notEqual(motifKey(a), motifKey({ kind: 'panels', hrefs: ['data:' + 'a'.repeat(499999) + 'b'] }));
  assert.ok(motifKey(a).length < 300);
  assert.equal(motifKey(null), '');
});
