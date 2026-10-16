import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
import { WorkerContractError } from '../src/services/workerErrors.ts';
import {
  adaptDimensions,
  changeFramingMode,
  fillPlacement,
  fitPlacement,
  frameLayout,
  framingInput,
  initialFraming,
  initialPlacement,
  moveFraming,
  placeAt,
  resizePlacement,
} from '../src/importFraming.ts';

const python =
  process.env.ACIER_CORTEN_BASE_PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python', import.meta.url));
const data = JSON.parse(
  execFileSync(python, ['-I', fileURLToPath(new URL('./importFraming.fixture.py', import.meta.url))], {
    encoding: 'utf8',
    maxBuffer: 5 * 1024 * 1024,
  }),
);
test('all real framing requests and snapshots survive Effect without loss of identity or transform', async () => {
  assert.equal(data.records.length, 19);
  for (const { request, response } of data.records) {
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(response, request.operation)), response);
  }
  assert.deepEqual(
    data.records
      .filter((r) => r.request.operation === 'analyze')
      .map((r) => r.response.source_import.contract.framing.options.mode),
    ['crop', 'pad', 'adapt', 'crop', 'pad', 'adapt', 'place', 'place'],
  );
});
test('stale mappings, changed sources, bounds, void semantics and incomplete framing cannot be accepted', async () => {
  const snapshot = data.records.find((r) => r.request.operation === 'analyze').response;
  for (const change of [
    (s) => {
      s.source_import.contract.framing.source_sha256 = '0'.repeat(64);
    },
    (s) => {
      s.source_import.contract.framing.options.position_y = 0;
    },
    (s) => {
      s.source_import.contract.framing.visible_input_box[1] += 1;
    },
    (s) => {
      s.source_import.contract.framing.source_bounds_mm[2] += 1;
    },
    (s) => {
      s.source_import.contract.framing.margin_fill = 'metal';
    },
    (s) => {
      s.source_import.contract.framing.clipped = false;
    },
    (s) => {
      s.source_import.contract.physical_mapping.matrix[0] *= 2;
    },
    (s) => {
      s.source_import.contract.framing.options.zoom = 11;
    },
    (s) => {
      s.project.import_framing.options.position_y = 0;
    },
    (s) => {
      delete s.source_import.contract.framing;
    },
    (s) => {
      s.source_import.contract.preprocessing[2].mm_per_pixel_y *= 2;
    },
  ]) {
    const altered = structuredClone(snapshot);
    change(altered);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(altered, 'open_project')), WorkerContractError);
  }
});
test('illegal options and foreign physical changes stop before IPC', async () => {
  const original = data.records.find((r) => r.request.operation === 'set_import_framing').request;
  for (const change of [
    (r) => {
      r.options.mode = 'stretch';
    },
    (r) => {
      r.options.zoom = NaN;
    },
    (r) => {
      r.options.position_x = 1.1;
    },
    (r) => {
      r.dimensions.panels = 4;
    },
    (r) => {
      r.dimensions.thickness_mm = 10;
    },
    (r) => {
      delete r.expected_updated_utc;
    },
  ]) {
    const request = structuredClone(original);
    change(request);
    await assert.rejects(Effect.runPromise(decodeWorkerPayload(request)), WorkerContractError);
  }
});
test('visual coordinates match real worker mappings for every mode and orientation', () => {
  for (const row of data.records.filter((r) => r.request.operation === 'analyze')) {
    const c = row.response.source_import.contract,
      p = c.physical,
      f = c.framing;
    const dimensions = {
      panel_width_mm: p.panel_width_mm,
      panel_height_mm: p.height_mm,
      panels: p.panels,
      gap_mm: p.gap_mm,
    };
    const [vx, vy] = c.input_metadata.viewport ?? [0, 0];
    const layout = frameLayout(c.input_metadata.width, c.input_metadata.height, dimensions, f.options);
    const expected = [layout.scale, 0, 0, layout.scale, layout.x - vx * layout.scale, layout.y - vy * layout.scale];
    expected.forEach((v, i) => assert.ok(Math.abs(v - c.physical_mapping.matrix[i]) < 1e-9, `${i}`));
    assert.deepEqual(layout.visible, f.visible_input_box);
    assert.equal(layout.clipped, f.clipped);
  }
});
test('gesture deltas preserve physical scale, clamp at the image boundary and ignore an immovable axis', () => {
  const options = initialFraming(),
    dimensions = { panel_width_mm: 100, panel_height_mm: 100, panels: 1, gap_mm: 0 };
  const layout = frameLayout(80, 40, dimensions, options);
  assert.equal(layout.x, -50);
  assert.deepEqual(moveFraming(options, 10, 10, layout), { ...options, position_x: 0.4 });
  assert.equal(moveFraming(options, 10000, 0, layout).position_x, 0);
  const adapted = adaptDimensions(80, 40, dimensions);
  assert.equal(adapted.panel_height_mm, 50);
  const adapt = changeFramingMode(options, 'adapt');
  assert.deepEqual(moveFraming(adapt, 10, 10, frameLayout(80, 40, adapted, adapt)), adapt);
  assert.equal(frameLayout(80, 40, { ...dimensions, panel_width_mm: NaN }, options), null);
  assert.equal(frameLayout(80, 40, dimensions, { ...options, position_x: NaN }), null);
});
test('a placed SVG keeps its proportions, follows the pointer in mm and can be fitted, filled or sized', () => {
  const dimensions = { panel_width_mm: 900, panel_height_mm: 1800, panels: 1, gap_mm: 0 };
  const placed = { ...initialPlacement(), zoom: 0.5 };
  const layout = frameLayout(256, 128, dimensions, placed);
  assert.equal(layout.imageWidth, 450);
  assert.equal(layout.imageHeight, 225);
  assert.deepEqual([layout.x, layout.y], [225, 787.5]);
  const moved = moveFraming(placed, 90, -180, layout);
  assert.deepEqual([moved.position_x, moved.position_y], [0.6, 0.4]);
  assert.equal(moveFraming(placed, 5000, 0, layout).position_x, 1);
  assert.equal(frameLayout(256, 128, dimensions, resizePlacement(placed, 300, layout)).imageWidth, 300);
  assert.equal(frameLayout(256, 128, dimensions, fitPlacement(placed)).imageWidth, 900);
  const filled = frameLayout(256, 128, dimensions, fillPlacement(placed, 256, 128, dimensions));
  assert.equal(filled.imageHeight, 1800);
  assert.equal(filled.clipped, true);
  const corner = frameLayout(256, 128, dimensions, placeAt(placed, 10, 20, layout));
  assert.ok(Math.abs(corner.x - 10) < 1e-9 && Math.abs(corner.y - 20) < 1e-9);
  assert.equal(frameLayout(256, 128, dimensions, { ...placed, zoom: 0.01 }), null);
  assert.equal(frameLayout(256, 128, dimensions, { ...placed, motif: 'hole' }), null);
});
test('only a readable image or SVG with a preview can be placed', () => {
  const project = { raster: { invert: true } };
  const svg = { status: 'known', format: 'svg', width: 256, height: 128, viewport: [10, 10, 256, 128] };
  assert.deepEqual(framingInput({ input_metadata: svg, original_image: 'data:x', project }), {
    width: 256,
    height: 128,
    image: 'data:x',
    invert: false,
    kind: 'svg',
  });
  assert.equal(framingInput({ input_metadata: svg, project }), null);
  assert.equal(framingInput({ input_metadata: { ...svg, status: 'unreadable' }, original_image: 'data:x', project }), null);
  assert.equal(
    framingInput({ input_metadata: { status: 'known', format: 'dxf' }, original_image: 'data:x', project }),
    null,
  );
  const raster = { status: 'known', format: 'raster', width: 80, height: 40 };
  assert.equal(framingInput({ input_metadata: raster, original_image: 'data:x', project }).invert, true);
});
