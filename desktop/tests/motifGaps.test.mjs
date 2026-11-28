import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
import { frameLayout } from '../src/importFraming.ts';
import {
  estimateGaps,
  gapMarkers,
  gapsReport,
  neededReach,
  reachToRequest,
  summarizeGaps,
} from '../src/motifGaps.ts';
import { createMotifGapsSession } from '../src/services/motifGaps.ts';
import { createScheduledWorkerDriver } from '../src/services/workerScheduler.ts';
import { TRANSIENT_READS } from '../src/services/transientReads.ts';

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
    pieces: 1,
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
    pieces: 1,
    cutouts: { count: 1, bounds: [40, 40, 60, 60], width: [20], outline_gap: null, outline_point: null },
    pairs: { count: 0, first: [], second: [], gap: [], point: [] },
  };
  const dimensions = { panel_width_mm: 100, panel_height_mm: 100, panels: 1, gap_mm: 0 };
  const { border } = estimateGaps(centred, { scale: 1, x: 0, y: 0 }, dimensions, { bridge_mm: 8, border_mm: 50 });
  assert.deepEqual(border, [{ cutout: 0, panel: 0, gap_mm: 40, position_mm: [20, 50] }]);
});

const rules = { bridge_mm: 8, border_mm: 6, hole_mm: 4.5, provisional: true };
const summary = (over = {}) => ({ between: 0, border: 0, small: 0, clipped: 0, tightest_mm: null, covered: true, ...over });

test('the dialog text counts what is tight, names the thresholds and never states a verdict', () => {
  const whole = { truncated: false, pieces: 1 };
  assert.deepEqual(gapsReport(summary(), rules, whole), {
    tone: 'ok',
    text: 'Estimation : aucun pont sous 8 mm, aucune découpe à moins de 6 mm du bord. Seuils provisoires. L’analyse garde le verdict.',
  });
  assert.deepEqual(gapsReport(summary({ between: 1, tightest_mm: 2.04 }), { ...rules, provisional: false }, whole), {
    tone: 'warn',
    text: 'Estimation : 1 pont sous 8 mm entre découpes. Le plus fin : 2 mm. L’analyse garde le verdict.',
  });
  assert.equal(
    gapsReport(summary({ between: 1200, border: 2, small: 1, clipped: 3, tightest_mm: 0.35 }), rules, whole).text,
    'Estimation : 1\u202f200 ponts sous 8 mm entre découpes · 2 découpes à moins de 6 mm du bord · 1 ouverture plus étroite que 4,5 mm. Le plus fin : 0,4 mm. 3 découpes coupées par le bord de la plaque. Seuils provisoires. L’analyse garde le verdict.',
  );
  assert.equal(
    gapsReport(summary({ clipped: 1 }), rules, whole).text,
    'Estimation : aucun pont sous 8 mm, aucune découpe à moins de 6 mm du bord. 1 découpe coupée par le bord de la plaque. Seuils provisoires. L’analyse garde le verdict.',
  );
  const detached = gapsReport(summary(), rules, { truncated: false, pieces: 11 });
  assert.equal(detached.tone, 'warn');
  assert.match(detached.text, /^Estimation : 10 morceaux de métal détachés dans le motif\. Seuils/);
  assert.match(gapsReport(summary(), rules, { truncated: false, pieces: 2 }).text, /1 morceau de métal détaché dans/);
  // Without the pairs that matter at this scale, no count is shown at all.
  const blind = summary({ covered: false, between: 4 });
  assert.deepEqual(gapsReport(blind, rules, whole), { tone: 'info', text: 'Estimation des ponts à cette taille en cours…' });
  assert.deepEqual(gapsReport(blind, rules, { truncated: true, pieces: 1 }), {
    tone: 'info',
    text: 'Motif trop réduit pour estimer ses ponts à cette taille.',
  });
  for (const text of [gapsReport(summary(), rules, whole).text, detached.text])
    assert.doesNotMatch(text, /conforme|valide|découpable|fabricable/i);
});

test('markers are placed on the whole composition, narrowest first, and capped', () => {
  const dimensions = { panel_width_mm: 100, panel_height_mm: 50, panels: 3, gap_mm: 10 };
  const estimate = {
    between: [
      { cutouts: [0, 1], panel: 0, gap_mm: 5, position_mm: [10, 20] },
      { cutouts: [2, 3], panel: 2, gap_mm: 1, position_mm: [30, 40] },
    ],
    border: [{ cutout: 4, panel: 1, gap_mm: 3, position_mm: [2, 25] }],
  };
  assert.deepEqual(gapMarkers(estimate, dimensions, 10), [
    { x: 250, y: 40, kind: 'between', gap_mm: 1 },
    { x: 112, y: 25, kind: 'border', gap_mm: 3 },
    { x: 10, y: 20, kind: 'between', gap_mm: 5 },
  ]);
  assert.deepEqual(
    gapMarkers(estimate, dimensions, 2).map((m) => m.gap_mm),
    [1, 3],
  );
  assert.deepEqual(gapMarkers(estimate, dimensions, 0), []);
});

test('a table is asked for once, wider than needed, and again only when the motif shrinks past it', () => {
  assert.equal(reachToRequest(null, 2), 10);
  assert.equal(reachToRequest(null, 0), null);
  assert.equal(reachToRequest(null, NaN), null);
  const table = { reach: 16, truncated: false, thresholds: rules };
  assert.equal(reachToRequest(table, 2), null);
  assert.equal(reachToRequest(table, 0.5), null);
  assert.equal(reachToRequest(table, 0.25), 64);
  // A truncated table is the widest the worker can give: asking again would loop.
  assert.equal(reachToRequest({ ...table, truncated: true }, 0.25), null);
});

