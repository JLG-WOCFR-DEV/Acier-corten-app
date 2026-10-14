export async function exerciseWorkbenchEffect() {
  const { fixtureControl: f, snapshot } = await import('/tests/workbenchEffect.fixture.tsx');
  const pause = () => new Promise((resolve) => setTimeout(resolve, 60));
  const checks = [];
  const check = (name, condition) => {
    if (!condition) throw Error(name);
    checks.push(name);
  };
  const button = (name) => [...document.querySelectorAll('button')].find((b) => b.textContent === name);
  const text = (id) => document.getElementById(id)?.textContent;
  const input = () => document.querySelector('[aria-label="Épaisseur de la copie"]');
  const resolveListeners = () => {
    for (const l of f.listeners)
      l.resolve(() => {
        l.stopped = true;
      });
  };
  const progressFrame = (request, message = 'one') => ({
    protocol_version: 1,
    request_id: request.id,
    operation: request.payload.operation,
    data: { stage: request.payload.operation, message },
  });
  check('real React harness ready', !!input());
  // Layer initialization is asynchronous; wait for the physical subscribe
  // calls before resolving their deliberately deferred acquisitions.
  await pause();
  resolveListeners();
  await pause();
  check('StrictMode late listener cleaned up', f.listeners.filter((l) => !l.stopped).length === 1);
  button('Charger A').click();
  button('Charger A').click();
  await pause();
  check('same-tick double launch invokes once', f.requests.length === 1);
  check('pending request stays busy', text('worker-busy') === 'occupé');
  for (const l of f.listeners) l.receive(progressFrame(f.requests[0]));
  await pause();
  check('one live listener delivers one event', text('progress-count') === '1');
  button('Sélectionner B localement').click();
  await pause();
  for (const l of f.listeners) l.receive(progressFrame(f.requests[0], 'late progress A'));
  await pause();
  check('progress from A is ignored after selecting B', text('progress-count') === '1');
  f.requests[0].resolve(snapshot('A', 4));
  await pause();
  check('late A does not replace B', text('project-path') === 'B');
  check('completed stale request unlocks transport', text('worker-busy') === 'libre');
  button('Charger A').click();
  await pause();
  f.failNextCancel = true;
  button('Demander l’annulation').click();
  await pause();
  check(
    'native cancel refusal reaches the caller',
    document.querySelector('[role="alert"]').textContent.includes('worker_cancel'),
  );
  check('cancel refusal keeps the pending operation busy', text('worker-busy') === 'occupé' && f.cancellations === 1);
  check('cancel refusal does not claim a confirmed signal', !text('cancel-message'));
  button('Demander l’annulation').click();
  await pause();
  check(
    'explicit cancel retry uses the same request ID',
    f.cancellationIds.length === 2 && f.cancellationIds.every((id) => id === f.requests[1].id),
  );
  check(
    'signal acknowledgement still waits for completion',
    text('worker-busy') === 'occupé' && text('cancel-message').includes('demandée'),
  );
  document.getElementById('toggle-session').click();
  await pause();
  check('close does not duplicate an acknowledged cancel request', f.cancellations === 2);
  f.requests[1].resolve(snapshot('A', 4));
  await pause();
  check('late result does not restore closed session', !input());
  document.getElementById('toggle-session').click();
  await pause();
  resolveListeners();
  await pause();
  check('remount has one active listener', f.listeners.filter((l) => !l.stopped).length === 1);
  button('Charger A').click();
  await pause();
  check('each physical request has a distinct ID', new Set(f.requests.map((r) => r.id)).size === 3);
  for (const l of f.listeners) l.receive(progressFrame(f.requests[0], 'old request after remount'));
  await pause();
  check('old request progress cannot enter the remounted session', text('progress-count') === '0');
  const n = input();
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(n, '7');
  n.dispatchEvent(new Event('input', { bubbles: true }));
  await pause();
  f.requests[2].resolve(snapshot('A', 4));
  await pause();
  check('edit during response remains in real hook', input().value === '7');
  check('edit remains unsaved', text('draft-state') === 'non enregistrée');
  document.getElementById('toggle-session').click();
  await pause();
  resolveListeners();
  await pause();
  check(
    'all resolved subscriptions removed on close',
    f.listeners.every((l) => l.stopped),
  );
  document.getElementById('toggle-session').click();
  await pause();
  resolveListeners();
  await pause();
  check('Effect cleanup has no errors', f.cleanupErrors.length === 0);
  check('correlated protocol has no unexpected errors', f.protocolErrors.length === 0);
  return {
    passed: checks.length,
    checks,
    native: false,
    scope:
      'real useWorker/useProject with Effect ManagedRuntime and correlated native envelopes in React StrictMode, deferred physical driver',
  };
}
