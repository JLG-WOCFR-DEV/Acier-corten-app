import {test} from 'node:test';
import assert from 'node:assert/strict';
import {currentDebug,formatDebug,pushDebug,recordDebug,resetDebug,subscribeDebug} from '../src/debugLog.ts';

test('the debug trace keeps the failure text and drops the oldest lines', () => {
  const rows = pushDebug([], 'error', 'propose_correction : La proposition ne change pas le motif', '2026-09-22T21:00:00.000Z');
  assert.match(formatDebug(rows), /error propose_correction : La proposition ne change pas le motif/);
  let full = [];
  for (let index = 0; index < 90; index++) full = pushDebug(full, 'info', `ligne ${index}`, '2026-09-22T21:00:00.000Z');
  assert.equal(full.length, 80);
  assert.equal(full[0].text, 'ligne 10');
});

test('recorded events reach a subscriber', () => {
  resetDebug();
  const seen = [];
  const stop = subscribeDebug(events => seen.push(events.length));
  recordDebug('graphics', 'Rendu NVIDIA');
  assert.match(currentDebug().at(-1).text, /Rendu NVIDIA/);
  stop();
  recordDebug('info', 'après arrêt');
  assert.deepEqual(seen, [0, 1]);
});
