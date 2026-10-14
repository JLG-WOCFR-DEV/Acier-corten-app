/** Real React component; onCommit is recorded, no native request is sent. */
export async function exerciseCorrectionKeyboard() {
  const { fixtureControl: fixture } = await import('/tests/correctionKeyboard.fixture.tsx');
  const checks = [];
  const check = (name, condition) => {
    if (!condition) throw Error(name);
    checks.push(name);
  };
  const pause = () => new Promise((resolve) => setTimeout(resolve, 10));
  const start = document.querySelector('[aria-label="Départ du pont"]');
  const key = async (value) => {
    start.dispatchEvent(new KeyboardEvent('keydown', { key: value, bubbles: true }));
    await pause();
  };
  const click = async (name) => {
    [...document.querySelectorAll('button')].find((node) => node.textContent === name).click();
    await pause();
  };
  await key('Enter');
  await key('Enter');
  check('double Enter submits the same parameters once', fixture.commits.length === 1);
  await key('ArrowRight');
  await key('Enter');
  check(
    'Enter, arrow, Enter submits distinct positions',
    fixture.commits.length === 2 && fixture.commits[1].start[0] === 11,
  );
  await key('Escape');
  check('Escape does not submit', fixture.commits.length === 2);
  await click('Changer la largeur');
  await key('Enter');
  await key('Enter');
  check('new width rearms once', fixture.commits.length === 3 && fixture.commits[2].width_mm === 9);
  await click('Basculer occupé');
  await key('ArrowRight');
  await key('Enter');
  check('busy blocks submit', fixture.commits.length === 3);
  await click('Basculer occupé');
  await key('Enter');
  check('new position can submit after busy', fixture.commits.length === 4);
  await click('Changer de projet');
  await key('Enter');
  check('new project can submit the same parameters', fixture.commits.length === 5);
  for (let i = 0; i < 10; i++) {
    start.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', shiftKey: true, bubbles: true }));
    await pause();
  }
  await key('Enter');
  const count = fixture.commits.length;
  await key('ArrowRight');
  await key('Enter');
  check('clamped arrow does not submit identical parameters twice', fixture.commits.length === count);
  return {
    passed: checks.length,
    checks,
    native: false,
    scope: 'real CorrectionOverlay in React StrictMode, mocked onCommit',
  };
}
