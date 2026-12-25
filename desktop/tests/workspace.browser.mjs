import { assertions, button, click, enter, expand, field, until } from './browserHarness.mjs';
const box = (selector) => document.querySelector(selector)?.getBoundingClientRect();
const shown = (selector) => (box(selector)?.width ?? 0) > 0;
const zoom = () => document.querySelector('.drawing').dataset.drawingZoom;
const press = (key) =>
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
const pane = (name) => document.querySelector(`.pane-toggle[data-pane="${name}"]`);

/** Runs on tests/journey.fixture.html, at the size of the window: wide, one pane beside the plate, or one over it. */
export async function exerciseWorkspace() {
  const { fixtureControl: f } = await import('/tests/journey.fixture.tsx');
  const { check, result } = assertions();
  const layout = innerWidth >= 1050 ? 'wide' : innerWidth >= 700 ? 'docked' : 'cover';
  await until(() => document.querySelector('.motif-card'));
  await expand('Démonstrations');
  await click('Voir un projet de démonstration');
  await until(() => shown('.workspace'));
  const panes = () => ['.parameters', '.inspection'].filter(shown).length;
  check('no more panes than the window can hold', panes() === { wide: 2, docked: 1, cover: 0 }[layout]);

  if (!shown('.parameters')) {
    pane('parameters').click();
    await until(
      () => document.querySelector('.parameters').contains(document.activeElement),
      'pane opened, not entered',
    );
  }
  await enter(field('Intervalle'), 42);
  field('Intervalle').focus();
  // Below 700 px the header may take half of the height: the page scrolls, and the pane fills it.
  if (layout === 'cover') document.querySelector('.action-pair').scrollIntoView({ block: 'end' });
  const save = [...document.querySelectorAll('.action-pair button')].map((node) => node.getBoundingClientRect());
  check(
    'Enregistrer and Abandonner are in sight while a value waits',
    save.length === 2 && save.every((rect) => rect.top >= 0 && rect.bottom <= innerHeight),
  );
  if (layout !== 'wide') {
    press('Escape');
    await until(() => !shown('.parameters'));
    check('Escape closes the pane and returns to its command', document.activeElement === pane('parameters'));
    pane('parameters').click();
    await until(() => document.activeElement === field('Intervalle'), 'reopening lost the field left there');
    press('Escape');
    await until(() => !shown('.parameters'));
  }

  const drawing = box('.drawing'),
    plate = box('.plate');
  check(
    'the whole plate fits in its area',
    plate.width > 0 && plate.height <= drawing.height && plate.width <= drawing.width,
  );
  await click('Agrandir');
  await click('Agrandir');
  const kept = zoom();
  check('zoom applies', Number(kept) > 1.5);
  await click('Découpe');
  check('the zoom follows to the cutting step', zoom() === kept);
  await click('Planche cotée');
  await until(() => document.querySelector('.view-sheet svg'));
  await click('Dessin 2D');
  await until(() => shown('.drawing') && zoom() === kept, 'zoom lost after the sheet');
  await click('Dossier atelier');
  await until(() => document.getElementById('dossier-title'));
  check('the dossier takes the window', !shown('.parameters') && !shown('.inspection'));
  await click('Bibliothèque');
  await until(() => document.querySelector('.motif-card'));
  check('the library hides the workshop', !shown('.workspace'));
  await click('Projets');
  await click('Motif');
  await until(() => shown('.drawing'));
  await until(() => zoom() === kept, 'zoom lost behind the library');
  if (!shown('.parameters')) pane('parameters').click();
  await until(() => shown('.parameters'));
  check('the typed value waited behind the other screens', field('Intervalle').value === '42');

  // The copy of an earlier session waits for a choice: nothing failed, so nothing may read as a failure.
  const key = Object.keys(localStorage).find((name) => name.startsWith('oxypanel.editing:'));
  const copy = JSON.parse(localStorage.getItem(key));
  await click('Abandonner');
  await until(() => !localStorage.getItem(key), 'the abandoned entry kept its copy');
  check('an abandoned entry is not offered again', !document.querySelector('.settings-recovery'));
  localStorage.setItem(key, JSON.stringify({ ...copy, id: crypto.randomUUID() }));
  await enter(field('Intervalle'), 43);
  const recovery = () => document.querySelector('.settings-recovery');
  await until(() => recovery()?.innerText.includes('Une copie antérieure attend votre choix'));
  check('an earlier copy is a choice, not a failure', !recovery().querySelector('[role=alert]'));
  await click('Abandonner');
  await until(() => !recovery()?.innerText.includes('Une copie antérieure'), 'the notice outlived the entry');

  await click('Découpe');
  if (!shown('.inspection')) pane('inspection').click();
  await until(() => shown('.inspection'));
  if (layout !== 'wide') check('the findings replaced the settings', !shown('.parameters'));
  document.querySelector('[data-verdict-criterion=cutting]').click();
  await until(() => document.querySelector('.finding-list .finding'));
  document.querySelector('.finding-list .finding').click();
  await until(() => document.querySelector('.finding-spot'));
  check('a located finding is in view', shown('.plate') && (layout !== 'cover' || !shown('.inspection')));
  check('the page never scrolls sideways', document.documentElement.scrollWidth <= innerWidth);
  check('no browser or console errors', f.errors.length === 0);
  return result({ layout, scope: 'actual App, recorded demo project; Appliquer needs the installed application' });
}
