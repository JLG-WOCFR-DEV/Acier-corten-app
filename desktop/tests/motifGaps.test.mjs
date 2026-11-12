import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
import { frameLayout } from '../src/importFraming.ts';
import { estimateGaps, neededReach, summarizeGaps } from '../src/motifGaps.ts';

const python =
  process.env.ACIER_CORTEN_BASE_PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python', import.meta.url));
const data = JSON.parse(
  execFileSync(python, ['-I', fileURLToPath(new URL('./motifGaps.fixture.py', import.meta.url))], {
    encoding: 'utf8',
    maxBuffer: 5 * 1024 * 1024,
  }),
);
const tables = data.records.filter((r) => r.request.operation === 'motif_gaps');
const close = (actual, expected, label) =>
  assert.ok(Math.abs(actual - expected) <= 1e-9 * Math.max(1, Math.abs(expected)), `${label}: ${actual} ≠ ${expected}`);
const title = (c) => `${c.motif} ${c.options.mode} ×${c.options.zoom} ${c.dimensions.panels}p`;

test('real motif_gaps requests and responses survive Effect unchanged, for a vector source and for an image', async () => {
  assert.deepEqual(
    tables.map((r) => r.response.status),
    ['available', 'available', 'available', 'available', 'unavailable'],
  );
  for (const { request, response } of tables) {
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(response, request.operation)), response);
  }
  const { request, response } = tables[0];
  for (const broken of [{ ...request, reach: 0 }, { ...request, motif: 'outline' }, { ...request, reach: undefined }])
    await assert.rejects(Effect.runPromise(decodeWorkerPayload(broken)));
  for (const broken of [
    { ...response, reach: -1 },
    { ...response, kind: 'Other' },
    { ...response, pairs: { ...response.pairs, gap: [-1] } },
    { ...response, status: 'unavailable' },
  ])
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(broken, 'motif_gaps')));
});

test('the placement the dialog computes is the one the worker applies', () => {
  for (const c of data.cases) {
    const layout = frameLayout(c.source[0], c.source[1], c.dimensions, c.options);
    assert.ok(layout, title(c));
    for (const key of ['scale', 'x', 'y']) close(layout[key], c.placement[key], `${title(c)} ${key}`);
  }
});

test('the estimate of every framing equals the Python reference: counts, pairs, gaps, positions', () => {
  assert.equal(data.cases.length, 32);
  const seen = { clipped: 0, outside: 0, panels: new Set(), uncovered: 0, border: 0, outline: 0 };
  for (const c of data.cases) {
    const table = data.records[c.table].response;
    const layout = frameLayout(c.source[0], c.source[1], c.dimensions, c.options);
    const got = estimateGaps(table, layout, c.dimensions, c.thresholds),
      want = c.expected,
      name = title(c);
    for (const key of ['inside', 'clipped', 'outside', 'covered']) assert.equal(got[key], want[key], `${name} ${key}`);
    for (const list of ['between', 'border', 'small']) {
      assert.equal(got[list].length, want[list].length, `${name} ${list}`);
      got[list].forEach((row, k) => {
        const other = want[list][k];
        assert.deepEqual(row.cutouts ?? row.cutout, other.cutouts ?? other.cutout, `${name} ${list} ${k}`);
        assert.equal(row.panel, other.panel, `${name} ${list} ${k} panel`);
        close(row.gap_mm ?? row.width_mm, other.gap_mm ?? other.width_mm, `${name} ${list} ${k}`);
        if (other.position_mm)
          other.position_mm.forEach((v, axis) => close(row.position_mm[axis], v, `${name} ${list} ${k} position`));
      });
    }
    seen.clipped += got.clipped > 0;
    seen.outside += got.outside > 0;
    seen.uncovered += !got.covered;
    seen.border += got.border.length;
    seen.outline += c.motif === 'metal' && got.border.length > 0;
    for (const row of [...got.between, ...got.border]) seen.panels.add(row.panel);
  }
  // The fixture must exercise every branch of the estimate, or the equality above proves little.
  assert.ok(seen.clipped >= 8 && seen.outside >= 6 && seen.border >= 10 && seen.outline >= 4, JSON.stringify(seen));
  assert.equal(seen.uncovered, 2);
  assert.deepEqual([...seen.panels].sort(), [0, 1, 2]);
});

