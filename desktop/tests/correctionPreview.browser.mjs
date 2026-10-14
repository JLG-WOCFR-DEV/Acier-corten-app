export async function exerciseCorrectionPreviews() {
  const { fixtureControl: f } = await import('/tests/correctionPreview.fixture.tsx');
  const checks = [],
    pause = (ms = 10) => new Promise((resolve) => setTimeout(resolve, ms));
  const check = (name, value) => {
    if (!value) throw Error(name);
    checks.push(name);
  };
  const until = async (read) => {
    for (let i = 0; i < 100; i++) {
      if (read()) return;
      await pause();
    }
    throw Error('Preview did not settle');
  };
  const key = async (value) => {
    document
      .querySelector('[aria-label="Départ du pont"]')
      .dispatchEvent(new KeyboardEvent('keydown', { key: value, bubbles: true }));
    await pause();
  };
  const click = async (name) => {
    [...document.querySelectorAll('button')].find((node) => node.textContent === name).click();
    await pause();
  };
  const values = () => f.previews.filter(Boolean);
  check(
    'four compact icon controls have accessible names',
    ['Agrandir', 'Réduire', 'Déplacer à droite', 'Recentrer'].every((name) =>
      document.querySelector(`button[aria-label="${name}"] svg[aria-hidden="true"]`),
    ),
  );
  await key('ArrowRight');
  await until(() => f.requests.length === 1);
  check(
    'keyboard preview passes through correlated Effect service',
    f.requests[0].payload.operation === 'preview_correction' && !!f.requests[0].id,
  );
  await key('ArrowRight');
  await key('ArrowRight');
  await pause(100);
  check('rapid gestures keep one physical request', f.requests.length === 1);
  f.requests[0].resolve();
  await until(() => f.requests.length === 2);
  check('obsolete response is never drawn', values().length === 0);
  check('latest queued position is used', f.requests[1].payload.parameters.start[0] === 13);
  f.requests[1].resolve();
  await until(() => values().length === 1);
  await click('Basculer occupé');
  await key('ArrowRight');
  await key('ArrowRight');
  await pause(100);
  check('busy preserves last requested preview without dispatch', f.requests.length === 2);
  await click('Basculer occupé');
  await until(() => f.requests.length === 3);
  check('ending busy resumes only the latest gesture', f.requests[2].payload.parameters.start[0] === 15);
  await click('Changer de projet');
  await until(() => f.cancellations.length > 0);
  f.requests[2].resolve();
  await pause(30);
  check('project change cancels own preview and suppresses its late response', values().length === 1);
  await key('ArrowRight');
  await until(() => f.requests.length === 4);
  check('new context targets the new project', f.requests[3].payload.path === '/B');
  await click('Basculer montage');
  f.requests[3].resolve();
  await pause(30);
  check('unmount ignores late preview', values().length === 1);
  await click('Basculer montage');
  await key('ArrowRight');
  await until(() => f.requests.length === 5);
  f.requests[4].resolve();
  await until(() => values().length === 2);
  check('StrictMode remount retains a working scoped service', f.requests[4].id !== f.requests[3].id);
  await key('Enter');
  await key('Enter');
  check('Enter submits once and removes the preview', f.commits.length === 1 && f.previews.at(-1) === null);
  check('no protocol or cleanup failures', f.errors.length === 0);
  return {
    passed: checks.length,
    checks,
    native: false,
    scope:
      'real CorrectionOverlay, shared scheduler, correlated Effect service and React StrictMode; native responses injected',
  };
}
