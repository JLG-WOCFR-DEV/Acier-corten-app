import assert from 'node:assert/strict';
import test from 'node:test';
import { readDisplayScale, displayViewport } from '../src/displayScale.ts';

test('stored display scale accepts supported choices and refuses arbitrary or corrupted style values', () => {
  for (const value of ['1', '1.25', '1.5', '1.75', '2']) assert.equal(readDisplayScale(value), Number(value));
  for (const value of [null, '', '0', '-1', '4', 'NaN', '2px', '2;display:none'])
    assert.equal(readDisplayScale(value), 1);
});
test('4K display at 200 percent keeps a logical workspace comparable to a full HD screen', () => {
  assert.deepEqual(displayViewport(3840, 2160, 2), { width: 1920, height: 1080 });
  assert.deepEqual(displayViewport(1280, 720, 2), { width: 640, height: 360 });
});
