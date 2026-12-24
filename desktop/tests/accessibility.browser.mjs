import { assertions, button, click, expand, field, tick, until } from './browserHarness.mjs';
import { auditTextContrast } from './themeContrast.browser.mjs';

const press = (key, node = document.activeElement, more = {}) =>
  node.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...more }));
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Runs on tests/journey.fixture.html. Started with prefers-reduced-motion, it also checks what plays by itself. */
export async function exerciseAccessibility() {
  const { fixtureControl: f } = await import('/tests/journey.fixture.tsx');
  const { check, result } = assertions();
  const dark = document.documentElement.classList.contains('dark');
  const headings = () => [...document.querySelectorAll('.app h1')].filter((node) => node.getClientRects().length);
  const contrasts = async (where) => {
    for (const theme of ['light', 'dark']) {
      document.documentElement.classList.toggle('dark', theme === 'dark');
      await wait(250);
      const { failures, marks, marked } = auditTextContrast(document.querySelector('.app'), { focus: true });
      if (failures.length || marks.length) throw Error(`${where}, ${theme}: ${JSON.stringify([failures, marks])}`);
      check(`${where}, ${theme}: text 4.5:1, field edges and focus 3:1`, marked > 0);
    }
    document.documentElement.classList.toggle('dark', dark);
  };
  await until(() => document.querySelector('[data-library=f05]'));
  check('the library has one title', headings().length === 1);
  await contrasts('library');
  await expand('Démonstrations');
  await click('Calculs mécaniques · démo');
  await until(() => button('Avancé'));
  await click('Avancé');
  await until(() => document.querySelector('[role=menuitem]'));
  [...document.querySelectorAll('[role=menuitem]')].find((node) => node.textContent === 'Résultats').click();
  await until(() => button('3D · masse & contraintes'));
  // Text at 200 %: the 3D view comes under its plan, and must still open where the eye is.
  await click('Dessin 2D');
  const letters = document.documentElement.style.fontSize;
  document.documentElement.style.fontSize = '26px';
  await tick();
  await click('3D · masse & contraintes');
  await until(() => document.querySelector('.view3d-canvas canvas'), 'the calculated panel did not open');
  const box = (selector) => document.querySelector(selector).getBoundingClientRect();
  const area = box('.canvas-area'),
    detail = box('[aria-label="Vue 3D détaillée"]').top;
  check('at 200 % the 3D view is under its plan', box('[aria-label="Plan 2D avec les découpes"]').bottom <= detail);
  check('and opens in sight', detail >= area.top - 1 && detail < area.top + area.height / 2);
  document.documentElement.style.fontSize = letters;
  await tick();
  check('a project has one title, its name', headings().length === 1 && headings()[0].closest('.project-title'));
  if (button('Debug mécanique')) await click('Debug mécanique');
  await contrasts('results');

  const canvas = document.querySelector('.view3d-canvas canvas'),
    readout = () => document.querySelector('.view3d-probe').textContent,
    description = () => document.getElementById(canvas.getAttribute('aria-describedby')).textContent;
  await until(() => /Panneau \d/.test(description()));
  check('the 3D view tells its panel and its scale', /mm, épaisseur .*en rouge/.test(description()));
  canvas.focus();
  await tick();
  check(
    'its keys are shown while it has the keyboard',
    getComputedStyle(document.querySelector('.keys-hint')).display !== 'none',
  );
  const line = document.querySelector('.view3d-probe');
  line.scrollIntoView({ block: 'nearest' });
  line.style.pointerEvents = 'auto';
  const { left, top, width, height } = line.getBoundingClientRect();
  check('the reading is over the view', line.contains(document.elementFromPoint(left + width / 2, top + height / 2)));
  line.style.pointerEvents = '';
  await click('Face');
  canvas.focus();
  check('a chosen view is told', description().includes('Vu de face'));
  press('ArrowRight');
  await until(() => readout().includes('10° à droite'), 'the arrow did not turn the view');
  check('turned, no view is told as chosen', button('Face').getAttribute('aria-pressed') === 'false');
  press('ArrowUp', canvas, { shiftKey: true });
  await until(() => readout().includes('2° au-dessus'));
  press('0');
  await until(() => button('Face').getAttribute('aria-pressed') === 'true', 'zero did not frame the view again');
  press('Enter');
  await until(() => readout().startsWith('Sonde mémorisée'), 'Enter did not read the centre');
  await expand('Réglages experts');
  const probe = document.querySelector('.probe-fields');
  check('the probe also takes coordinates', !!field('X (mm)', probe) && !!field('Y (mm)', probe));
  await click('Sonder ce point', probe);
  await until(() => /mémorisée · (Élément|Hors métal)/.test(readout()));

  const opener = button('Outils');
  opener.focus();
  press('k', document.body, { ctrlKey: true });
  await until(() => document.querySelector('dialog[open]'), 'the palette did not open');
  document.querySelector('dialog[open]').dispatchEvent(new Event('cancel', { cancelable: true }));
  await until(() => !document.querySelector('dialog[open]'));
  check('a closed dialog gives the focus back', document.activeElement === opener);

  const said = document.querySelector('.statusbar [data-announcement]');
  check('the end of an action has a region of its own, present before it', said?.getAttribute('role') === 'status');
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
    const moving = [...document.querySelectorAll('.app *')].filter((node) => {
      const { transitionDuration, animationDuration } = getComputedStyle(node);
      return [transitionDuration, animationDuration].some((all) =>
        all.split(',').some((one) => parseFloat(one) > 0.001),
      );
    });
    check('less motion: nothing plays', moving.length === 0);
  }
  check('no browser or console errors', f.errors.length === 0);
  return result({ reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches });
}
