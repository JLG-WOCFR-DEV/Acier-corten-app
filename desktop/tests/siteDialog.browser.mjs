import { assertions, button, click, enter, field, until } from './browserHarness.mjs';
export async function exerciseSiteDialog() {
  const { fixtureControl: f } = await import('/tests/siteDialog.fixture.tsx');
  const { check, result } = assertions();
  await click('Open site');
  await until(() => document.querySelector('dialog[open]'));
  const root = () => document.querySelector('.site-dialog');
  check('defaults are explicitly provisional', root().textContent.includes('Valeurs provisoires'));
  const numbers = () => [...root().querySelectorAll('input[type=number]')];
  for (let i = 0; i < 4; i++) {
    const input = numbers()[i],
      original = input.value;
    await enter(input, Number(input.max) + 1);
    check('out of range field ' + i + ' refuses saving', button('Enregistrer le site', root()).disabled);
    await enter(input, original);
  }
  await enter(numbers()[0], 0.8);
  await enter(field('Appuis', root()), 'posts_with_brackets');
  await enter(field('Pattes par bord', root()), 1);
  check('fewer than two brackets refuses saving', button('Enregistrer le site', root()).disabled);
  await enter(field('Pattes par bord', root()), 4);
  await enter(field('Source des valeurs du site', root()), 'Provisional regression data; no Oxymax confirmation');
  await click('Enregistrer le site', root());
  await until(() => f.requests.length === 1);
  check(
    'save uses configure and the expected site and bracket count',
    f.requests[0].operation === 'configure' &&
      f.requests[0].site.wind_pressure_kN_m2 === 0.8 &&
      f.requests[0].site.brackets_per_edge === 4,
  );
  // Closing is disabled while the save is in flight.
  await until(() => !button('Fermer', root())?.disabled, 'save did not finish');
  await click('Fermer', root());
  await click('Open site');
  check(
    'reopening restores the recorded values',
    numbers()[0].value === '0.8' && field('Pattes par bord', root()).value === '4',
  );
  await enter(numbers()[0], 0.9);
  await click('Abandonner la saisie', root());
  check('discard restores the recorded site', numbers()[0].value === '0.8');
  await click('Fermer', root());
  await click('Toggle unsaved');
  await click('Open site');
  await enter(numbers()[0], 0.9);
  check(
    'an unsaved project blocks the save with an explanation',
    button('Enregistrer le site', root()).disabled && root().textContent.includes('Enregistrez ou abandonnez'),
  );
  await click('Fermer', root());
  await click('Toggle unsaved');
  await click('Toggle native');
  await click('Open site');
  await enter(numbers()[0], 0.9);
  check(
    'browser preview blocks recording',
    button('Enregistrer le site', root()).disabled && root().textContent.includes('application installée'),
  );
  await click('Fermer', root());
  check('no browser or console errors', f.errors.length === 0);
  return result({
    scope: 'real SiteDialog with injected configure response, bounds, discard and reopen; no native write',
  });
}
