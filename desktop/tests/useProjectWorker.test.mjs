import './sourceLoader.mjs';
import assert from 'node:assert/strict';
const { test } = await import('node:test');
const { createProjectWorkerCallbacks } = await import('../src/hooks/useProjectWorker.ts');
function fixture(overrides = {}) {
  const state = { messages: [] },
    calls = [];
  const input = {
    native: true,
    project: {
      data: { path: '/A', journal_context_sha256: 'a'.repeat(64) },
      latest() {
        return this.data;
      },
      capture: () => 'context',
      matches: () => true,
      refreshMetadata: () => true,
    },
    adopt: (...args) => {
      calls.push(args);
      return true;
    },
    ...overrides,
  };
  for (const field of ['Error', 'Messages', 'UnconfirmedProject', 'Proposal', 'LivePreview', 'RecoveryPath'])
    input['set' + field] = (value) => {
      const key = field[0].toLowerCase() + field.slice(1);
      state[key] = typeof value === 'function' ? value(state[key]) : value;
    };
  const callbacks = createProjectWorkerCallbacks(input, {
    setProgressLine: (value) => (state.progressLine = value),
    setCurrentOperation: (value) => (state.operation = value),
    setManagedCreationInterrupted: (value) => (state.interrupted = value),
  });
  return { callbacks, input, state, calls };
}
test('worker callbacks capture the current project and prepare an existing journal context', () => {
  const f = fixture();
  assert.equal(f.callbacks.capture(), 'context');
  assert.equal(f.callbacks.current('context'), true);
  const request = { operation: 'configure', path: '/A' };
  assert.equal(f.callbacks.prepare(request).expected_context, 'a'.repeat(64));
  f.callbacks.start(request);
  assert.equal(f.state.operation, 'configure');
  assert.equal(f.state.error, '');
  assert.deepEqual(f.state.messages, []);
});
test('a request chained after a mutation carries the journal context adopted before the next render', () => {
  const f = fixture();
  const rendered = f.input.project.data;
  const adopted = { path: '/A', journal_context_sha256: 'b'.repeat(64) };
  // useProject updates its ref on adoption; the rendered `data` field stays stale until React renders.
  f.input.project.latest = () => adopted;
  assert.equal(rendered.journal_context_sha256, 'a'.repeat(64));
  assert.equal(f.callbacks.prepare({ operation: 'analyze', path: '/A' }).expected_context, 'b'.repeat(64));
});
test('an accepted action says how it ended, a refused or unlisted one does not', () => {
  const f = fixture();
  const end = (operation, response = { project: {} }) => {
    f.callbacks.start({ operation });
    f.callbacks.result(response, { operation }, 'captured');
    return f.state.messages;
  };
  assert.deepEqual(end('configure'), ['Réglages enregistrés.']);
  assert.deepEqual(end('analyze'), ['Analyse terminée.']);
  assert.deepEqual(end('list_drafts', {}), []);
  const refused = fixture({ adopt: () => false });
  refused.callbacks.start({ operation: 'configure' });
  refused.callbacks.result({ project: {} }, { operation: 'configure' }, 'captured');
  assert.deepEqual(refused.state.messages, []);
});
test('an answer that only names its project never replaces the open one', () => {
  const f = fixture();
  f.callbacks.result(
    { kind: 'SupplierQuestions', project: 'Terrasse' },
    { operation: 'supplier_questions' },
    'captured',
  );
  assert.deepEqual(f.calls, []);
  f.callbacks.result({ project: { name: 'Terrasse' } }, { operation: 'open_project' }, 'captured');
  assert.equal(f.calls.length, 1);
});
test('refused snapshot adoption preserves the editable copy and reports why it was retained', () => {
  const f = fixture({ adopt: () => false });
  assert.equal(f.callbacks.result({ project: {} }, { operation: 'open_project' }, 'captured'), false);
  assert.match(f.state.error, /saisie modifiée/);
});
test('sidecar metadata refresh preserves its dedicated adoption path and invalidates old previews', () => {
  const f = fixture();
  const snapshot = { project: {} };
  const seen = [];
  f.input.project.refreshMetadata = (...args) => {
    seen.push(args);
    return true;
  };
  f.callbacks.result({ project_snapshot: snapshot }, { operation: 'save_workshop_profile' }, 'captured');
  assert.deepEqual(seen, [[snapshot, 'captured']]);
  assert.deepEqual(f.calls, []);
  assert.equal(f.state.proposal, null);
  assert.equal(f.state.livePreview, null);
  f.input.project.refreshMetadata = () => false;
  f.callbacks.result({ project_snapshot: snapshot }, { operation: 'save_dossier_inputs' }, 'captured');
  assert.equal(f.state.unconfirmedProject, true);
  assert.match(f.state.error, /saisie reste conservée/);
});
test('cancelled calculations keep an explicit interruption message and progress remains bounded', () => {
  const f = fixture();
  f.callbacks.result(
    { runs: [{ panel: 2, execution_status: 'cancelled' }] },
    { operation: 'calculate', panel: 2 },
    null,
  );
  assert.match(f.state.messages[0], /Calcul interrompu/);
  for (let index = 0; index < 40; index++) f.callbacks.progress({ message: 'step ' + index });
  assert.equal(f.state.messages.length, 31);
  assert.equal(f.state.messages.at(-1), 'step 39');
  // A step is told apart from an end, which alone is announced.
  assert.equal(f.state.progressLine, 'step 39');
});
test('creation errors retain recovery paths while journal conflicts do not claim an interrupted creation', () => {
  const f = fixture();
  f.callbacks.error('worker stopped', { operation: 'duplicate_project', destination: '/copy' });
  assert.equal(f.state.interrupted, true);
  assert.equal(f.state.recoveryPath, '/copy');
  assert.equal(f.state.error, 'worker stopped');
  f.callbacks.error(JSON.stringify({ kind: 'worker_error', code: 'review_journal_conflict', message: 'conflict' }), {
    operation: 'duplicate_project',
    path: '/A',
  });
  assert.equal(f.state.interrupted, false);
  assert.equal(f.state.recoveryPath, '/A');
});

