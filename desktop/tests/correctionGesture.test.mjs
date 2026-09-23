import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createQueue,enqueue,finishDrag,gestureContext,invalidate,nudge,settle} from '../src/correctionGesture.ts';

test('a late preview is dropped when the gesture, tool or panel changes', () => {
  const queue = createQueue(gestureContext('/projet', 1, 'bridge'));
  const sent = enqueue(queue, queue.context, {width_mm: 8});
  assert.equal(sent.send.width_mm, 8);
  const cancelled = invalidate(sent.queue);
  const late = settle(cancelled, sent.queue.generation);
  assert.equal(late.accept, false);
  assert.equal(late.send, null);
  const other = enqueue(sent.queue, gestureContext('/projet', 2, 'bridge'), {width_mm: 4});
  assert.equal(other.send.width_mm, 4);
  assert.notEqual(other.queue.generation, sent.queue.generation);
});

test('moves coalesce to one running request and one waiting request', () => {
  let queue = createQueue('a');
  const first = enqueue(queue, 'a', 1);
  const second = enqueue(first.queue, 'a', 2);
  const third = enqueue(second.queue, 'a', 3);
  assert.equal(second.send, null);
  assert.equal(third.queue.pending, 3);
  const done = settle(third.queue, third.queue.generation);
  assert.equal(done.accept, true);
  assert.equal(done.send, 3);
  assert.equal(done.queue.pending, null);
  assert.equal(done.queue.inflight, true);
});

test('one drag commits once, and a cancelled or outside gesture does not', () => {
  assert.equal(finishDrag(false, true), 'commit');
  assert.equal(finishDrag(true, true), 'drop');
  assert.equal(finishDrag(false, false), 'drop');
});

test('arrow keys nudge one millimetre in SVG coordinates and stay inside the panel', () => {
  assert.deepEqual(nudge({x: 10, y: 10}, 'ArrowUp', 1, 100, 80), {x: 10, y: 9});
  assert.deepEqual(nudge({x: 0, y: 0}, 'ArrowLeft', 10, 100, 80), {x: 0, y: 0});
  assert.deepEqual(nudge({x: 99, y: 80}, 'ArrowRight', 10, 100, 80), {x: 100, y: 80});
  assert.equal(nudge({x: 1, y: 1}, 'Enter', 1, 100, 80), null);
});
