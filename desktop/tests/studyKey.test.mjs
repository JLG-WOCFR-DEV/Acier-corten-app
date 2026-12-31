import './sourceLoader.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
const { studyKey } = await import('../src/studyKey.ts');

test('two studies of the same run never share a key, and each follows its run', () => {
  const run = { id: 'run-1', current: true };
  for (const read of [run, undefined])
    assert.notEqual(studyKey('stability', '/p', 1, read, 'rev'), studyKey('cycle', '/p', 1, read, 'rev'));
  const key = studyKey('cycle', '/p', 1, run, 'rev');
  assert.equal(studyKey('cycle', '/p', 1, { ...run }, 'rev'), key);
  assert.notEqual(studyKey('cycle', '/p', 1, { ...run, current: false }, 'rev'), key);
  assert.notEqual(studyKey('cycle', '/p', 2, run, 'rev'), key);
});
