import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {
  canvasSize,
  compositionWidth,
  darkIsOpaque,
  motifKey,
  overviewMotif,
  overviewCamera,
  panelOffsets,
  shadowCamera,
  shownThickness,
  summary,
  validPlates,
} from '../src/platesPreview.ts';

const config = { panels: 3, panel_width_mm: 900, panel_height_mm: 1800, gap_mm: 30, thickness_mm: 3 };
const image = (svg) => 'data:' + svg;

test('overview framing fills the viewport and keeps every cut plate in view after resizing', () => {
  for (const panels of [1, 3]) {
    for (const aspect of [0.3, 0.6, 1, 2.5]) {
      for (const view of ['front', 'perspective']) {
        const plate = { ...config, panels };
        const pose = overviewCamera(plate, aspect, view);
        const camera = new THREE.PerspectiveCamera(35, aspect, pose.near, pose.far);
        camera.position.fromArray(pose.position);
        camera.lookAt(...pose.target);
        camera.updateMatrixWorld();
        const w = compositionWidth(plate) / 1000;
        const h = plate.panel_height_mm / 1000;
        const t = plate.thickness_mm / 1000;
        const points = [-w / 2, w / 2].flatMap((x) =>
          [0, h].flatMap((y) => [-t / 2, t / 2].map((z) => new THREE.Vector3(x, y, z).project(camera))),
        );
        assert.ok(points.every((p) => Math.abs(p.x) < 0.94 && Math.abs(p.y) < 0.94 && Math.abs(p.z) < 1));
        const spanX = Math.max(...points.map((p) => p.x)) - Math.min(...points.map((p) => p.x));
        const spanY = Math.max(...points.map((p) => p.y)) - Math.min(...points.map((p) => p.y));
        assert.ok(Math.max(spanX, spanY) > 1.5, `preview too small: ${panels} plates, aspect ${aspect}, ${view}`);
        // Neither preset can open on the thin edge of the plate.
        assert.ok(pose.position[2] > Math.abs(pose.position[0]) * 2);
      }
    }
  }
});

test('plates are laid out side by side with their gaps and a readable summary', () => {
  assert.equal(compositionWidth(config), 2760);
  assert.deepEqual(panelOffsets(config), [0, 930, 1860]);
  assert.deepEqual(canvasSize(2760, 1800), { width: 1024, height: 668 });
  const n = (v) => v.toLocaleString('fr-FR');
  assert.equal(summary(config), `3 plaques 900 × ${n(1800)} mm · ép. 3 mm · écart 30 mm · ensemble ${n(2760)} mm`);
  assert.equal(validPlates({ ...config, panels: 4 }), false);
  assert.equal(validPlates({ ...config, thickness_mm: 0 }), false);
});
test('sheets thinner than 1 mm are drawn at 1 mm and the summary says so', () => {
  const thin = { ...config, panels: 1, thickness_mm: 0.8 };
  assert.equal(shownThickness(thin), 1);
  assert.equal(shownThickness(config), 3);
  assert.match(summary(thin), /ép\. 0,8 mm \(affichée à 1 mm minimum\)/);
  assert.doesNotMatch(summary(config), /minimum/);
});
test('the shadow box covers every plate corner seen from the sun and reaches the ground behind', () => {
  for (const plate of [config, { ...config, panels: 1, panel_width_mm: 400, panel_height_mm: 2400 }]) {
    const box = shadowCamera(plate);
    const w = compositionWidth(plate) / 1000,
      h = plate.panel_height_mm / 1000;
    // Corners relative to the box centre (0, h/2, 0): their distance bounds any projection.
    for (const x of [-w / 2, w / 2])
      for (const y of [-h / 2, h / 2]) assert.ok(Math.hypot(x, y) < box.half, `corner outside: ${plate.panels}`);
    // The sun stands 4 up for 5 forward: the top's shadow lies h / sin(elevation) behind it.
    const elevation = 4 / Math.hypot(2, 4, 5);
    assert.ok(box.distance + Math.hypot(w, h) / 2 + h / elevation < box.far);
  }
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
