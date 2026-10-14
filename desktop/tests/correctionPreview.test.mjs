import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createScheduledWorkerDriver } from '../src/services/workerScheduler.ts';
import { createCorrelatedWorkerDriver } from '../src/services/correlatedWorker.ts';
import { createEffectWorkerTransport } from '../src/services/workerService.ts';
import { createCorrectionPreviewSession } from '../src/services/correctionPreview.ts';
import { WorkerBusinessError, WorkerTransportError } from '../src/services/workerErrors.ts';

const tick = () => new Promise((resolve) => setImmediate(resolve));
const until = async (read) => {
  for (let i = 0; i < 100; i++) {
    if (read()) return;
    await tick();
  }
  throw Error('Request did not settle');
};
const parameters = (width = 8) => ({ start: [10, 10], end: [40, 40], width_mm: width });
export const previewPayload = (width = 8, path = '/A', panel = 1) => ({
  operation: 'preview_correction',
  path,
  panel,
  correction: 'bridge',
  parameters: parameters(width),
});
const geometry = {
  geometry_status: 'checked_in_supported_scope',
  manufacturing_status: 'not_evaluated_supplier_profile_unconfirmed',
  mechanical_status: 'not_evaluated',
  metrics: {
    metal_area_mm2: 100,
    open_area_percent: 5,
    mass_kg: 1,
    centroid_mm: [50, 50],
    cut_length_mm: 100,
    metal_components: 1,
    holes: 1,
  },
  findings: [],
  limitations: [],
};
export const previewResponse = (payload = previewPayload(), revision = 'R1') => ({
  schema_version: 1,
  purpose: 'transient_preview_not_a_revision',
  persisted: false,
  base_revision: revision,
  panel: payload.panel,
  operation: payload.correction,
  parameters: payload.parameters,
  change_metrics: {
    boundary_deviation_mm: 1,
    vertices_before: 10,
    vertices_after: 12,
    difference_fraction_of_metal: 0.01,
  },
  difference_area_mm2: 1,
  added_metal_mm2: 1,
  removed_metal_mm2: 0,
  before: geometry,
  after: geometry,
  preview_svg: '<svg/>',
  added_svg: '',
  removed_svg: '',
});
function fixture(options = {}) {
  const requests = [],
    cancels = [],
    cleanup = [];
  let sequence = 0;
  const driver = createScheduledWorkerDriver(
    createCorrelatedWorkerDriver(
      {
        request: (payload, id) =>
          new Promise((resolve, reject) =>
            requests.push({
              payload,
              id,
              resolve: (data) => resolve({ protocol_version: 1, request_id: id, operation: payload.operation, data }),
              reject: (code) =>
                reject(
                  JSON.stringify({
                    protocol_version: 1,
                    request_id: id,
                    operation: payload.operation,
                    kind: 'worker_error',
                    code,
                    message: 'Test failure',
                  }),
                ),
            }),
          ),
        cancel: async (id) => {
          cancels.push(id);
          return { protocol_version: 1, request_id: id, status: 'interrupt_requested' };
        },
        listen: async () => () => {},
      },
      (error) => cleanup.push(error),
      () => `request_${++sequence}`,
    ),
  );
  const make = () => {
    const transport = createEffectWorkerTransport(driver, (error) => cleanup.push(error), options);
    transport.mount();
    return transport;
  };
  return { driver, make, requests, cancels, cleanup };
}
const request = (width = 8, revision = 'R1', identity = 'source-A') => ({
  revision,
  identity,
  payload: previewPayload(width),
});

