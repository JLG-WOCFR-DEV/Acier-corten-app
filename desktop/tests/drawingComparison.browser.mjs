import { assertions, button, click, enter, until } from './browserHarness.mjs';

const all = (selector) => [...document.querySelectorAll(selector)];
const stage = (mode) => document.querySelector(`.compared-stage.is-${mode}`);
const center = (node) => {
  const { left, top, width, height } = node.getBoundingClientRect();
  return { x: left + width / 2, y: top + height / 2 };
};
/** Where the framed change stands in its own drawing. */
const framed = () =>
  all('.compared-stage svg').map((svg) => {
    const place = center(svg.querySelector('.compared-place .compared-line')),
      sheet = svg.getBoundingClientRect();
    return { x: place.x - sheet.left, y: place.y - sheet.top };
  });
const same = ([a, b]) => Math.hypot(a.x - b.x, a.y - b.y) < 0.5;
const box = (svg) => svg.getAttribute('viewBox');

/** Runs on tests/drawingComparison.fixture.html: cuttings compared by the real engine. */
export async function exerciseDrawingComparison() {
  const { fixtureControl: f } = await import('/tests/drawingComparison.fixture.tsx');
  const { check, result } = assertions();
  await until(() => stage('side'));
  const next = () => center(button('Écart suivant'));
  const rest = next();
  await click('Écart suivant');
  await until(() => all('.compared-place').length === 2);
  check('the bridge is framed at the same place in both drawings', same(framed()));
  check('the button does not move under the pointer', same([rest, next()]));
  check('the change is said in words', /1 sur 1 · \+ métal ajouté · X 470, Y 80 mm/.test(document.body.textContent));
  await click('Agrandir les deux dessins');
  document
    .querySelector('.compared-stage')
    .dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true, cancelable: true }));
  await until(() => !!all('.compared-stage svg').length);
  const boxes = all('.compared-stage svg').map(box);
  check('zoom and pan stay common', boxes[0] === boxes[1] && same(framed()));

  // The pointer over one drawing shows the same millimetres on the other.
  const [left] = all('.compared-stage svg');
  const at = center(left);
  left.dispatchEvent(new PointerEvent('pointermove', { clientX: at.x, clientY: at.y, bubbles: true }));
  await until(() => all('.compared-cross').length === 2);
  check('one pointer, one place on both drawings', /au même endroit/.test(document.body.textContent));

  await click('Volet coulissant');
  await until(() => stage('swipe'));
  const layers = all('.compared-stage svg');
  check('before and after lie exactly over each other', box(layers[0]) === box(layers[1]) && same(framed()));
  const sheet = layers[0].getBoundingClientRect();
  await enter(document.querySelector('.compared-range input'), 25);
  const divider = () => center(document.querySelector('.compared-split')).x;
  check('the slider moves the divider', Math.abs(divider() - sheet.left - sheet.width / 4) < 2);
  check(
    'the drawing after starts at the divider',
    getComputedStyle(document.querySelector('.compared-over')).clipPath.includes('25%'),
  );

  await click('Différence seule');
  await until(() => stage('difference'));
  check('only what changed keeps an ink', all('.layer-change').length === 1 && !!document.querySelector('.is-common'));

  await showProjects(f, 'same');
  const row = (label) => all('.compared-values tr').find((node) => node.querySelector('th')?.textContent === label);
  check(
    'signed, with a unit and an origin',
    /\+0,0188\skg/.test(row('Masse').textContent) && /masse volumique/.test(row('Masse').textContent),
  );

  await showProjects(f, 'sizes');
  check('two formats cannot be laid over each other', button('Volet coulissant').disabled);
  check('nor subtracted', button('Différence seule').disabled);
  const reason = document.querySelector('[data-refusal=drawing]').textContent;
  check('the reason gives both formats', /A 600 × 900 mm, B 800 × 1\s200 mm/.test(reason));
  const scale = all('.compared-stage svg').map((svg) => svg.getScreenCTM().a);
  check('both keep one scale', Math.abs(scale[0] - scale[1]) < 1e-9);
  check(
    'findings counted under other limits have no difference',
    /Écart désactivé.*ouverture minimale A 4,5\smm, B 6\smm/.test(row('Constats de découpe').textContent),
  );

  await showProjects(f, 'conditions');
  for (const select of all('select[aria-label^=Calcul]')) {
    await enter(select, select.options[1].value);
  }
  await click('Comparer les calculs sélectionnés');
  await until(() => document.querySelector('[data-refusal=rules]'));
  const refused = document.querySelector('[data-refusal=rules]').textContent;
  check(
    'supports, loads and units are refused with both values',
    ['A pourtour encastré, B bord inférieur encastré', 'Pression : A', 'Unités : A mm,N,MPa,s, B m,N,Pa,s'].every(
      (text) => refused.includes(text),
    ),
  );
  const cells = all('[data-refused]').filter((node) => /appuis, pression, unités/.test(node.textContent));
  check('no difference is left to read', cells.length === 7);
  check('no 3D field is offered', !button('Afficher les deux vues 3D'));
  check('no browser or console errors', f.errors.length === 0);
  return result({ scope: 'cuttings of the real engine; recorded calculations with written conflicts' });
}

async function showProjects(f, scene) {
  f.show(scene);
  await until(() => button('Charger les découpes et les résultats'));
  await click('Charger les découpes et les résultats');
  await until(() => document.querySelector('.compared-values'));
}
