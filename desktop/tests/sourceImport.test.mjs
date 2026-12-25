import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { decodeWorkerResponse } from '../src/services/workerContracts.ts';
import { WorkerContractError } from '../src/services/workerErrors.ts';

const python =
  process.env.ACIER_CORTEN_BASE_PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python', import.meta.url));
const records = JSON.parse(
  execFileSync(python, ['-I', fileURLToPath(new URL('./sourceImport.fixture.py', import.meta.url))], {
    encoding: 'utf8',
  }),
);
test('real SVG, oriented raster and DXF responses preserve the complete source contract through Effect', async () => {
  for (const record of records)
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(record.response, record.operation)), record.response);
  const current = records.filter((r) => r.operation === 'analyze');
  assert.deepEqual(
    current.map((r) => r.response.source_import.contract.input_metadata.format),
    ['svg', 'raster', 'dxf'],
  );
  assert.deepEqual(
    current.map((r) => r.response.source_import.contract.physical_mapping.mm_per_unit),
    [2, 5, 1],
  );
  assert.ok(
    records.filter((r) => r.operation === 'configure').every((r) => r.response.source_import.state === 'stale'),
  );
  const unreadable = records.at(-1).response;
  assert.equal(unreadable.project.import_origin.metadata.status, 'unreadable');
  assert.equal(unreadable.project.import_origin.metadata.width, null);
  assert.equal('original_image' in unreadable, false);
});
test('inconsistent scale, inverse, metadata, gaps, revisions and source identity are rejected', async () => {
  const snapshot = records.find((r) => r.operation === 'analyze').response;
  const changes = [
    (s) => {
      s.source_import.contract.physical_mapping.matrix[3] *= 1.001;
    },
    (s) => {
      s.source_import.contract.physical_mapping.inverse[4] += 1;
    },
    (s) => {
      s.source_import.contract.physical_mapping.mm_per_unit = 3;
    },
    (s) => {
      s.source_import.contract.input_metadata.viewport[2] += 1;
    },
    (s) => {
      s.source_import.contract.physical.gap_mm = NaN;
    },
    (s) => {
      s.source_import.contract.panel_windows[0].bounds_mm[2] += 1;
    },
    (s) => {
      s.source_import.contract.provenance.kind = 'connected_ai';
    },
    (s) => {
      s.source_import.contract.original.sha256 = '0'.repeat(64);
    },
    (s) => {
      s.source_import.contract.candidate.scope = 'project';
    },
    (s) => {
      delete s.source_import.contract.normalized.bytes;
    },
    (s) => {
      s.source_import.revision_id = 'different-revision';
    },
    (s) => {
      s.project.source.sha256 = '0'.repeat(64);
    },
    (s) => {
      s.project.settings.panel_width_mm = 101;
    },
    (s) => {
      s.project.dirty = true;
    },
  ];
  for (const change of changes) {
    const altered = structuredClone(snapshot);
    change(altered);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(altered, 'open_project')), WorkerContractError);
  }
});

test('raster normalization and physical conversion cannot disagree with the frozen pixel dimensions', async () => {
  const snapshot = records.find(
    (r) => r.operation === 'analyze' && r.response.source_import.contract.input_metadata.format === 'raster',
  ).response;
  for (const change of [
    (s) => {
      s.source_import.contract.normalized.width_px += 1;
    },
    (s) => {
      s.source_import.contract.preprocessing[0].inverse[4] += 1;
    },
    (s) => {
      s.source_import.contract.preprocessing[0].orientation_applied = 9;
    },
    (s) => {
      s.source_import.contract.preprocessing[2].mm_per_pixel_y *= 2;
    },
    (s) => {
      s.source_import.contract.preprocessing[1].reversible_pixels = true;
    },
    (s) => {
      s.source_import.contract.input_metadata.format = 'unsupported';
    },
  ]) {
    const altered = structuredClone(snapshot);
    change(altered);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(altered, 'open_project')), WorkerContractError);
  }
});

test('new raster receipts require pinned parameters, bounded resources, source identity and verified contours', async () => {
  const snapshot = records.find(
    (r) => r.operation === 'analyze' && r.response.source_import.contract.input_metadata.format === 'raster',
  ).response;
  const conversion = snapshot.source_import.contract.preprocessing[2];
  assert.equal(conversion.version, '0.6.15');
  assert.equal(conversion.kind, 'RasterVectorization');
  assert.equal(conversion.normalization.passed, true);
  const changes = [
    (c) => {
      delete c.normalization;
    },
    (c) => {
      c.version = '0.6.16';
    },
    (c) => {
      c.kind = 'Unverified';
    },
    (c) => {
      c.schema_version = 2;
    },
    (c) => {
      c.parameters.filter_speckle = 4;
    },
    (c) => {
      c.parameters.length_threshold = NaN;
    },
    (c) => {
      c.limits.timeout_seconds = 91;
    },
    (c) => {
      c.limits.max_pixels = 1;
    },
    (c) => {
      c.limits.max_dimension = 8193;
    },
    (c) => {
      c.limits.max_input_bytes = 1;
    },
    (c) => {
      c.limits.max_output_bytes = 1;
    },
    (c) => {
      c.source_sha256 = '0'.repeat(64);
    },
    (c) => {
      c.orientation = 1;
    },
    (c) => {
      c.normalization.passed = false;
    },
    (c) => {
      c.normalization.reader = 'unverified';
    },
    (c) => {
      c.normalization.boundary_deviation_px = 1;
    },
    (c) => {
      c.normalization.area_difference_px2 = -1;
    },
    (c) => {
      c.normalization.holes = 1.5;
    },
    (c) => {
      c.normalization.centering.max_shift_px = 9;
    },
    (c) => {
      c.artifacts.mask.bytes = 0;
    },
    (c) => {
      c.artifacts.raw_svg.path = '../other.svg';
    },
    (c) => {
      c.artifacts.svg.sha256 = 'unverified';
    },
  ];
  for (const change of changes) {
    const altered = structuredClone(snapshot);
    change(altered.source_import.contract.preprocessing[2]);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(altered, 'open_project')), WorkerContractError);
  }
  // Traced before the contours were centred: still readable.
  const uncentred = structuredClone(snapshot);
  delete uncentred.source_import.contract.preprocessing[2].normalization.centering;
  assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(uncentred, 'open_project')), uncentred);
  const legacy = structuredClone(snapshot);
  for (const key of ['schema_version', 'kind', 'parameters', 'limits', 'source_sha256', 'normalization', 'artifacts'])
    delete legacy.source_import.contract.preprocessing[2][key];
  assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(legacy, 'open_project')), legacy);
});