test('shared scheduler prioritizes one user action, coalesces queued previews and fences cancellation owners', async () => {
  const f = fixture(),
    a = Symbol('action'),
    p = Symbol('preview'),
    other = Symbol('other');
  const first = f.driver.request(previewPayload(), p);
  const action = f.driver.request({ operation: 'doctor' }, a);
  const displaced = f.driver.request(previewPayload(9), p).catch((error) => error);
  const latest = f.driver.request(previewPayload(10), p);
  assert.equal((await displaced).code, 'cancelled');
  await assert.rejects(f.driver.request({ operation: 'doctor' }, other), WorkerTransportError);
  assert.equal((await f.driver.cancel(other)).status, 'already_finished');
  assert.equal(f.cancels.length, 0);
  assert.equal(f.requests.length, 1);
  f.requests[0].resolve({});
  await first;
  await until(() => f.requests.length === 2);
  assert.equal(f.requests[1].payload.operation, 'doctor');
  f.requests[1].resolve({});
  await action;
  await until(() => f.requests.length === 3);
  assert.equal(f.requests[2].payload.parameters.width_mm, 10);
  f.requests[2].resolve({});
  await latest;
});

test('queued abort and cancellation remove requests before dispatch without interrupting another owner', async () => {
  const f = fixture(),
    a = Symbol('action'),
    p = Symbol('preview'),
    abort = new AbortController();
  const first = f.driver.request({ operation: 'doctor' }, a);
  const queued = f.driver.request(previewPayload(), p, abort.signal).catch((error) => error);
  abort.abort();
  assert.equal((await queued).code, 'cancelled');
  const queuedAction = f.driver.request({ operation: 'doctor' }, p).catch((error) => error);
  assert.equal((await f.driver.cancel(p)).status, 'cancellation_recorded');
  assert.equal((await queuedAction).code, 'cancelled');
  assert.equal(f.cancels.length, 0);
  f.requests[0].resolve({});
  await first;
  await tick();
  assert.equal(f.requests.length, 1);
});

test('latest gesture suppresses old successes and errors; failures still release the pending read', async () => {
  const f = fixture(),
    values = [],
    session = createCorrectionPreviewSession(f.make(), (...value) => values.push(value));
  session.request(request());
  await until(() => f.requests.length === 1);
  session.request(request(9));
  session.request(request(10));
  f.requests[0].resolve(previewResponse());
  await until(() => f.requests.length === 2);
  assert.equal(values.length, 0);
  assert.equal(f.requests[1].payload.parameters.width_mm, 10);
  session.request(request(11));
  f.requests[1].reject('input');
  await until(() => f.requests.length === 3);
  assert.equal(values.length, 0);
  f.requests[2].resolve(previewResponse(previewPayload(11)));
  await until(() => values.length === 1);
  assert.equal(values[0][0].parameters.width_mm, 11);
  session.dispose();
});

test('exact cache is cloned, bounded, and invalidated by revision, identity, parameters and user actions', async () => {
  const f = fixture(),
    values = [],
    session = createCorrectionPreviewSession(f.make(), (...value) => values.push(value));
  for (let width = 8; width < 17; width++) {
    session.request(request(width));
    await until(() => f.requests.length === width - 7);
    f.requests.at(-1).resolve(previewResponse(previewPayload(width)));
    await until(() => values.length === width - 7);
  }
  values.at(-1)[0].parameters.width_mm = 999;
  session.request(request(16));
  await until(() => values.length === 10);
  assert.equal(values.at(-1)[0].parameters.width_mm, 16);
  assert.equal(f.requests.length, 9);
  session.request(request(8));
  await until(() => f.requests.length === 10); // Oldest entry evicted.
  f.requests.at(-1).resolve(previewResponse());
  await until(() => values.length === 11);
  session.request(request(8, 'R2'));
  await until(() => f.requests.length === 11);
  f.requests.at(-1).resolve(previewResponse(previewPayload(), 'R2'));
  await until(() => values.length === 12);
  session.request(request(8, 'R2', 'source-B'));
  await until(() => f.requests.length === 12);
  f.requests.at(-1).resolve(previewResponse(previewPayload(), 'R2'));
  await until(() => values.length === 13);
  session.pause(true);
  session.request(request(9));
  session.request(request(10));
  await tick();
  assert.equal(f.requests.length, 12);
  session.pause(false);
  await until(() => f.requests.length === 13);
  assert.equal(f.requests.at(-1).payload.parameters.width_mm, 10);
  f.requests.at(-1).resolve(previewResponse(previewPayload(10)));
  await until(() => values.length === 14);
  session.request(request(8, 'R2', 'source-B'));
  await until(() => f.requests.length === 14);
  f.requests.at(-1).resolve(previewResponse(previewPayload(), 'R2'));
  await until(() => values.length === 15);
  session.dispose();
});

