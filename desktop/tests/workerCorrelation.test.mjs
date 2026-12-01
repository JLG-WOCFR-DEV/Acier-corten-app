import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createCorrelatedWorkerDriver } from '../src/services/correlatedWorker.ts';
import { createEffectWorkerTransport } from '../src/services/workerService.ts';
import { WorkerBusinessError, WorkerContractError, WorkerTransportError } from '../src/services/workerErrors.ts';
import { createWorkerSession } from '../src/workerSession.ts';
import { cancellationMessage } from '../src/cancellationDisplay.ts';
import { operationIssue } from '../src/actionableError.ts';

const deferred = () => {
  let resolve, reject;
  const promise = new Promise((a, b) => {
    resolve = a;
    reject = b;
  });
  return { promise, resolve, reject };
};
const tick = () => new Promise((resolve) => setImmediate(resolve));
const until = async (read) => {
  for (let i = 0; i < 100; i++) {
    if (read()) return;
    await tick();
  }
  throw Error('condition did not settle');
};
const snapshot = (path) => ({
  path,
  project: {
    schema_version: 1,
    kind: 'AcierCortenProject',
    name: path,
    active_revision: null,
    dirty: true,
    source: { path: 'sources/original.svg', original_name: 'fixture.svg', sha256: 'a'.repeat(64) },
    settings: { panel_width_mm: 100, panel_height_mm: 200, panels: 1, thickness_mm: 3 },
    raster: { threshold: 128, invert: false },
    mechanical: {
      support: 'clamped_perimeter',
      loads: { pressure_MPa: 0.00001 },
      material: {},
      mesh: {},
      resources: {},
    },
    revisions: [],
    history: [],
  },
  panels: [],
  runs: [],
});
const frame = (task, data, operation = task.payload.operation) => ({
  protocol_version: 1,
  request_id: task.id,
  operation,
  data,
});
const failureFrame = (id, operation, code) =>
  JSON.stringify({
    protocol_version: 1,
    request_id: id,
    operation,
    kind: 'worker_error',
    code,
    message: 'Refus de test',
  });
function fixture() {
  const f = { requests: [], listeners: [], cancels: [], protocolErrors: [], cleanupErrors: [], refuseCancel: false };
  let sequence = 0;
  const raw = {
    request(payload, id) {
      const pending = deferred();
      f.requests.push({ payload, id, ...pending });
      return pending.promise;
    },
    async cancel(id) {
      f.cancels.push(id);
      if (f.pendingCancel) return f.pendingCancel.promise;
      if (f.refuseCancel) throw failureFrame(id, 'cancel', 'worker_cancel');
      return { protocol_version: 1, request_id: id, status: f.cancellationStatus ?? 'interrupt_requested' };
    },
    listen(receive) {
      const pending = deferred();
      f.listeners.push({ receive, ...pending, stopped: false });
      return pending.promise;
    },
  };
  const driver = createCorrelatedWorkerDriver(
    raw,
    (e) => f.protocolErrors.push(e),
    () => `request-${++sequence}`,
  );
  f.make = () => createEffectWorkerTransport(driver, (e) => f.cleanupErrors.push(e));
  f.subscribe = async (transport, receive) => {
    const pending = transport.listen(receive);
    await until(() => f.listeners.length > 0);
    const listener = f.listeners.at(-1);
    listener.resolve(() => {
      listener.stopped = true;
    });
    await pending;
  };
  f.emit = (event) => f.listeners.forEach((l) => l.receive(event));
  f.answer = (task, path) => task.resolve(frame(task, snapshot(path)));
  return f;
}

