import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Effect } from 'effect';
import { createEffectWorkerTransport, createSerializedWorkerDriver } from '../src/services/workerService.ts';
import { decodeProjectSnapshot } from '../src/services/workerContracts.ts';
import { WorkerBusinessError, WorkerContractError, WorkerTransportError } from '../src/services/workerErrors.ts';
import { parseError } from '../src/actionableError.ts';
import { createWorkerSession } from '../src/workerSession.ts';

const deferred = () => {
  let resolve, reject;
  const promise = new Promise((yes, no) => {
    resolve = yes;
    reject = no;
  });
  return { promise, resolve, reject };
};
const tick = () => new Promise((resolve) => setImmediate(resolve));
const until = async (read) => {
  for (let i = 0; i < 50; i++) {
    if (read()) return;
    await tick();
  }
  throw Error('Effect did not settle');
};
const snapshot = {
  path: '/project',
  project: {
    schema_version: 1,
    kind: 'AcierCortenProject',
    name: 'Fixture',
    active_revision: null,
    source: { path: 'sources/original.svg', original_name: 'fixture.svg', sha256: 'a'.repeat(64) },
    settings: { panel_width_mm: 100, panel_height_mm: 200, panels: 1, thickness_mm: 3 },
    mechanical: {
      support: 'clamped_perimeter',
      loads: { pressure_MPa: 0.00001 },
      material: {},
      mesh: {},
      resources: {},
    },
    raster: { threshold: 128, invert: false },
    dirty: true,
    revisions: [],
    history: [],
  },
  panels: [],
  runs: [],
  extra: { kept: true },
};
function fixture() {
  const requests = [],
    listeners = [],
    cancels = [],
    failures = [],
    released = [];
  const driver = createSerializedWorkerDriver({
    request: (payload, owner) => {
      const task = deferred();
      requests.push({ payload, owner, ...task });
      return task.promise;
    },
    cancel: async (owner) => {
      cancels.push(owner);
    },
    listen: (receive) => {
      const task = deferred();
      listeners.push({ receive, ...task });
      return task.promise;
    },
  });
  const make = () => createEffectWorkerTransport(driver, (error) => failures.push(error));
  return { make, driver, requests, listeners, cancels, failures, released };
}

test('project contract retains historical JSON fields and rejects incompatible physical data', async () => {
  assert.deepEqual(await Effect.runPromise(decodeProjectSnapshot(snapshot)), snapshot);
  for (const changed of [
    { ...snapshot, project: { ...snapshot.project, schema_version: 2 } },
    { ...snapshot, runs: undefined },
    { ...snapshot, extra: { invalid: NaN } },
    { ...snapshot, project: { ...snapshot.project, settings: { ...snapshot.project.settings, panel_width_mm: -1 } } },
  ])
    await assert.rejects(Effect.runPromise(decodeProjectSnapshot(changed)), WorkerContractError);
});

test('managed runtime releases an acquired subscription exactly once', async () => {
  const f = fixture(),
    transport = f.make();
  transport.mount();
  const subscribing = transport.listen(() => {});
  await until(() => f.listeners.length === 1);
  f.listeners[0].resolve(() => f.released.push(0));
  const stop = await subscribing;
  stop();
  stop();
  transport.dispose();
  await until(() => f.released.length === 1);
  assert.equal(f.released.length, 1);
  assert.deepEqual(f.failures, []);
});

test('subscription acquired after close is finalized; remount keeps its own scope', async () => {
  const f = fixture(),
    transport = f.make();
  transport.mount();
  const old = transport
    .listen(() => {})
    .then(
      (stop) => ({ stop }),
      (error) => ({ error }),
    );
  await until(() => f.listeners.length === 1);
  transport.dispose();
  transport.mount();
  const current = transport.listen(() => {});
  await until(() => f.listeners.length === 2);
  f.listeners[0].resolve(() => f.released.push(0));
  const outcome = await old;
  assert.ok(outcome.error instanceof WorkerTransportError);
  assert.equal(outcome.error.code, 'service_closed');
  await until(() => f.released.includes(0));
  f.listeners[1].resolve(() => f.released.push(1));
  const stop = await current;
  assert.deepEqual(f.released, [0]);
  stop();
  transport.dispose();
  await until(() => f.released.length === 2);
  assert.deepEqual(f.released, [0, 1]);
  assert.deepEqual(f.failures, []);
});