test('wrong base revision or echoed parameters is never delivered as a preview or cached', async () => {
  const f = fixture(),
    values = [],
    session = createCorrectionPreviewSession(f.make(), (...value) => values.push(value));
  session.request(request());
  await until(() => f.requests.length === 1);
  f.requests[0].resolve(previewResponse(previewPayload(), 'R2'));
  await until(() => values.length === 1);
  assert.equal(values[0][0], null);
  assert.equal(values[0][1]._tag, 'WorkerContractError');
  session.request(request());
  await until(() => f.requests.length === 2);
  f.requests[1].resolve(previewResponse(previewPayload(9)));
  await until(() => values.length === 2);
  assert.equal(values[1][0], null);
  session.dispose();
});

test('invalidation and unmount cancel only their preview and ignore all late values', async () => {
  const f = fixture(),
    values = [],
    session = createCorrectionPreviewSession(f.make(), (...value) => values.push(value));
  session.request(request());
  await until(() => f.requests.length === 1);
  session.invalidate();
  await until(() => f.cancels.length === 1);
  session.request(request(10));
  session.dispose();
  f.requests[0].resolve(previewResponse());
  await tick();
  await tick();
  assert.equal(values.length, 0);
  assert.equal(f.requests.length, 1);
  const other = f.make(),
    running = other.request(previewPayload());
  await until(() => f.requests.length === 2);
  f.requests[1].resolve(previewResponse());
  await running;
  other.dispose();
});

test('preview timeout requests cancellation, suppresses late data and holds physical lock until raw settlement', async () => {
  const f = fixture({ previewTimeoutMs: 25 }),
    transport = f.make(),
    action = f.make();
  const preview = transport.request(previewPayload()).catch((error) => error);
  await until(() => f.requests.length === 1);
  const error = await preview;
  assert.equal(error.code, 'preview_timeout');
  assert.equal(f.cancels.length, 1);
  const next = action.request({ operation: 'doctor' }).catch((error) => error);
  await tick();
  assert.equal(f.requests.length, 1);
  f.requests[0].resolve(previewResponse());
  await until(() => f.requests.length === 2);
  f.requests[1].reject('worker_io');
  assert.equal((await next).code, 'worker_io');
  transport.dispose();
  action.dispose();
});

test('only transient previews retry once for io/unavailable; business, contract, mutations and calculations never retry', async () => {
  for (const code of ['worker_io', 'worker_unavailable']) {
    const f = fixture(),
      transport = f.make(),
      running = transport.request(previewPayload());
    await until(() => f.requests.length === 1);
    f.requests[0].reject(code);
    await until(() => f.requests.length === 2);
    f.requests[1].resolve(previewResponse());
    assert.equal((await running).persisted, false);
    transport.dispose();
  }
  for (const payload of [
    previewPayload(),
    { ...previewPayload(), operation: 'propose_correction' },
    { operation: 'apply_correction', path: '/A', proposal: 'id' },
    { operation: 'calculate', path: '/A', panel: 1, solver: 'calculix' },
    { operation: 'export_review', path: '/A', destination: '/out' },
  ]) {
    const f = fixture(),
      transport = f.make(),
      running = transport.request(payload).catch((error) => error);
    await until(() => f.requests.length === 1);
    f.requests[0].reject(payload.operation === 'preview_correction' ? 'input' : 'worker_io');
    await running;
    await tick();
    assert.equal(f.requests.length, 1);
    transport.dispose();
  }
  const f = fixture(),
    transport = f.make(),
    running = transport.request(previewPayload()).catch((error) => error);
  await until(() => f.requests.length === 1);
  f.requests[0].resolve({ persisted: true });
  assert.equal((await running)._tag, 'WorkerContractError');
  assert.equal(f.requests.length, 1);
  transport.dispose();
  await assert.rejects(f.driver.request({ operation: 'doctor' }, undefined, AbortSignal.abort()), WorkerBusinessError);
});

