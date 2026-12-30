/** Runs on tests/drawingLocate.fixture.html: "Localiser" from the list, whatever was chosen before. */
import { assertions, button, captureBrowserErrors, click, tick, until } from './browserHarness.mjs';

export async function runDrawingLocate() {
  const errors = captureBrowserErrors();
  const { check, result } = assertions();
  await until(() => button('Localiser THIN_METAL'));
  const zoom = () => Number(document.querySelector('.drawing').dataset.drawingZoom);
  const inWindow = (node) => {
    const { top, bottom } = node.getBoundingClientRect();
    return (top + bottom) / 2 >= 0 && (top + bottom) / 2 <= innerHeight;
  };
  const marker = (index) => document.querySelectorAll('.finding-markers g')[index];
  const plate = document.querySelector('.plate');
  const centred = (index) => {
    const a = marker(index).querySelector('circle').getBoundingClientRect(),
      b = plate.getBoundingClientRect();
    return Math.hypot(a.x + a.width / 2 - b.x - b.width / 2, a.y + a.height / 2 - b.y - b.height / 2) < 1;
  };
  const locate = async (name) => {
    button('Localiser ' + name).scrollIntoView({ block: 'center' });
    await click('Localiser ' + name);
    await tick();
  };
  const settle = async (name) => {
    await click(name);
    await tick();
  };
  await locate('THIN_METAL');
  check('locating enlarges and centres the finding', zoom() === 2.5 && centred(0));
  check('the drawing comes back into the window', inWindow(plate) && inWindow(marker(0)));
  await settle('Retour à la liste');
  const row = button('Localiser THIN_METAL');
  check('one action returns to the same row', inWindow(row) && document.activeElement === row);
  check('the return action is offered once', !button('Retour à la liste'));
  await settle('Recentrer');
  check('the frame command resets the view', zoom() === 1);
  await locate('THIN_METAL');
  check('the same finding is located again', zoom() === 2.5 && centred(0));
  await settle('Recentrer');
  marker(1).dispatchEvent(new MouseEvent('click', { bubbles: true }));
  await tick();
  check(
    'a choice on the drawing does not move it',
    zoom() === 1 && marker(1).getAttribute('aria-pressed') === 'true' && !button('Retour à la liste'),
  );
  await locate('CLOSE_CUTS');
  check('the finding chosen on the drawing can still be located', zoom() === 2.5 && centred(1));
  plate.scrollIntoView({ block: 'center' });
  const before = scrollY;
  button('Localiser THIN_METAL').click();
  await tick();
  await tick();
  check('a visible drawing does not scroll the window', scrollY === before && !button('Retour à la liste'));
  return result({ errors });
}
