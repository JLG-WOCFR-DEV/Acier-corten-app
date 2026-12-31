import { assertions, button, click, enter, field, tick, until } from './browserHarness.mjs';

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
/** A photo of a yard taken by a level camera: horizon, and a white 2 000 mm post at 0.3 px/mm. */
const PHOTO = { width: 1600, height: 1200, horizon: 500, foot: { x: 1100, y: 950 }, top: 350 };
async function photoFile() {
  const canvas = document.createElement('canvas');
  [canvas.width, canvas.height] = [PHOTO.width, PHOTO.height];
  const context = canvas.getContext('2d');
  context.fillStyle = '#7f95b0';
  context.fillRect(0, 0, PHOTO.width, PHOTO.horizon);
  context.fillStyle = '#5f7a52';
  context.fillRect(0, PHOTO.horizon, PHOTO.width, PHOTO.height);
  context.fillStyle = '#ffffff';
  context.fillRect(PHOTO.foot.x - 8, PHOTO.top, 16, PHOTO.foot.y - PHOTO.top);
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
  return new File([blob], 'mon-jardin-secret.png', { type: 'image/png' });
}

/** Runs on tests/situation.fixture.html: a frozen 900 × 1800 × 3 mm panel between two declared posts. */
export async function exerciseSituation() {
  localStorage.clear();
  const { situation, height } = await import('/tests/situation.fixture.tsx');
  const { check, result } = assertions();
  const view = () => document.querySelector('.view3d'),
    canvas = () => document.querySelector('.view3d canvas'),
    caption = () => document.querySelector('.view3d-caption').textContent,
    notes = () => document.querySelector('.situation-panel ul').textContent,
    pixels = () => {
      const copy = document.createElement('canvas');
      [copy.width, copy.height] = [canvas().width, canvas().height];
      const context = copy.getContext('2d', { willReadFrequently: true });
      context.drawImage(canvas(), 0, 0);
      return context.getImageData(0, 0, copy.width, copy.height);
    },
    // Rust is the only thing in these scenes redder than blue by this much.
    rust = ({ data }, i) => data[i] - data[i + 2] > 22 && data[i] >= data[i + 1],
    /** First and last rows with rust on the column at share `x` of the canvas, in CSS pixels. */
    column = (x) => {
      const image = pixels(),
        at = Math.round(x * image.width),
        rows = [];
      for (let y = 0; y < image.height; y++) if (rust(image, (y * image.width + at) * 4)) rows.push(y);
      const ratio = image.height / canvas().clientHeight;
      return { top: rows[0] / ratio, bottom: (rows.at(-1) + 1) / ratio, count: rows.length };
    },
    /** Pixels that differ between two pictures of the canvas. */
    changed = (before, after) => {
      let found = 0;
      for (let i = 0; i < after.data.length; i += 4)
        if (Math.abs(after.data[i] - before.data[i]) + Math.abs(after.data[i + 1] - before.data[i + 1]) > 24) found++;
      return found;
    },
    set = async (name, value) => {
      await enter(field(name), value);
      await wait(500);
    };
  const asked = [],
    fetchNow = window.fetch;
  window.fetch = (input, init) => {
    asked.push(String(input?.url ?? input));
    return fetchNow(input, init);
  };
  await until(canvas);
  await wait(1500);

  await click('En situation');
  await until(() => document.querySelector('.situation-panel'), 'no situation panel');
  await wait(1500);
  check('the panel is shown in its site', view().dataset.presentation === 'site');
  check('the caption gives distance and eye height', /3,00 m, yeux à 1,65 m/.test(caption()));
  check(
    'set and fixings are captioned as illustrative',
    /illustratif/.test(caption()) && /non calculées/.test(caption()),
  );
  check('the declared supports are named', /deux poteaux/.test(notes()));
  // The photographed place brings its picture and its light, told apart from the user's site.
  await until(() => new Set(pixels().data.slice(0, 40000)).size > 60, 'the place is not shown');
  check('the place is named as a decor taken elsewhere', /jardin au soleil, photographié ailleurs/.test(notes()));
  check('its light is not passed off as the site’s', /ne disent rien de l’ensoleillement/.test(notes()));
  const garden = pixels();
  await enter(field('Sol'), 'terrace');
  await until(() => changed(garden, pixels()) > garden.data.length / 8, 'the terrace is not shown');
  check('another place replaces it', /terrasse pavée/.test(notes()));
  // Over the whole window, and back.
  const narrow = canvas().clientHeight;
  await click('Grande vue');
  await wait(400);
  const area = canvas().getBoundingClientRect();
  check(
    'the wide view takes the window',
    area.left === 0 && area.top === 0 && (area.height > innerHeight * 0.9 || area.width === innerWidth),
  );
  window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  await wait(400);
  check(
    'Escape gives the page back',
    canvas().clientHeight === narrow && !document.querySelector('[inert]') && !!button('Grande vue'),
  );
  check('no finding disc covers the view', !button('Repères'));

  // Plain ground, nobody: the height of the panel on screen follows the distance.
  await enter(field('Sol'), 'plain');
  await enter(field('Cible'), 'none');
  await set('Décalage de côté', 0);
  await set('Hauteur des yeux', 900);
  const seen = (distance) => (height / distance / (2 * Math.tan((25 * Math.PI) / 180))) * canvas().clientHeight;
  const near = column(0.5);
  await set('Distance des yeux', 6000);
  const far = column(0.5);
  check(
    `the panel has its size at 3 m and at 6 m (${(near.bottom - near.top).toFixed(0)} / ${seen(3000).toFixed(0)}, ${(far.bottom - far.top).toFixed(0)} / ${seen(6000).toFixed(0)})`,
    Math.abs(near.bottom - near.top - seen(3000)) < 3 && Math.abs(far.bottom - far.top - seen(6000)) < 3,
  );

  // A value outside its bounds is refused where it is typed, and the view keeps the previous one.
  await set('Distance des yeux', 10);
  check(
    'an impossible distance is refused',
    /6,00 m/.test(caption()) && field('Distance des yeux').ariaInvalid === 'true',
  );
  await set('Distance des yeux', 3000);

  const nobody = pixels();
  await enter(field('Cible'), 'standing');
  await wait(500);
  const behind = changed(nobody, pixels());
  await enter(field('Place de la cible'), 'before');
  await set('Distance de la cible', 1000);
  const before = changed(nobody, pixels());
  check(
    `the target shows through the openings, and whole in front (${behind} / ${before})`,
    behind > 1000 && before > behind * 2,
  );
  await enter(field('Cible'), 'none');

  // Orbiting leaves the chosen point: the view says so until it is brought back.
  await click('3/4');
  await wait(300);
  check('a moved camera is no longer captioned with a distance', /Point de vue libre/.test(caption()));
  await click('Revenir au point de vue');
  await wait(300);
  check('the point of view comes back', /3,00 m/.test(caption()));

  situation.set({ site: null });
  await wait(400);
  check('without declared supports none is drawn', /aucun support n’est dessiné/.test(notes()));

  // The photo: picked from the machine, first without any mark.
  const input = document.querySelector('.situation-panel input[type=file]'),
    transfer = new DataTransfer();
  transfer.items.add(await photoFile());
  input.files = transfer.files;
  input.dispatchEvent(new Event('change', { bubbles: true }));
  await until(() => document.querySelector('.site-photo svg'), 'photo not read');
  await wait(600);
  check(
    'a photo without a reference allows no measurement',
    /taille arbitraire, aucune mesure/.test(caption()) && !/\d (m|mm)\b/.test(caption() + notes()),
  );
  check('its distance cannot be set', field('Distance de prise de vue').disabled && field('Cible').disabled);
  check('the photo fixes the camera', button('3/4').disabled);

  await enter(field('Horizon (%'), (PHOTO.horizon / PHOTO.height) * 100);
  // The foot by pointer, as a user would.
  await click('Pied du repère');
  const svg = document.querySelector('.site-photo svg'),
    at = new DOMPoint(PHOTO.foot.x, PHOTO.foot.y).matrixTransform(svg.getScreenCTM());
  svg.setPointerCapture = () => {};
  svg.dispatchEvent(
    new PointerEvent('pointerdown', { clientX: at.x, clientY: at.y, buttons: 1, pointerId: 1, bubbles: true }),
  );
  await tick();
  await enter(field('Haut (%'), (PHOTO.top / PHOTO.height) * 100);
  check('the scale waits for the height of the reference', /aucune mesure/.test(caption()));
  await enter(field('Hauteur réelle'), 2000);
  await set('Distance de prise de vue', 4000);
  check('the eye height comes from the photo', /yeux à environ 1,50 m/.test(caption()));
  // The panel stands on the reference's foot, 1 800 mm high at the photo's 0.3 px/mm.
  const shown = Math.min(canvas().clientWidth / PHOTO.width, canvas().clientHeight / PHOTO.height),
    left = (canvas().clientWidth - PHOTO.width * shown) / 2,
    top = (canvas().clientHeight - PHOTO.height * shown) / 2,
    placed = column((left + PHOTO.foot.x * shown) / canvas().clientWidth),
    expected = { top: top + (PHOTO.foot.y - 540) * shown, bottom: top + PHOTO.foot.y * shown };
  check(
    `the panel stands on the reference at its scale (${placed.top.toFixed(0)}–${placed.bottom.toFixed(0)} / ${expected.top.toFixed(0)}–${expected.bottom.toFixed(0)})`,
    Math.abs(placed.top - expected.top) < 4 && Math.abs(placed.bottom - expected.bottom) < 4,
  );
  svg.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', shiftKey: true, bubbles: true }));
  await wait(400);
  check(
    'the arrow keys move a mark',
    column((left + PHOTO.foot.x * shown) / canvas().clientWidth).bottom > placed.bottom,
  );
  check(
    'the photo is neither stored nor sent',
    !Object.values(localStorage).some((value) => /secret|data:|blob:/.test(value)) &&
      asked.every((url) => /\/materials\/|\.(webp|hdr|wasm)/.test(url)),
  );
  window.fetch = fetchNow;

  // The graphics context goes away: the 2D drawing stays one press away.
  canvas().getContext('webgl2').getExtension('WEBGL_lose_context').loseContext();
  await until(() => document.querySelector('.view3d-failure[role=alert]'), 'context loss not reported');
  check('the settings are held while there is no view', field('Face regardée').disabled);
  await click('Revenir au dessin 2D');
  check('the 2D drawing is one press away', situation.exits === 1);
  return result();
}

/** The same view when no texture can be loaded: run on a fresh page whose /materials/ requests are refused. */
export async function exerciseBareSituation() {
  localStorage.clear();
  await import('/tests/situation.fixture.tsx');
  const { check, result } = assertions();
  await until(() => document.querySelector('.view3d canvas'));
  await click('En situation');
  await until(() => document.querySelector('.situation-panel'), 'no situation panel');
  await wait(1500);
  check('the view stands without textures', !document.querySelector('.view3d-failure'));
  const canvas = document.querySelector('.view3d canvas'),
    copy = document.createElement('canvas');
  [copy.width, copy.height] = [canvas.width, canvas.height];
  const context = copy.getContext('2d');
  context.drawImage(canvas, 0, 0);
  const tone = (x, y) => [...context.getImageData(x * copy.width, y * copy.height, 1, 1).data].slice(0, 3).join();
  check('panel, ground and sky are told apart', new Set([tone(0.5, 0.5), tone(0.1, 0.9), tone(0.95, 0.1)]).size === 3);
  return result();
}