test('correlated replies keep IDs out of domain payloads; stale progress is ignored within the same mount', async () => {
  const f = fixture(),
    transport = f.make(),
    progress = [];
  transport.mount();
  await f.subscribe(transport, (e) => progress.push(e));
  const first = transport.request({ operation: 'open_project', path: 'A' });
  await until(() => f.requests.length === 1);
  const a = f.requests[0];
  assert.deepEqual(a.payload, { operation: 'open_project', path: 'A' });
  f.emit(frame(a, { stage: 'open_project', message: 'A' }));
  assert.equal(progress.length, 1);
  f.answer(a, 'A');
  assert.deepEqual(await first, snapshot('A'));
  const second = transport.request({ operation: 'open_project', path: 'B' });
  await until(() => f.requests.length === 2);
  const b = f.requests[1];
  assert.notEqual(a.id, b.id);
  f.emit(frame(a, { stage: 'open_project', message: 'old A' }));
  assert.equal(progress.length, 1);
  f.emit(frame(b, { stage: 'open_project', message: 'B' }));
  assert.equal(progress.length, 2);
  f.emit(frame(b, { stage: 'analyze', message: 'wrong stage' }));
  assert.equal(progress.length, 2);
  assert.equal(f.protocolErrors.length, 1);
  f.answer(b, 'B');
  await second;
  transport.dispose();
});

test('mechanical phases reach the active calculation through the native transport', async () => {
  const f = fixture(), transport = f.make(), received = [];
  transport.mount();
  await f.subscribe(transport, (event) => received.push(event.stage));
  const result = transport.request({ operation: 'calculate', path: 'A', panel: 1, solver: 'calculix', interactive: true, expected_context: 'a'.repeat(64) });
  await until(() => f.requests.length === 1);
  const request = f.requests[0];
  const phases = ['mesh', 'solver', 'fields', 'reuse', 'publication'];
  for (const stage of phases) f.emit(frame(request, { stage, message: stage }));
  assert.deepEqual(received, phases);
  assert.deepEqual(f.protocolErrors, []);
  f.answer(request, 'A');
  await result;
  transport.dispose();
});

test('remount cannot consume old progress or cancel its predecessor; the physical lock waits for the raw reply', async () => {
  const f = fixture(),
    transport = f.make(),
    oldProgress = [],
    newProgress = [];
  transport.mount();
  await f.subscribe(transport, (e) => oldProgress.push(e));
  const old = transport.request({ operation: 'open_project', path: 'A' }).catch((e) => e);
  await until(() => f.requests.length === 1);
  const a = f.requests[0];
  transport.dispose();
  await old;
  transport.mount();
  const subscribing = transport.listen((e) => newProgress.push(e));
  await until(() => f.listeners.length === 2);
  f.listeners[1].resolve(() => {
    f.listeners[1].stopped = true;
  });
  await subscribing;
  f.emit(frame(a, { stage: 'open_project', message: 'late' }));
  assert.equal(newProgress.length, 0);
  assert.equal((await transport.cancel()).status, 'already_finished');
  assert.equal(f.cancels.length, 0);
  await assert.rejects(
    transport.request({ operation: 'open_project', path: 'B' }),
    (e) => e instanceof WorkerTransportError && e.code === 'worker_busy',
  );
  f.answer(a, 'A');
  await tick();
  const current = transport.request({ operation: 'open_project', path: 'B' });
  await until(() => f.requests.length === 2);
  f.emit(frame(a, { stage: 'open_project', message: 'old' }));
  assert.equal(newProgress.length, 0);
  f.answer(f.requests[1], 'B');
  await current;
  transport.dispose();
  await until(() => f.listeners.every((l) => l.stopped));
});

