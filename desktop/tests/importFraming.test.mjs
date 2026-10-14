import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
import { WorkerContractError } from '../src/services/workerErrors.ts';
import { adaptDimensions, changeFramingMode, frameLayout, initialFraming, moveFraming } from '../src/importFraming.ts';

const python =
  process.env.ACIER_CORTEN_BASE_PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python', import.meta.url));
const data = JSON.parse(
  execFileSync(python, ['-I', fileURLToPath(new URL('./importFraming.fixture.py', import.meta.url))], {
    encoding: 'utf8',
    maxBuffer: 5 * 1024 * 1024,
  }),
);
test('all real framing requests and snapshots survive Effect without loss of identity or transform', async () => {
  assert.equal(data.records.length, 14);
  for (const { request, response } of data.records) {
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(response, request.operation)), response);
  }
  assert.deepEqual(
    data.records
      .filter((r) => r.request.operation === 'analyze')
      .map((r) => r.response.source_import.contract.framing.options.mode),
    ['crop', 'pad', 'adapt', 'crop', 'pad', 'adapt'],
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
    const layout = frameLayout(c.input_metadata.width, c.input_metadata.height, dimensions, f.options);
    assert.deepEqual([layout.scale, 0, 0, layout.scale, layout.x, layout.y], c.physical_mapping.matrix);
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
