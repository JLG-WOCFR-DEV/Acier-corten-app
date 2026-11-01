import { test } from 'node:test';
import assert from 'node:assert/strict';
import { projectRecoveryOffers } from '../src/projectRecovery.ts';

test('creation recovery remains available with a native driver that rejects overlapping requests', async () => {
  let active = false;
  const calls = [];
  const creation = { path: '/owned', creation: { state: 'prepared', can_finish: true } };
  const offers = await projectRecoveryOffers(
    '/owned',
    async (request) => {
      assert.equal(active, false, 'native driver has one request slot');
      active = true;
      calls.push(request.operation);
      await new Promise((resolve) => setImmediate(resolve));
      active = false;
      if (request.operation === 'inspect_journal_recovery') throw Error('Project file absent');
      return creation;
    },
    () => true,
  );
  assert.deepEqual(calls, ['inspect_journal_recovery', 'inspect_project_creation']);
  assert.deepEqual(offers, { repair: null, creation });
});

test('a valid project repair takes priority over its historical creation receipt', async () => {
  const repair = { path: '/owned', recovery: { state: 'needed', can_current: true } };
  const calls = [];
  const offers = await projectRecoveryOffers(
    '/owned',
    async (request) => {
      calls.push(request.operation);
      return repair;
    },
    () => true,
  );
  assert.deepEqual(calls, ['inspect_journal_recovery']);
  assert.deepEqual(offers, { repair, creation: null });
});

test('a changed screen context stops further recovery reads', async () => {
  let current = true;
  let calls = 0;
  const offers = await projectRecoveryOffers(
    '/old',
    async () => {
      calls++;
      current = false;
      return { path: '/old', recovery: null };
    },
    () => current,
  );
  assert.equal(calls, 1);
  assert.deepEqual(offers, { repair: null, creation: null });
});

test('the published creation of the open project is not offered after a failed action on it', async () => {
  const published = { path: '/owned', creation: { state: 'published', can_finish: false, can_abandon: false } };
  const read = async (request) =>
    request.operation === 'inspect_journal_recovery' ? { path: '/owned', recovery: null } : published;
  assert.deepEqual(await projectRecoveryOffers('/owned', read, () => true, '/owned'), { repair: null, creation: null });
  // Another project's published creation can still be opened from the notice.
  assert.deepEqual(await projectRecoveryOffers('/owned', read, () => true, '/other'), {
    repair: null,
    creation: published,
  });
});