test('a complete first table at the threshold covers the same scale that requested it', () => {
  const thresholds = { ...rules, bridge_mm: 20, border_mm: 20 };
  const placement = { scale: 0.576, x: 0, y: 0 };
  const dimensions = { panel_width_mm: 400, panel_height_mm: 200, panels: 1, gap_mm: 0 };
  const reach = reachToRequest(null, placement.scale);
  const table = { ...tables[0].response, reach, truncated: false, thresholds };
  const estimate = estimateGaps(table, placement, dimensions, thresholds);
  assert.equal(reachToRequest(table, placement.scale), null);
  assert.equal(estimate.covered, true);
  assert.match(gapsReport(summarizeGaps(estimate), thresholds, table).text, /^Estimation : /);

  const truncated = { ...table, reach: reach - 1, truncated: true };
  const partial = estimateGaps(truncated, placement, dimensions, thresholds);
  assert.equal(reachToRequest(truncated, placement.scale), null);
  assert.equal(partial.covered, false);
  assert.match(gapsReport(summarizeGaps(partial), thresholds, truncated).text, /Motif trop réduit/);
});

function fakeTransport() {
  const calls = [],
    log = [];
  return {
    calls,
    log,
    transport: {
      mount: () => log.push('mount'),
      dispose: () => log.push('dispose'),
      request: (payload) => new Promise((resolve, reject) => calls.push({ payload, resolve, reject })),
      cancel: async () => log.push('cancel'),
      listen: async () => () => undefined,
    },
  };
}
const settle = () => new Promise((resolve) => setImmediate(resolve));

test('the table session delivers the latest answer only, and refuses the table of another source', async () => {
  const { calls, log, transport } = fakeTransport(),
    received = [];
  const session = createMotifGapsSession(transport, (value, error, request) => received.push({ value, error, request }));
  const first = { path: '/A', source_sha256: 'a'.repeat(64), motif: 'cut', reach: 10 },
    second = { ...first, reach: 40 };
  session.request(first);
  session.request(second);
  assert.deepEqual(calls[1].payload, { operation: 'motif_gaps', path: '/A', motif: 'cut', reach: 40 });
  calls[0].resolve({ status: 'available', motif: 'cut', source_sha256: first.source_sha256, reach: 10 });
  await settle();
  assert.equal(received.length, 0);
  calls[1].resolve({ status: 'available', motif: 'cut', source_sha256: first.source_sha256, reach: 40 });
  await settle();
  assert.equal(received.length, 1);
  assert.equal(received[0].value.reach, 40);
  assert.equal(received[0].request.reach, 40);
  session.request(first);
  calls[2].resolve({ status: 'available', motif: 'cut', source_sha256: 'b'.repeat(64), reach: 10 });
  await settle();
  assert.equal(received[1].value, null);
  assert.match(String(received[1].error.message), /projet a changé/);
  session.request(first);
  calls[3].resolve({ status: 'available', motif: 'metal', source_sha256: first.source_sha256, reach: 10 });
  await settle();
  assert.equal(received[2].value, null);
  session.request(first);
  calls[4].resolve({ status: 'unavailable', reason: 'vector_source_required', source_sha256: first.source_sha256 });
  await settle();
  assert.equal(received[3].value.status, 'unavailable');
  session.request(first);
  calls[5].reject(new Error('worker down'));
  await settle();
  assert.equal(received[4].error.message, 'worker down');
  // Nothing is running: closing the dialog must not cancel anything, least of all the user's own action.
  session.dispose();
  assert.deepEqual(log, ['mount', 'dispose']);
  session.request(first);
  assert.equal(calls.length, 6);
});

test('closing the dialog cancels its own running read and delivers nothing afterwards', async () => {
  const { calls, log, transport } = fakeTransport(),
    received = [];
  const session = createMotifGapsSession(transport, (value) => received.push(value));
  session.request({ path: '/A', source_sha256: 'a'.repeat(64), motif: 'cut', reach: 10 });
  session.dispose();
  assert.deepEqual(log, ['mount', 'cancel', 'dispose']);
  calls[0].resolve({ status: 'available', motif: 'cut', source_sha256: 'a'.repeat(64) });
  await settle();
  assert.deepEqual(received, []);
});

test('a waiting table read never makes an action wait behind it or be refused as busy', async () => {
  assert.ok(TRANSIENT_READS.has('motif_gaps') && !TRANSIENT_READS.has('set_import_framing'));
  const started = [];
  const driver = createScheduledWorkerDriver({
    request: (payload) => new Promise((resolve) => started.push({ payload, resolve })),
    cancel: async () => ({ status: 'interrupt_requested' }),
    listen: async () => () => undefined,
  });
  const outcomes = {};
  const send = (name, operation) =>
    driver.request({ operation }).then(
      () => (outcomes[name] = 'done'),
      (error) => (outcomes[name] = error.code),
    );
  send('running', 'analyze');
  send('oldRead', 'motif_gaps');
  send('newRead', 'motif_gaps');
  send('apply', 'set_import_framing');
  await settle();
  assert.equal(outcomes.oldRead, 'cancelled');
  assert.deepEqual(started.map((s) => s.payload.operation), ['analyze']);
  started[0].resolve({});
  await settle();
  assert.deepEqual(started.map((s) => s.payload.operation), ['analyze', 'set_import_framing']);
  started[1].resolve({});
  await settle();
  assert.deepEqual(started.map((s) => s.payload.operation), ['analyze', 'set_import_framing', 'motif_gaps']);
  started[2].resolve({});
  await settle();
  assert.deepEqual(outcomes, { oldRead: 'cancelled', running: 'done', apply: 'done', newRead: 'done' });
});
