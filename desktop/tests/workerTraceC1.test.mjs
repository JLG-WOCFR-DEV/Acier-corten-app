import './sourceLoader.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createScheduledWorkerDriver } from '../src/services/workerScheduler.ts';
import { createEffectWorkerTransport } from '../src/services/workerService.ts';
import {
  currentWorkerTraces,
  formatWorkerTracesJsonl,
  isWorkerTraceEnabled,
  resetWorkerTraces,
  setWorkerTraceEnabled,
} from '../src/services/workerTrace.ts';

function deferred() {
  let resolve, reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

test('C1 trace is disabled by default and carries one actionId end-to-end when enabled without leaking payloads', async () => {
  resetWorkerTraces();
  assert.equal(isWorkerTraceEnabled(), false);

  const driver = createScheduledWorkerDriver({
    async request(payload) {
      if (payload.operation === 'list_composition_library') {
        return { schema_version: 1, kind: 'CompositionLibrary', directory: '/tmp/lib', entries: [] };
      }
      throw new Error('unexpected');
    },
    async cancel() {
      return { status: 'already_finished' };
    },
    async listen() {
      return () => {};
    },
  });
  const transport = createEffectWorkerTransport(driver, () => {});
  transport.mount();
  try {
    // Disabled: records zero entries.
    await transport.request({ operation: 'list_composition_library', library_dir: '/secret/client/path' });
    assert.equal(currentWorkerTraces().length, 0);

    // Enabled: records a single unified actionId across request decode, queue, worker, response decode & first frame.
    setWorkerTraceEnabled(true);
    await transport.request({ operation: 'list_composition_library', library_dir: '/secret/client/path' });
    await new Promise((r) => setTimeout(r, 0));

    const traces = currentWorkerTraces();
    assert.equal(traces.length, 1);
    const [entry] = traces;
    assert.match(entry.actionId, /^act-\d+$/);
    assert.equal(entry.operation, 'list_composition_library');
    assert.equal(entry.slot, 'action');
    assert.equal(entry.outcome, 'ok');
    assert.equal(entry.cancelState, 'none');
    assert.equal(typeof entry.decodeRequestMs, 'number');
    assert.equal(typeof entry.queueMs, 'number');
    assert.equal(typeof entry.workerMs, 'number');
    assert.equal(typeof entry.decodeResponseMs, 'number');
    assert.equal(typeof entry.firstFrameMs, 'number');
    assert.equal(typeof entry.totalMs, 'number');

    // Privacy: JSONL never contains paths, prompts, or SVG content.
    const jsonl = formatWorkerTracesJsonl();
    assert.doesNotMatch(jsonl, /\/secret\/client\/path/);
  } finally {
    setWorkerTraceEnabled(false);
    resetWorkerTraces();
    transport.dispose();
  }
});

test('C1 scheduler distinguishes cancel requested, effective before start, effective in flight and ignored late result', async () => {
  resetWorkerTraces();
  setWorkerTraceEnabled(true);
  try {
    const owner = Symbol('c1-owner');
    const first = deferred();
    const second = deferred();
    let call = 0;

    const scheduled = createScheduledWorkerDriver({
      request() {
        call += 1;
        return call === 1 ? first.promise : second.promise;
      },
      async cancel() {
        return { status: 'cancellation_recorded' };
      },
      async listen() {
        return () => {};
      },
    });

    // 1. Start first action, then queue two transient previews: first preview is dropped before start!
    const p1 = scheduled.request({ operation: 'analyze', path: '/p' }, owner);
    const prev1 = scheduled.request({ operation: 'preview_correction', path: '/p' }, owner);
    const prev2 = scheduled.request({ operation: 'preview_correction', path: '/p' }, owner);

    await assert.rejects(prev1, (err) => err.code === 'cancelled');

    // 2. Request cancellation on running first action: transitions to cancelState='requested',
    //    and queued prev2 is also dropped before start.
    const cancelFn = scheduled.captureCancellation(owner);
    await cancelFn();
    await assert.rejects(prev2, (err) => err.code === 'cancelled');

    const midTraces = currentWorkerTraces();
    assert.equal(midTraces[0].cancelState, 'requested');
    assert.equal(midTraces[1].cancelState, 'effective_before_start');
    assert.equal(midTraces[2].cancelState, 'effective_before_start');

    // 3. Physical driver STILL resolves a late result for p1 -> classified as 'ignored_result'!
    first.resolve({ ok: true });
    await p1;
    await new Promise((r) => setTimeout(r, 0));
    assert.equal(currentWorkerTraces()[0].cancelState, 'ignored_result');
    assert.equal(currentWorkerTraces()[0].outcome, 'cancelled');

    // 4. Start another action, request cancel, and driver rejects with cancelled -> 'effective_in_flight'!
    const p2 = scheduled.request({ operation: 'analyze', path: '/p' }, owner);
    assert.equal(call, 2);
    const cancel2 = scheduled.captureCancellation(owner);
    await cancel2();
    second.reject({ code: 'cancelled', message: 'Annulé' });
    await assert.rejects(p2);

    const last = currentWorkerTraces().at(-1);
    assert.equal(last.cancelState, 'effective_in_flight');
    assert.equal(last.outcome, 'cancelled');
    assert.equal(last.errorCode, 'cancelled');
  } finally {
    setWorkerTraceEnabled(false);
    resetWorkerTraces();
  }
});