test('thresholds only reclassify the measured gaps; a smaller motif only tightens them', () => {
  const c = data.cases[0],
    table = data.records[c.table].response,
    layout = frameLayout(c.source[0], c.source[1], c.dimensions, c.options);
  const counts = [1, 3, 6, 12, 30, 1000].map(
    (bridge_mm) => estimateGaps(table, layout, c.dimensions, { bridge_mm, border_mm: 6 }).between.length,
  );
  assert.deepEqual(counts, [...counts].sort((a, b) => a - b));
  assert.ok(counts[0] < counts[5]);
  assert.equal(counts[5], table.pairs.count);
  const half = estimateGaps(table, { ...layout, scale: layout.scale / 2 }, c.dimensions, c.thresholds),
    whole = estimateGaps(table, layout, c.dimensions, c.thresholds);
  assert.ok(half.between.length > whole.between.length);
  const keyed = new Map(half.between.map((row) => [row.cutouts.join(), row.gap_mm]));
  for (const row of whole.between) close(keyed.get(row.cutouts.join()), row.gap_mm / 2, 'halved gap');
  assert.equal(estimateGaps(table, layout, c.dimensions, { bridge_mm: 8, border_mm: 6 }).small.length, 0);
});

test('the summary counts each list, keeps the narrowest gap, and the reach follows the scale', () => {
  const c = data.cases.find((item) => item.expected.between.length && item.expected.border.length),
    table = data.records[c.table].response;
  const estimate = estimateGaps(table, c.placement, c.dimensions, c.thresholds),
    summary = summarizeGaps(estimate);
  assert.deepEqual(
    [summary.between, summary.border, summary.small, summary.clipped, summary.covered],
    [estimate.between.length, estimate.border.length, estimate.small.length, estimate.clipped, estimate.covered],
  );
  assert.equal(summary.tightest_mm, Math.min(...[...estimate.between, ...estimate.border].map((row) => row.gap_mm)));
  const none = estimateGaps(table, c.placement, c.dimensions, { bridge_mm: 1e-9, border_mm: 1e-9 });
  assert.equal(summarizeGaps(none).tightest_mm, null);
  assert.equal(neededReach({ bridge_mm: 8, border_mm: 6 }, 2), 4);
  assert.equal(neededReach({ bridge_mm: 2, border_mm: 6 }, 0.5), 12);
  const uncovered = data.cases.find((item) => !item.expected.covered);
  assert.ok(data.records[uncovered.table].response.reach < neededReach(uncovered.thresholds, uncovered.placement.scale));
});

test('an empty motif has nothing to report', () => {
  const empty = {
    motif: 'cut',
    reach: 10,
    truncated: false,
    islands: 0,
    cutouts: { count: 0, bounds: [], width: [], outline_gap: null, outline_point: null },
    pairs: { count: 0, first: [], second: [], gap: [], point: [] },
  };
  const dimensions = { panel_width_mm: 100, panel_height_mm: 100, panels: 1, gap_mm: 0 };
  assert.deepEqual(estimateGaps(empty, { scale: 1, x: 0, y: 0 }, dimensions, { bridge_mm: 8, border_mm: 6 }), {
    inside: 0,
    clipped: 0,
    outside: 0,
    covered: true,
    between: [],
    border: [],
    small: [],
  });
});

test('a cutout equally far from several edges is reported on the first one, like numpy argmin', () => {
  const centred = {
    motif: 'cut',
    reach: 100,
    truncated: false,
    islands: 0,
    cutouts: { count: 1, bounds: [40, 40, 60, 60], width: [20], outline_gap: null, outline_point: null },
    pairs: { count: 0, first: [], second: [], gap: [], point: [] },
  };
  const dimensions = { panel_width_mm: 100, panel_height_mm: 100, panels: 1, gap_mm: 0 };
  const { border } = estimateGaps(centred, { scale: 1, x: 0, y: 0 }, dimensions, { bridge_mm: 8, border_mm: 50 });
  assert.deepEqual(border, [{ cutout: 0, panel: 0, gap_mm: 40, position_mm: [20, 50] }]);
});