test('frontend interruption leaves physical operation locked until its real settlement', async () => {
  const f = fixture(),
    transport = f.make();
  transport.mount();
  const old = transport.request({ operation: 'analyze', path: 'A' });
  const oldOutcome = old.then(
    (value) => ({ value }),
    (error) => ({ error }),
  );
  await until(() => f.requests.length === 1);
  await transport.cancel();
  transport.dispose();
  await oldOutcome;
  transport.mount();
  await assert.rejects(
    transport.request({ operation: 'analyze', path: 'B' }),
    (error) => error instanceof WorkerTransportError && error.code === 'worker_busy',
  );
  await transport.cancel();
  assert.equal(f.cancels.length, 1, 'new mount cannot cancel old ownership');
  f.requests[0].resolve({ stored: true });
  await tick();
  const current = transport.request({ operation: 'analyze', path: 'B' });
  await until(() => f.requests.length === 2);
  f.requests[1].resolve({ ...snapshot, path: 'B' });
  assert.deepEqual(await current, { ...snapshot, path: 'B' });
  transport.dispose();
});

test('closing an active session still dispatches native cancellation once', async () => {
  const f = fixture();
  const session = createWorkerSession(f.make(), {
    capture: () => 1,
    current: () => true,
    busy: () => {},
    start: () => {},
    result: () => true,
    error: () => {},
    progress: () => {},
  });
  session.mount();
  const reading = session.perform({ operation: 'analyze', path: 'A' });
  await until(() => f.requests.length === 1);
  session.dispose();
  await until(() => f.cancels.length === 1);
  f.requests[0].resolve({ stored: true });
  await until(() => f.listeners.length === 1);
  f.listeners[0].resolve(() => f.released.push(0));
  assert.equal(await reading, undefined);
  await until(() => f.released.length === 1);
  assert.equal(f.cancels.length, 1);
});

test('invalid request is refused before IPC and business error preserves actionable envelope', async () => {
  const f = fixture(),
    transport = f.make();
  transport.mount();
  await assert.rejects(transport.request({ operation: 'open_project', path: '' }), WorkerContractError);
  await assert.rejects(
    transport.request({ operation: 'configure', path: '/project', settings: { thickness_mm: NaN } }),
    (error) => {
      assert.ok(error instanceof WorkerContractError);
      assert.equal(parseError(String(error)).code, 'schema');
      assert.equal(parseError(String(error)).operation, 'configure');
      return true;
    },
  );
  assert.equal(f.requests.length, 0);
  const reading = transport.request({ operation: 'open_project', path: '/missing' });
  const rejection = assert.rejects(reading, (error) => {
    assert.ok(error instanceof WorkerBusinessError);
    assert.deepEqual(parseError(String(error)), {
      message: 'Projet absent',
      code: 'file_missing',
      operation: 'open_project',
    });
    return true;
  });
  await until(() => f.requests.length === 1);
  f.requests[0].reject(
    JSON.stringify({ kind: 'worker_error', code: 'file_missing', operation: 'open_project', message: 'Projet absent' }),
  );
  await rejection;
  transport.dispose();
});

test('malformed response is not accepted as a worker success and is never retried', async () => {
  const f = fixture(),
    transport = f.make();
  transport.mount();
  const reading = transport.request({ operation: 'open_project', path: '/project' });
  const rejection = assert.rejects(reading, WorkerContractError);
  await until(() => f.requests.length === 1);
  f.requests[0].resolve({ path: '/project', project: { schema_version: 99 } });
  await rejection;
  assert.equal(f.requests.length, 1);
  transport.dispose();
});
