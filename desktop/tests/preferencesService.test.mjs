import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createPreferencesStore } from '../src/services/preferencesStore.ts';
import { ApplicationServiceError } from '../src/services/applicationErrors.ts';
import { parseError } from '../src/actionableError.ts';
import { writeNameDraft, clearNameDraft, readNameDraft } from '../src/variantNameDraft.ts';
import { loadThemePreference, saveThemePreference } from '../src/shellContract.ts';

function fixture() {
  const values = new Map(),
    calls = [],
    area = {};
  const driver = {
    get: (key) => {
      calls.push(['get', key]);
      return values.get(key) ?? null;
    },
    set: (key, value) => {
      calls.push(['set', key, value]);
      values.set(key, value);
    },
    remove: (key) => {
      calls.push(['remove', key]);
      values.delete(key);
    },
    matchesArea: (input) => input === area,
  };
  return { values, calls, driver, area, store: createPreferencesStore(driver) };
}

test('synchronous Effect storage keeps raw copies unchanged and performs each write/removal once', () => {
  const f = fixture(),
    raw = '{"schema_version":1,"name":"Été\\nCorten","unknown":{"preserved":true}}';
  f.store.setItem('draft', raw);
  assert.equal(f.store.getItem('draft'), raw);
  assert.equal(f.store.matchesArea(f.area), true);
  assert.equal(f.store.matchesArea(null), false);
  f.store.removeItem('draft');
  assert.equal(f.store.getItem('draft'), null);
  assert.equal(f.calls.filter((c) => c[0] === 'set').length, 1);
  assert.equal(f.calls.filter((c) => c[0] === 'remove').length, 1);
});

test('storage rejection is actionable, does not retry or expose its raw cause, and optional theme keeps rendering', () => {
  const calls = [];
  const driver = {
    get: () => {
      calls.push('get');
      throw new Error('private secret path');
    },
    set: () => {
      calls.push('set');
      throw { name: 'QuotaExceededError', message: 'private body' };
    },
    remove: () => {
      calls.push('remove');
      throw Error('private cause');
    },
    matchesArea: () => false,
  };
  const store = createPreferencesStore(driver);
  assert.throws(
    () => store.getItem('draft'),
    (e) => e instanceof ApplicationServiceError && e.code === 'storage_unavailable' && !String(e).includes('private'),
  );
  assert.throws(
    () => store.setItem('draft', 'kept'),
    (e) => parseError(e).code === 'storage_quota',
  );
  assert.throws(() => store.removeItem('draft'), ApplicationServiceError);
  assert.deepEqual(calls, ['get', 'set', 'remove']);
  assert.equal(loadThemePreference(store), 'system');
  assert.equal(saveThemePreference(store, 'dark'), false);
});

test('unexpected read/event responses and invalid keys are refused before domain use or a write', () => {
  const f = fixture();
  f.driver.get = () => ({ private: 'untrusted' });
  f.driver.matchesArea = () => 1;
  const store = createPreferencesStore(f.driver);
  assert.throws(
    () => store.getItem('draft'),
    (e) => e.code === 'storage_contract',
  );
  assert.throws(() => store.matchesArea(f.area), ApplicationServiceError);
  assert.throws(() => store.setItem('', 'value'), ApplicationServiceError);
  assert.throws(() => store.setItem('draft', 3), ApplicationServiceError);
  assert.equal(f.calls.length, 0);
});

test('variant-name recovery retains cross-window conflicts and never clears a newer copy through the adapter', () => {
  const f = fixture(),
    study = {
      id: 'study-1',
      name: 'Essai',
      panel: 1,
      identity: { version: 2 },
      variants: [{ index: 1, thickness_mm: 3, name: 'Tôle A' }],
    },
    values = { name: 'Réglage', variants: { 1: 'Tôle B' } };
  const raw = writeNameDraft(f.store, 'draft', null, study, values);
  assert.deepEqual(readNameDraft(raw, study.id).values, values);
  f.values.set('draft', 'newer copy');
  assert.throws(() => writeNameDraft(f.store, 'draft', raw, study, values), /autre fenêtre/);
  assert.equal(clearNameDraft(f.store, 'draft', raw), false);
  assert.equal(f.values.get('draft'), 'newer copy');
  assert.equal(f.calls.filter((c) => c[0] === 'set').length, 1);
  assert.equal(f.calls.filter((c) => c[0] === 'remove').length, 0);
});
