import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createMotifGapsSession } from '../src/services/motifGaps.ts';
import { createScheduledWorkerDriver } from '../src/services/workerScheduler.ts';

const settle = () => new Promise((resolve) => setImmediate(resolve));

test('gap reads supersede their own role only, including errors and explicit invalidation', async () => {
  const calls = [],
    received = [];
  const session = createMotifGapsSession(
    {
      request: (payload) => new Promise((resolve, reject) => calls.push({ payload, resolve, reject })),
      cancel: async () => undefined,
      listen: async () => () => undefined,
    },
    (value, error, request) => received.push({ value, error, request }),
  );
  const cut = { path: '/A', source_sha256: 'a'.repeat(64), motif: 'cut', reach: 20 };
  const metal = { ...cut, motif: 'metal' };
  session.request(cut);
  session.request(metal);
  session.request({ ...cut, reach: 80 });
  calls[1].resolve({ ...metal, status: 'available' });
  calls[0].reject(new Error('obsolete cut error'));
  calls[2].resolve({ ...cut, reach: 80, status: 'available' });
  await settle();
  assert.deepEqual(
    received.map(({ request }) => [request.motif, request.reach]),
    [
      ['metal', 20],
      ['cut', 80],
    ],
  );
  assert.ok(received.every(({ error }) => !error));
  session.request(cut);
  session.request(metal);
  session.supersede();
  calls[3].resolve({ ...cut, status: 'available' });
  calls[4].reject(new Error('obsolete metal error'));
  await settle();
  assert.equal(received.length, 2);
  session.request(cut);
  calls[5].resolve({ ...cut, status: 'available' });
  await settle();
  assert.equal(received.length, 3);
  session.dispose();
});

test('a role evicted by the native scheduler receives an error and can be read again', async () => {
  const started = [],
    received = [];
  const driver = createScheduledWorkerDriver({
    request: (payload) => new Promise((resolve) => started.push({ payload, resolve })),
    cancel: async () => undefined,
    listen: async () => () => undefined,
  });
  const owner = Symbol('framing');
  const session = createMotifGapsSession(
    {
      request: (payload) => driver.request(payload, owner),
      cancel: () => driver.cancel(owner),
      listen: async () => () => undefined,
    },
    (value, error, request) => received.push({ value, error, request }),
  );
  const cut = { path: '/A', source_sha256: 'a'.repeat(64), motif: 'cut', reach: 20 };
  const metal = { ...cut, motif: 'metal' };
  session.request(cut);
  session.request(metal);
  session.request({ ...cut, reach: 80 });
  await settle();
  assert.equal(started.length, 1, 'the scheduler retains one physical request');
  assert.equal(received.length, 1);
  assert.equal(received[0].request.motif, 'metal');
  assert.equal(received[0].error.code, 'cancelled', 'eviction is reported even though cut was requested later');
  started[0].resolve({ ...cut, status: 'available' });
  await settle();
  assert.equal(received.length, 1, 'the smaller obsolete cut table is ignored');
  assert.equal(started.length, 2);
  assert.equal(started[1].payload.reach, 80);
  started[1].resolve({ ...cut, reach: 80, status: 'available' });
  await settle();
  assert.equal(received[1].value.reach, 80);
  session.request(metal);
  assert.equal(started.length, 3);
  started[2].resolve({ ...metal, status: 'available' });
  await settle();
  assert.equal(received[2].value.motif, 'metal');
  assert.equal(received[2].error, undefined);
  session.dispose();
});
