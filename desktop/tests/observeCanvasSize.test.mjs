import test from 'node:test';
import assert from 'node:assert/strict';
import { observeCanvasSize } from '../src/view3d/observeCanvasSize.ts';

test('canvas sizing coalesces layout notifications, skips hidden and unchanged hosts, and cancels on unmount', (t) => {
  let notify;
  let disconnected = false;
  let id = 0;
  const frames = new Map();
  function replace(name, value) {
    const previous = Object.getOwnPropertyDescriptor(globalThis, name);
    Object.defineProperty(globalThis, name, { configurable: true, value });
    t.after(() => previous ? Object.defineProperty(globalThis, name, previous) : delete globalThis[name]);
  }
  replace('requestAnimationFrame', (fn) => { frames.set(++id, fn); return id; });
  replace('cancelAnimationFrame', (frame) => frames.delete(frame));
  class Observer {
    constructor(callback) { notify = callback; }
    observe() {}
    disconnect() { disconnected = true; }
  }
  replace('ResizeObserver', Observer);
  function frame() {
    const work = [...frames.values()];
    frames.clear();
    work.forEach((callback) => callback());
  }
  const host = { clientWidth: 0, clientHeight: 0 };
  const sizes = [];
  const stop = observeCanvasSize(host, (...size) => sizes.push(size));
  assert.deepEqual(sizes, []);
  Object.assign(host, { clientWidth: 800, clientHeight: 450 });
  notify(); notify();
  assert.equal(frames.size, 1);
  assert.deepEqual(sizes, []);
  frame();
  notify(); frame();
  assert.deepEqual(sizes, [[800, 450, 1]]);
  host.clientHeight = 0;
  notify(); frame();
  host.clientHeight = 450;
  notify(); frame();
  assert.equal(sizes.length, 2);
  host.clientWidth = 900;
  notify(); stop(); frame();
  assert.ok(disconnected);
  assert.deepEqual(sizes, [[800, 450, 1], [800, 450, 1]]);
});

test('canvas sizing caps devicePixelRatio according to maxPixelRatio', (t) => {
  let notify;
  let id = 0;
  const frames = new Map();
  function replace(name, value) {
    const previous = Object.getOwnPropertyDescriptor(globalThis, name);
    Object.defineProperty(globalThis, name, { configurable: true, value });
    t.after(() => previous ? Object.defineProperty(globalThis, name, previous) : delete globalThis[name]);
  }
  replace('devicePixelRatio', 3);
  replace('requestAnimationFrame', (fn) => { frames.set(++id, fn); return id; });
  replace('cancelAnimationFrame', (frame) => frames.delete(frame));
  class Observer {
    constructor(callback) { notify = callback; }
    observe() {}
    disconnect() {}
  }
  replace('ResizeObserver', Observer);
  function frame() {
    const work = [...frames.values()];
    frames.clear();
    work.forEach((callback) => callback());
  }
  const host = { clientWidth: 640, clientHeight: 360 };
  const sizes = [];
  let cap = 1;
  const stop = observeCanvasSize(host, (...size) => sizes.push(size), () => cap);
  assert.deepEqual(sizes, [[640, 360, 1]]);
  cap = 2;
  notify();
  frame();
  assert.deepEqual(sizes, [[640, 360, 1], [640, 360, 2]]);
  stop();
});