test('identical in-flight previews share their physical request; panel and operation are distinct cache keys', async () => {
  const f = fixture(),
    values = [],
    session = createCorrectionPreviewSession(f.make(), (...value) => values.push(value));
  session.request(request());
  await until(() => f.requests.length === 1);
  session.request(request());
  f.requests[0].resolve(previewResponse());
  await until(() => values.length === 1);
  await tick();
  assert.equal(f.requests.length, 1);
  session.request({ ...request(), payload: previewPayload(8, '/A', 2) });
  await until(() => f.requests.length === 2);
  f.requests[1].resolve(previewResponse(previewPayload(8, '/A', 2)));
  await until(() => values.length === 2);
  const other = { ...previewPayload(), correction: 'remove_hole', parameters: { center: [10, 10] } };
  session.request({ ...request(), payload: other });
  await until(() => f.requests.length === 3);
  f.requests[2].resolve(previewResponse(other));
  await until(() => values.length === 3);
  session.dispose();
});

test('closing a scoped preview waits for the dispatched cancellation acknowledgement without a cleanup error', async () => {
  const f = fixture(),
    transport = f.make();
  let acknowledge;
  const capture = f.driver.captureCancellation;
  f.driver.captureCancellation = (owner) => {
    const cancel = capture(owner);
    return async () => {
      const ack = await cancel();
      await new Promise((resolve) => {
        acknowledge = resolve;
      });
      return ack;
    };
  };
  const session = createCorrectionPreviewSession(transport, () => {});
  session.request(request());
  await until(() => f.requests.length === 1);
  session.dispose();
  await until(() => acknowledge);
  assert.equal(f.cancels.length, 1);
  acknowledge();
  f.requests[0].resolve(previewResponse());
  await tick();
  await tick();
  assert.deepEqual(f.cleanup, []);
});

test('captured cancellation cannot cancel a later preview with the same mount owner', async () => {
  const f = fixture(),
    owner = Symbol('same mount');
  const first = f.driver.request(previewPayload(), owner);
  const cancel = f.driver.captureCancellation(owner);
  f.requests[0].resolve({});
  await first;
  await tick();
  const next = f.driver.request(previewPayload(9), owner);
  assert.equal((await cancel()).status, 'already_finished');
  assert.equal(f.cancels.length, 0);
  f.requests[1].resolve({});
  await next;
});

test('cancelling a queued Effect preview prevents native startup rather than claiming it finished', async () => {
  const f = fixture(),
    transport = f.make();
  const active = f.driver.request({ operation: 'doctor' }, Symbol('other owner'));
  const pending = transport.request(previewPayload()).catch((error) => error);
  const ack = await transport.cancel();
  assert.equal(ack.status, 'cancellation_recorded');
  assert.equal((await pending).code, 'cancelled');
  assert.equal(f.requests.length, 1);
  assert.equal(f.cancels.length, 0);
  f.requests[0].resolve({});
  await active;
  await tick();
  assert.equal(f.requests.length, 1);
  transport.dispose();
});

test('a queued preview deadline never cancels the concurrent calculation or dispatches the expired preview', async () => {
  const f = fixture({ previewTimeoutMs: 25 }),
    transport = f.make();
  const calculation = f.driver.request(
    { operation: 'calculate', path: '/A', panel: 1, solver: 'calculix' },
    Symbol('calculation'),
  );
  const result = await transport.request(previewPayload()).catch((error) => error);
  assert.equal(result.code, 'preview_timeout');
  assert.equal(f.requests.length, 1);
  assert.equal(f.cancels.length, 0);
  f.requests[0].resolve({});
  await calculation;
  await tick();
  assert.equal(f.requests.length, 1);
  transport.dispose();
});

test('an explicitly cancelled preview is not retried after a transport failure', async () => {
  const f = fixture(),
    transport = f.make(),
    running = transport.request(previewPayload()).catch((error) => error);
  await until(() => f.requests.length === 1);
  await transport.cancel();
  f.requests[0].reject('worker_io');
  assert.equal((await running).code, 'cancelled');
  await tick();
  assert.equal(f.requests.length, 1);
  transport.dispose();
});