test('mutating project operations cancel a stale running calculation, read-only or refused updates do not', () => {
  let cancelled = 0;
  const f = fixture();
  const callbacks = createProjectWorkerCallbacks(f.input, {
    setCurrentOperation: (value) => (f.state.operation = value),
    setManagedCreationInterrupted: (value) => (f.state.interrupted = value),
    cancelStaleCalculation: () => {
      cancelled += 1;
    },
  });
  callbacks.result({ project: {} }, { operation: 'analyze' }, 'captured');
  assert.equal(cancelled, 0);
  callbacks.result({ project: {} }, { operation: 'configure' }, 'captured');
  assert.equal(cancelled, 1);
  callbacks.result({ project: {} }, { operation: 'apply_correction' }, 'captured');
  assert.equal(cancelled, 2);

  // Refused adoption must not cancel the running calculation.
  const refused = fixture({ adopt: () => false });
  let refusedCancel = 0;
  const refusedCallbacks = createProjectWorkerCallbacks(refused.input, {
    setCurrentOperation: () => {},
    setManagedCreationInterrupted: () => {},
    cancelStaleCalculation: () => {
      refusedCancel += 1;
    },
  });
  assert.equal(refusedCallbacks.result({ project: {} }, { operation: 'configure' }, 'captured'), false);
  assert.equal(refusedCancel, 0);
});

test('a running search shows its best candidate as a preview, never as a proposal, and clears it when it ends', () => {
  const preview = { purpose: 'screening_not_verified', panel: 1, preview_svg: '<svg/>' };
  const payload = { operation: 'search_reinforcements', panel: 1 };
  const progress = { stage: 'search_reinforcements', message: 'Meilleure piste provisoire affichée' };
  for (const end of [
    (callbacks) => callbacks.result({ id: 'proposal-1' }, payload, 'captured'),
    (callbacks) => callbacks.error({ code: 'cancelled', message: 'Opération annulée' }, payload),
  ]) {
    const f = fixture();
    f.callbacks.progress({ ...progress, search_preview: preview });
    assert.equal(f.state.livePreview, preview);
    assert.equal(f.state.proposal, undefined, 'nothing to apply');
    f.callbacks.progress({ ...progress, message: 'Vérification' });
    assert.equal(f.state.livePreview, preview, 'a plain message keeps it');
    f.callbacks.progress({ ...progress, search_preview: null });
    assert.equal(f.state.livePreview, null, 'the search went back to the original');
    f.callbacks.progress({ ...progress, search_preview: preview });
    end(f.callbacks);
    assert.equal(f.state.livePreview, null);
  }
});
