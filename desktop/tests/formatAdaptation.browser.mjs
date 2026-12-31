import { assertions, button, click, enter, until } from './browserHarness.mjs';
/** Runs on tests/formatAdaptation.fixture.html, with a simulated engine. */
export async function exerciseFormatAdaptation() {
  const { fixtureControl: f } = await import('/tests/formatAdaptation.fixture.tsx');
  const { check, result } = assertions();
  button('Open format').focus();
  await click('Open format');
  await until(() => document.querySelector('.format-dialog'));
  const dialog = () => document.querySelector('.format-dialog'),
    status = () => dialog().querySelector('#format-status').textContent,
    prepare = () => button('Préparer l’aperçu', dialog());
  check('the format of the project is not a target', prepare().disabled && status().includes('format différent'));

  const formats = dialog().querySelector('.format-target select');
  await enter(formats, '914.4x1828.8');
  check('the 36 × 72 in format fills both dimensions', !prepare().disabled && status().includes('rien n’est modifié'));
  await click('Préparer l’aperçu', dialog());
  await until(() => dialog().querySelector('.format-preview'));
  check('the first request lets the engine find the fixed elements', !('locks' in f.requests[0]));
  check('a copy without new finding says nothing more', !dialog().querySelector('.new-findings'));
  check('both formats are dimensioned', dialog().querySelectorAll('.format-plates figcaption').length === 2);
  const [before, after] = [...dialog().querySelectorAll('.format-plate')].map((node) => node.clientWidth);
  check('both plates share one scale', Math.abs(after / before - 914.4 / 900) < 0.01);
  check(
    'the hole keeps its edge distance',
    dialog().querySelector('.format-locks li').textContent.includes('gauche 20 mm'),
  );

  await enter(formats, '900x1800');
  check('going back to the format of the project cannot be applied', prepare().disabled);
  await enter(dialog().querySelector('[aria-label="Largeur mm"]'), 500);
  check('a change asks for a new preview', status().includes('préparez de nouveau'));
  await enter(dialog().querySelector('.junction-rect input'), 700);
  dialog().querySelector('details').open = true;
  await click('Fixer cette zone', dialog());
  await enter(dialog().querySelectorAll('.format-locks li')[1].querySelector('select'), 'left');
  await click('Préparer l’aperçu', dialog());
  await until(() => dialog().querySelector('.format-position'));
  check(
    'an element out of the format asks for its place',
    dialog().querySelector('[role=alert]').textContent.includes('Sort'),
  );
  check('nothing can be created meanwhile', !!prepare() && status().includes('nouvelle position'));
  await enter(dialog().querySelector('.format-position input'), 200);
  await click('Préparer l’aperçu', dialog());
  await until(() => status().includes('Aperçu à jour'));
  const blocking = dialog().querySelector('.new-findings[data-blocking]');
  check(
    'the verdict of the copy is said before it is made, with the rule it breaks',
    dialog().querySelector('.variant-table').textContent.includes('Non découpable') &&
      blocking?.textContent.includes('flexion'),
  );
  check('the given position is sent', f.requests.at(-1).locks[1].position_mm[0] === 200);
  await click('Ne plus fixer', dialog().querySelectorAll('.format-locks li')[0]);
  check('releasing an element asks for a new preview', status().includes('préparez de nouveau'));
  await click('Préparer l’aperçu', dialog());
  await until(() => status().includes('Aperçu à jour'));
  await click('Créer la copie adaptée', dialog());
  const made = f.created[0];
  check('the copy is the one previewed', JSON.stringify(made.adaptation) === JSON.stringify(f.requests.at(-1)));
  check('it is named after its format', /^Écran terrasse — 500 × 1.800$/.test(made.name));
  await click('Annuler', dialog());
  await until(() => !dialog());
  check('the focus goes back to where it was', document.activeElement === button('Open format'));
  check('no browser or console errors', f.errors.length === 0);
  return result();
}