test('wrong IDs, operations, future protocol versions and mismatched error envelopes are refused without retry', async () => {
  for (const kind of ['id', 'operation', 'version', 'error-id', 'error-version']) {
    const f = fixture(),
      transport = f.make();
    transport.mount();
    const reading = transport.request({ operation: 'open_project', path: 'A' });
    const rejection = assert.rejects(reading, WorkerContractError);
    await until(() => f.requests.length === 1);
    const a = f.requests[0];
    const reply = frame(a, snapshot('A'));
    if (kind === 'id') reply.request_id = 'other';
    if (kind === 'operation') reply.operation = 'analyze';
    if (kind === 'version') reply.protocol_version = 2;
    if (kind.startsWith('error')) {
      const error = JSON.parse(failureFrame(kind === 'error-id' ? 'other' : a.id, 'open_project', 'schema'));
      if (kind === 'error-version') error.protocol_version = 2;
      a.reject(JSON.stringify(error));
    } else a.resolve(reply);
    await rejection;
    assert.equal(f.requests.length, 1);
    transport.dispose();
  }
});

test('a refused cancellation leaves the session busy, permits an explicit retry and accepts the eventual actual outcome', async () => {
  const f = fixture(),
    busy = [],
    results = [];
  const session = createWorkerSession(f.make(), {
    capture: () => 1,
    current: () => true,
    busy: (v) => busy.push(v),
    start: () => {},
    result: (v) => {
      results.push(v);
      return true;
    },
    error: () => {},
    progress: () => {},
  });
  session.mount();
  const reading = session.perform({ operation: 'open_project', path: 'A' });
  await until(() => f.requests.length === 1);
  f.refuseCancel = true;
  await assert.rejects(session.cancel(), (e) => e instanceof WorkerTransportError && e.code === 'worker_cancel');
  assert.deepEqual(busy, [true]);
  assert.equal(f.cancels.length, 1);
  assert.equal(await session.perform({ operation: 'open_project', path: 'B' }), undefined);
  assert.equal(f.requests.length, 1);
  f.refuseCancel = false;
  assert.equal((await session.cancel()).status, 'interrupt_requested');
  assert.equal((await session.cancel()).status, 'already_requested');
  assert.equal(f.cancels.length, 2);
  f.answer(f.requests[0], 'A');
  assert.deepEqual(await reading, snapshot('A'));
  assert.deepEqual(results, [snapshot('A')]);
  assert.deepEqual(busy, [true, false]);
  session.dispose();
  await until(() => f.listeners.length === 1);
  f.listeners[0].resolve(() => {
    f.listeners[0].stopped = true;
  });
});

test('cancel refusal at close is reported, without any late UI update or early physical unlock', async () => {
  const f = fixture(),
    busy = [],
    errors = [],
    results = [];
  f.refuseCancel = true;
  const transport = f.make();
  const session = createWorkerSession(transport, {
    capture: () => 1,
    current: () => true,
    busy: (v) => busy.push(v),
    start: () => {},
    result: (v) => {
      results.push(v);
      return true;
    },
    error: (e) => errors.push(e),
    progress: () => {},
  });
  session.mount();
  const reading = session.perform({ operation: 'open_project', path: 'A' });
  await until(() => f.requests.length === 1);
  session.dispose();
  await until(() => f.cleanupErrors.length === 1);
  assert.equal(f.cleanupErrors[0].code, 'worker_cancel');
  assert.equal(f.cancels.length, 1);
  assert.deepEqual(errors, []);
  f.answer(f.requests[0], 'A');
  assert.equal(await reading, undefined);
  assert.deepEqual(results, []);
  assert.deepEqual(busy, [true]);
  await until(() => f.listeners.length === 1);
  f.listeners[0].resolve(() => {
    f.listeners[0].stopped = true;
  });
  await until(() => f.listeners[0].stopped);
});

