import { motifCatalog } from '../src/motifLibrary';
import { filterMotifs, initialLibraryQuery } from '../src/motifLibraryQuery';
import { assertions, button, click, expand, until } from './browserHarness.mjs';
/** Local navigation recipe, intended as a base for the separate installed-app acceptance. */
export async function exerciseJourney() {
  const { fixtureControl: f } = await import('/tests/journey.fixture.tsx');
  const { check, result } = assertions();
  await until(() => document.querySelector('[data-library=f05]'));
  // The first screen shows the atelier collection as the catalogue defines it, not a frozen count.
  const atelier = filterMotifs(motifCatalog.entries, initialLibraryQuery()).length;
  check(
    'motif library is the first screen, with every atelier motif',
    atelier > 0 && document.querySelectorAll('.motif-card').length === atelier,
  );
  await expand('Démonstrations');
  await click('Voir un projet de démonstration');
  await until(() => document.querySelector('.workspace'));
  check('workshop demonstration opens at the motif step', button('Motif').getAttribute('aria-current') === 'step');
  await until(() => document.querySelectorAll('.finding-markers [role=button]').length === 2);
  check(
    'the atelier demonstration retains both finding markers',
    document.querySelectorAll('.finding-markers [role=button]').length === 2,
  );
  await click('3D · masse & contraintes');
  await until(
    () =>
      document.querySelector('.view3d-canvas canvas') ||
      document.querySelector('.view3d-failure,[aria-label="Vue 3D indisponible"]'),
  );
  check(
    '3D opens without a boundary error',
    !!document.querySelector('.view3d-canvas canvas') &&
      !document.querySelector('.view3d-failure,[aria-label="Vue 3D indisponible"]'),
  );
  await click('Planche cotée');
  await until(() => document.querySelector('.view-sheet svg'));
  check(
    'the sheet identifies panel and projection',
    document.querySelector('.sheet-cartouche').textContent.includes('Panneau 1') &&
      document.querySelector('.sheet-cartouche').textContent.includes('1ᵉʳ dièdre'),
  );
  await click('Découpe');
  check('cutting step is selected', button('Découpe').getAttribute('aria-current') === 'step');
  // The findings are listed under the criterion they belong to.
  document.querySelector('[data-verdict-criterion=cutting]').click();
  await until(() => document.querySelectorAll('.finding-list .finding').length === 2);
  check(
    'the two findings are available for review',
    document.body.textContent.includes('Découpes trop proches') && document.body.textContent.includes('Métal fin'),
  );
  await click('Dossier atelier');
  await until(() => document.getElementById('dossier-title'));
  check(
    'workshop dossier opens after cutting',
    document.getElementById('dossier-title').textContent === 'Dossier atelier',
  );
  check(
    'dossier keeps quantities and profile visible',
    document.body.textContent.includes('Quantité') && document.body.textContent.includes('Profil atelier'),
  );
  check(
    'no internal error is displayed',
    !document.querySelector('.view3d-failure,[aria-label="Vue 3D indisponible"]') &&
      !document.body.textContent.includes('Erreur interne'),
  );
  check('no browser or console errors across the full journey', f.errors.length === 0);
  return result({
    scope:
      'actual App, recorded workshop demo: library → motif (two findings) → 3D → sheet → cutting → dossier; native import/export and solver require installed-app acceptance',
  });
}
