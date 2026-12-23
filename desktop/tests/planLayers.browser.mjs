import { assertions, button, click, until } from './browserHarness.mjs';

const box = (selector) => document.querySelector(selector)?.getBoundingClientRect();
const layer = async (id) => {
  document.querySelector('[data-drawing-tool=layers]').click();
  await until(() => document.querySelector(`[data-layer-choice=${id}]`), 'the layer menu did not open');
  document.querySelector(`[data-layer-choice=${id}]`).click();
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  await until(() => !document.querySelector('[data-layer-choice]'), 'the layer menu did not close');
};
const legend = () => [...document.querySelectorAll('.plan-legend [data-layer]')].map((row) => row.dataset.layer);

/** Runs on tests/planLayers.fixture.html: findings of the real engine on a drawn panel. */
export async function exercisePlanLayers() {
  localStorage.removeItem('oxypanel.planLayers');
  const { fixtureControl: f } = await import('/tests/planLayers.fixture.tsx');
  const { check, result } = assertions();
  await until(() => document.querySelector('.plan-layers'));
  check('the legend names what is drawn', legend().join() === 'added,removed,protected,error,warning');
  await layer('reserves');
  await layer('cuts');
  check('a layer asked for joins the legend', legend().includes('reserve') && legend().includes('cut'));
  await layer('mono');
  const inks = [...document.querySelectorAll('.plan-layers :is(.layer-zone, .layer-change)')].map((node) => [
    getComputedStyle(node).stroke,
    getComputedStyle(node).fill,
  ]);
  check('one ink in black and white', new Set(inks.map(([stroke]) => stroke)).size === 1);
  check(
    'added, removed, protected and reserved keep a pattern of their own',
    new Set(inks.map((ink) => ink[1])).size === 4,
  );
  const signs = [...document.querySelectorAll('.plan-layers text')].map((node) => node.textContent);
  check(
    'each one also has its sign',
    ['+', '−', 'P1', 'R1'].every((sign) => signs.includes(sign)),
  );
  check('black metal', document.querySelector('.metal-preview img').src.includes('%23000000'));

  for (const [index, width] of [
    [1, '5 mm'],
    [3, 'À mesurer'],
  ]) {
    f.select(index);
    await until(() => document.querySelector('.junction-loupe strong')?.textContent.replace(/\s/g, ' ') === width);
    const offCentre = () => {
      const spot = box('.finding-spot'),
        drawing = box('.drawing');
      return Math.hypot(
        spot.left + spot.width / 2 - drawing.left - drawing.width / 2,
        spot.top + spot.height / 2 - drawing.top - drawing.height / 2,
      );
    };
    await until(() => offCentre() < 1, `finding ${index + 1} not centred`);
    check(
      `finding ${index + 1} is brought to the centre`,
      Number(document.querySelector('.drawing').dataset.drawingZoom) >= 2.5,
    );
    check(`finding ${index + 1}: ${width}`, true);
    check(
      `finding ${index + 1}: arrows only on a measured width`,
      !!document.querySelector('.junction-loupe [data-chord]') === (index === 1),
    );
  }
  for (const zoom of ['Agrandir', 'Agrandir', 'Réduire']) await click(zoom);
  const number = () => document.querySelector('.finding-markers .selected');
  check('the finding keeps its number once zoomed', number()?.textContent === '4');
  const plate = box('.plan-layers'),
    area = box('.drawing');
  check(
    'the zoomed panel fills the area, not the resting plate',
    plate.height > area.height && plate.width > 2 * box('.plate').width,
  );
  await layer('risk');
  check('hidden findings leave the selected one', document.querySelectorAll('.finding-markers > *').length === 1);
  check('and the legend with it', legend().includes('warning') && !legend().includes('error'));
  await layer('risk');

  // A gesture beside the resting plate reaches the panel drawn there.
  const surface = document.querySelector('.drawing-interaction');
  const rest = box('.plate');
  const x = rest.left - 30,
    y = area.top + area.height / 2;
  check('the surface of the tools covers the area', document.elementFromPoint(x, y) === surface);
  await click('Mesurer sur le plan');
  check('the magnifier leads to the measuring tool', button('Mesurer').getAttribute('aria-pressed') === 'true');
  const at = (type, clientX) =>
    document
      .querySelector('.drawing-interaction')
      .dispatchEvent(new PointerEvent(type, { clientX, clientY: y, pointerId: 1, bubbles: true, button: 0 }));
  const capture = Element.prototype.setPointerCapture;
  Element.prototype.setPointerCapture = () => {};
  at('pointerdown', x);
  await until(() => document.querySelector('.drawing-marks line'));
  at('pointermove', x + 60);
  at('pointerup', x + 60);
  Element.prototype.setPointerCapture = capture;
  await until(() => / mm$/.test(document.getElementById('drawing-instructions').textContent));
  const measured = Number.parseFloat(document.getElementById('drawing-instructions').textContent.replace(',', '.'));
  check('measured in panel millimetres', Math.abs(measured - (60 / plate.width) * 600) < 0.1);
  // Moved under its own magnifier, the chosen place pushes it to the other side.
  await click('Déplacer le dessin');
  const hidden = () => {
    const spot = box('.finding-spot'),
      loupe = box('.junction-loupe');
    return spot.right > loupe.left && spot.left < loupe.right && spot.top < loupe.bottom && spot.bottom > loupe.top;
  };
  const side = () => document.querySelector('.junction-loupe').dataset.side;
  let covered = side() !== 'right' || hidden();
  for (let step = 0; step < 60 && side() === 'right'; step += 1) {
    for (const key of ['ArrowRight', 'ArrowUp']) {
      const before = box('.finding-spot');
      if (key === 'ArrowUp' && before.top < box('.junction-loupe').top + 40) continue;
      document
        .querySelector('.drawing-interaction')
        .dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
      await until(() => box('.finding-spot').left !== before.left || box('.finding-spot').top !== before.top);
      covered ||= hidden();
    }
  }
  check('the magnifier never covers the place it enlarges', side() === 'left' && !covered);
  await click('Masquer la loupe');
  check('the magnifier can be put away', !document.querySelector('.junction-loupe'));
  check('no browser or console errors', f.errors.length === 0);
  localStorage.removeItem('oxypanel.planLayers');
  return result({ scope: 'actual plan view; findings of the real engine, drawn difference' });
}
