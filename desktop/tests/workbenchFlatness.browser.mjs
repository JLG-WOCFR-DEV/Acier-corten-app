import { assertions, click, until } from './browserHarness.mjs';
export async function exerciseWorkbenchFlatness() {
  const { fixtureControl: f } = await import('/tests/workbenchFlatness.fixture.tsx');
  const { check, result } = assertions();
  await until(() => document.querySelector('.flatness-indicators'));
  const block = () => document.querySelector('.flatness-indicators');
  check(
    'flatness opens automatically for an alert',
    block().open && block().querySelectorAll('.is-alert').length === 1,
  );
  check(
    'the alert keeps its provisional qualification',
    block().textContent.includes('Ordres de grandeur provisoires'),
  );
  await click('Toggle flatness alert');
  check(
    'a panel without an alert starts collapsed',
    !block().open && block().querySelectorAll('.is-alert').length === 0,
  );
  await click('Toggle flatness alert');
  check('a new alert reopens the disclosure', block().open);
  const occlusion = document.querySelector('.occlusion-line');
  check(
    'occlusion reads square on first, then the side angles, with its limits',
    occlusion?.textContent.startsWith('Occulte 62 % de face, 69 % à 30°, 73 % à 45°, 82 % à 60°') &&
      occlusion.textContent.includes('sans cadre, poteaux'),
  );
  check('no browser or console errors', f.errors.length === 0);
  return result({
    scope: 'real WorkbenchPreview flatness disclosure; provisional synthetic data, no mechanical calculation',
  });
}
