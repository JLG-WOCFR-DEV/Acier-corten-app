import './sourceLoader.mjs';
import assert from 'node:assert/strict';
const { test } = await import('node:test');
const { requestProjectScene, resetSceneAttempt } = await import('../src/hooks/useProjectScene.ts');
const { displayedScene } = await import('../src/sessionState.ts');
import { snapshot } from './modelFixture.mjs';
function fixture() {
  const calls = [],
    state = {},
    requests = { attempted: { current: '' }, sceneRequest: { current: '' } };
  const input = {
    native: true,
    data: snapshot(),
    mode: 'geometry',
    view: '3d',
    panel: 1,
    sceneRun: null,
    busy: false,
    sceneKey: 'A',
    perform: (payload) => new Promise((resolve) => calls.push({ payload, resolve })),
  };
  const sinks = {
    setScene: (value) => (state.scene = value),
    setSceneError: (value) => (state.error = value),
    setFailedSceneKey: (value) => (state.failed = value),
  };
  return {
    calls,
    state,
    requests,
    input,
    run: (changes) => requestProjectScene({ ...input, ...changes }, requests, sinks),
  };
}
const settle = () => Promise.resolve();
test('a stable scene key is read once and its response belongs to that exact selection', async () => {
  const f = fixture();
  f.run();
  f.run();
  assert.equal(f.calls.length, 1);
  assert.deepEqual(f.calls[0].payload, { operation: 'view_3d', path: f.input.data.path, panel: 1, run_id: null });
  f.calls[0].resolve({ kind: 'geometry' });
  await settle();
  assert.equal(f.state.scene.key, 'A');
  assert.equal(displayedScene(f.state.scene, 'B'), null);
});
test('a busy new selection invalidates the old response before issuing its own read', async () => {
  const f = fixture();
  f.run();
  f.run({ sceneKey: 'B', panel: 2, busy: true });
  f.calls[0].resolve({ old: true });
  await settle();
  assert.equal(f.state.scene, undefined);
  f.run({ sceneKey: 'B', panel: 2 });
  assert.equal(f.calls.length, 2);
  f.calls[1].resolve({ panel: 2 });
  await settle();
  assert.equal(f.state.scene.data.panel, 2);
});
test('failed native reads are retried explicitly and never during an active operation', async () => {
  const f = fixture();
  f.run();
  f.calls[0].resolve(undefined);
  await settle();
  assert.equal(f.state.failed, 'A');
  assert.match(f.state.error, /indisponible/);
  f.run();
  assert.equal(f.calls.length, 1);
  assert.equal(resetSceneAttempt(true, f.requests.attempted), false);
  assert.equal(f.requests.attempted.current, 'A');
  assert.equal(resetSceneAttempt(false, f.requests.attempted), true);
  f.run();
  assert.equal(f.calls.length, 2);
  f.calls[1].resolve({ recovered: true });
  await settle();
  assert.equal(f.state.scene.data.recovered, true);
  assert.equal(f.state.failed, '');
});
test('2D and stale projects do not read and browser demos use only their recorded scene', () => {
  const f = fixture();
  f.run({ view: '2d' });
  assert.equal(f.calls.length, 0);
  f.input.data.project.active_revision = null;
  f.run();
  assert.equal(f.calls.length, 0);
  assert.match(f.state.error, /Analy/);
  const demo = fixture();
  demo.input.data.preview_3d = { 'geometry-1': { recorded: true } };
  demo.run({ native: false });
  assert.equal(demo.calls.length, 0);
  assert.equal(demo.state.scene.data.recorded, true);
  demo.run({ native: false, sceneKey: 'B', panel: 2 });
  assert.match(demo.state.error, /démonstration ne contient pas/);
});
test('unfinished result selections cannot supply a stress map', () => {
  for (const execution_status of ['cancelled', 'failed', 'running']) {
    const f = fixture();
    f.run({ mode: 'results', sceneRun: { id: 'run', execution_status } });
    assert.equal(f.calls.length, 0);
  }
});