test('a late cancellation acknowledgement or failure does not leak into a changed project selection', async () => {
  for (const refused of [false, true]) {
    const f = fixture(),
      busy = [];
    let selection = 0;
    f.pendingCancel = deferred();
    const session = createWorkerSession(f.make(), {
      capture: () => selection,
      current: (c) => selection === c,
      busy: (v) => busy.push(v),
      start: () => {},
      result: () => true,
      error: () => {},
      progress: () => {},
    });
    session.mount();
    const reading = session.perform({ operation: 'open_project', path: 'A' });
    await until(() => f.requests.length === 1);
    const cancelling = session.cancel();
    await until(() => f.cancels.length === 1);
    selection++;
    if (refused) f.pendingCancel.reject(failureFrame(f.requests[0].id, 'cancel', 'worker_cancel'));
    else f.pendingCancel.resolve({ protocol_version: 1, request_id: f.requests[0].id, status: 'interrupt_requested' });
    const ack = await cancelling;
    assert.equal(ack.status, 'stale_acknowledgement');
    assert.equal(cancellationMessage(ack), '');
    assert.equal(f.cleanupErrors.length, refused ? 1 : 0);
    assert.deepEqual(busy, [true]);
    f.answer(f.requests[0], 'A');
    assert.equal(await reading, undefined);
    session.dispose();
    await until(() => f.listeners.length === 1);
    f.listeners[0].resolve(() => {
      f.listeners[0].stopped = true;
    });
  }
});

test('native transport failures remain distinct from worker business failures', async () => {
  for (const [code, expected] of [
    ['worker_busy', WorkerTransportError],
    ['worker_io', WorkerTransportError],
    ['worker_terminated', WorkerTransportError],
    ['worker_unavailable', WorkerTransportError],
    ['future_schema', WorkerBusinessError],
  ]) {
    const f = fixture(),
      transport = f.make();
    transport.mount();
    const reading = transport.request({ operation: 'open_project', path: 'A' });
    const rejection = assert.rejects(reading, (e) => e instanceof expected && e.code === code);
    await until(() => f.requests.length === 1);
    f.requests[0].reject(failureFrame(f.requests[0].id, 'open_project', code));
    await rejection;
    transport.dispose();
  }
});

test('cancellation messages do not invent interruption, rollback, or a confirmed signal', () => {
  assert.match(cancellationMessage({ status: 'interrupt_requested' }), /demandée/);
  assert.match(cancellationMessage({ status: 'cancellation_recorded' }), /demandée/);
  assert.match(cancellationMessage({ status: 'already_finished' }), /terminée/);
  assert.equal(cancellationMessage({ status: 'already_requested' }), '');
  for (const missing of [undefined, null, {}, { status: 'future_success' }])
    assert.match(cancellationMessage(missing), /non confirmée/);
  for (const code of ['worker_cancel', 'cancel_mismatch'])
    assert.equal(
      operationIssue({ kind: 'worker_error', code, message: 'Refus' }).consequence,
      'L’opération peut continuer.',
    );
  assert.equal(
    operationIssue({
      kind: 'worker_error',
      code: 'cancelled',
      operation: 'analyze',
      message: 'Opération annulée avant démarrage.',
    }).consequence,
    'Elle n’a pas démarré.',
  );
});

test('a pre-start cancellation intent keeps busy until the actual cancelled request settles', async () => {
  const f = fixture(),
    busy = [],
    errors = [];
  f.cancellationStatus = 'cancellation_recorded';
  const session = createWorkerSession(f.make(), {
    capture: () => 1,
    current: () => true,
    busy: (v) => busy.push(v),
    start: () => {},
    result: () => true,
    error: (e) => errors.push(e),
    progress: () => {},
  });
  session.mount();
  const reading = session.perform({ operation: 'open_project', path: 'A' });
  await until(() => f.requests.length === 1);
  const ack = await session.cancel();
  assert.equal(ack.status, 'cancellation_recorded');
  assert.doesNotMatch(cancellationMessage(ack), /terminée/);
  assert.deepEqual(busy, [true]);
  f.requests[0].reject(failureFrame(f.requests[0].id, 'open_project', 'cancelled'));
  assert.equal(await reading, undefined);
  assert.deepEqual(busy, [true, false]);
  assert.equal(errors[0].code, 'cancelled');
  session.dispose();
  await until(() => f.listeners.length === 1);
  f.listeners[0].resolve(() => {
    f.listeners[0].stopped = true;
  });
});
