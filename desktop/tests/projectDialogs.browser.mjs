import { assertions, button, click, until } from './browserHarness.mjs';
/** Run in a fresh fixture page: React caches lazy imports after the first opening. */
export async function exerciseProjectDialogs() {
  const { fixtureControl: f } = await import('/tests/projectDialogs.fixture.tsx');
  const { check, result } = assertions();
  for (const [command, title, fallback] of [
    ['Open lazy site', 'site-title', 'Chargement du site et de la pose…'],
    ['Open lazy workshop', 'workshop-title', 'Chargement du profil atelier…'],
  ]) {
    await click(command);
    await until(() => document.getElementById(title)?.closest('dialog')?.open);
    check('lazy dialog opens: ' + title, !!document.getElementById(title));
    check('Suspense fallback was committed: ' + title, f.statuses.includes(fallback));
    check(
      'loading fallback disappears after chunk resolution: ' + title,
      ![...document.querySelectorAll('[role=status]')].some((node) => node.textContent === fallback),
    );
    // The workshop dialog keeps closing disabled while it reads the profile.
    await until(() => button('Fermer') && !button('Fermer').disabled, 'dialog stayed busy');
    await click('Fermer');
    check('dialog closes after loading: ' + title, !document.getElementById(title));
  }
  check('only the workshop read was dispatched', f.requests.join(',') === 'load_workshop_profile');
  check('no browser or console errors during lazy imports', f.errors.length === 0);
  return result({
    scope: 'real ProjectDialogs lazy SiteDialog/WorkshopProfile imports and Suspense fallbacks; profile read simulated',
  });
}
