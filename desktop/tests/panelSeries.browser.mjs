import { assertions, button, click, enter, until } from './browserHarness.mjs';
/** Runs on tests/panelSeries.fixture.html, with a simulated engine. */
export async function exercisePanelSeries() {
  const { fixtureControl: f } = await import('/tests/panelSeries.fixture.tsx');
  const { check, result } = assertions();
  button('Open series').focus();
  await click('Open series');
  await until(() => document.querySelector('.format-dialog'));
  const dialog = () => document.querySelector('.format-dialog'),
    status = () => dialog().querySelector('#series-status').textContent,
    labelled = (text) => [...dialog().querySelectorAll('label')].find((node) => node.textContent.includes(text)),
    control = (text) => labelled(text)?.querySelector('input, select');
  check('the interval says what it is made of', dialog().textContent.includes('70 mm (montant 60 + 2 × 5 de jeu)'));
  check('a repeated drawing has no reading direction', !labelled('Sens de lecture'));
  await click('Préparer l’aperçu', dialog());
  await until(() => status().includes('Aperçu à jour'));
  const rows = () => [...dialog().querySelectorAll('tbody tr')].map((row) => row.textContent);
  check('one piece to cut, used twice', rows().length === 2 && rows()[1].includes('Identique à P1'));
  check(
    'each piece has its verdict',
    rows().every((row) => row.includes('Découpable selon les seuils provisoires')),
  );
  const assembly = () => dialog().querySelector('.series-assembly');
  const post = assembly().querySelector('rect');
  check(
    'the post stands between its two plays',
    post.getAttribute('x') === '905' && post.getAttribute('width') === '60',
  );
  const [image, overlay] = [...assembly().children].map((node) => node.getBoundingClientRect());
  check('the posts lie on the drawing', Math.abs(image.height - overlay.height) < 1 && image.width === overlay.width);

  labelled('Panorama').querySelector('input').click();
  await until(() => labelled('Sens de lecture'));
  check('a change asks for a new preview', status().includes('préparez de nouveau'));
  await enter(control('Panneaux'), '3');
  await enter(control('Sens de lecture'), 'right_to_left');
  await enter(control('Partie du dessin gardée'), 'top');
  await enter(control('Largeur du montant'), 0);
  check('without a post the play is between panels', !!labelled('Jeu entre panneaux'));
  await enter(control('Jeu entre panneaux'), 200);
  check(
    'an impossible play stops the preview',
    button('Préparer l’aperçu', dialog()).disabled && status().includes('Jeu'),
  );
  await enter(control('Jeu entre panneaux'), 12);
  await click('Préparer l’aperçu', dialog());
  await until(() => status().includes('Aperçu à jour'));
  check('three pieces, all different, and no post', rows().length === 3 && !assembly().querySelector('rect'));
  await click('Créer la série', dialog());
  const [made] = f.created;
  check('the series is the one previewed', JSON.stringify(made.series) === JSON.stringify(f.requests.at(-1)));
  check('its name says the layout', made.name === 'Écran terrasse — panorama × 3');
  await click('Annuler', dialog());
  await until(() => !dialog());
  check('the focus goes back to where it was', document.activeElement === button('Open series'));
  check('no browser or console errors', f.errors.length === 0);
  return result();
}
