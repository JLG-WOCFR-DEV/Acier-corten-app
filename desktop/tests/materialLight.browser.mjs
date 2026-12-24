import * as THREE from 'three';
import { assertions, button, click, enter, tick, until } from './browserHarness.mjs';

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
/** Luminance, 0–255, of the canvas under a point of the plate (centred, Y up, mid thickness). */
function reader(canvas, pose) {
  const camera = new THREE.PerspectiveCamera(36, canvas.clientWidth / canvas.clientHeight, 1, 1e5);
  camera.position.set(...pose.position);
  camera.lookAt(...pose.target);
  camera.updateMatrixWorld();
  const copy = document.createElement('canvas');
  [copy.width, copy.height] = [canvas.width, canvas.height];
  const context = copy.getContext('2d');
  context.drawImage(canvas, 0, 0);
  return (x, y) => {
    const at = new THREE.Vector3(x, y, 0).project(camera),
      [r, g, b] = context.getImageData(
        Math.round(((at.x + 1) / 2) * copy.width),
        Math.round(((1 - at.y) / 2) * copy.height),
        1,
        1,
      ).data;
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
}

/** Runs on tests/materialLight.fixture.html: a 900 × 1800 × 3 mm panel, its data frozen. */
export async function exerciseMaterialLight() {
  const { materialLight, openings } = await import('/tests/materialLight.fixture.tsx');
  const { check, result } = assertions();
  const asked = [],
    fetchNow = window.fetch;
  window.fetch = (input, init) => {
    asked.push(String(input?.url ?? input));
    return fetchNow(input, init);
  };
  await until(() => document.querySelector('.view3d canvas'));
  const canvas = document.querySelector('.view3d canvas'),
    stage = () => document.querySelector('.view3d').dataset.presentation,
    caption = () => document.querySelector('.view3d-caption').textContent,
    look = async (setting) => {
      materialLight.set(setting);
      await wait(900);
      return reader(canvas, setting.pose);
    };
  await wait(1500);

  // Aimed at each opening, `angle` degrees off the plate's plane. A black panel then a white one: only what is
  // seen through the opening keeps its light.
  const aim = ({ x, y }, angle, distance = 700) => {
    const a = (angle * Math.PI) / 180,
      target = [x - 450, y - 900, 0];
    return {
      target,
      position: [target[0] + Math.cos(a) * distance, target[1], Math.sin(a) * distance],
    };
  };
  // The garden is read, decoded and sent to the graphics card once; until then a plain ground stands in for it.
  await look({ appearance: { scene: 'garden' }, pose: aim(openings.hole, 8) });
  await until(() => performance.getEntriesByName(new URL('/materials/place-garden.webp', location).href).length);
  for (let last, now = ''; last !== now;) {
    last = now;
    await wait(1500);
    const read = reader(canvas, aim(openings.hole, 8));
    now = [-400, 0, 400].map((x) => Math.round(read(x, 0))).join();
  }
  for (const scene of ['studio', 'raking', 'garden'])
    for (const [name, angle, through] of [
      ['hole', 8, true],
      ['square', 8, true],
      ['slot', 8, true],
      // 3 mm of metal closes an 8 mm slot below 20.6 degrees.
      ['thin', 12, false],
      ['thin', 35, true],
    ]) {
      const at = openings[name],
        spots = [];
      for (const preset of ['paint-9005', 'paint-9010']) {
        const read = await look({ appearance: { preset, followProject: false, scene }, pose: aim(at, angle) });
        spots.push(read(at.x - 450, at.y - 900));
      }
      check(
        `${scene}, ${angle}° : ${name} ${through ? 'seen through' : 'closed by the thickness'} (${spots.map(Math.round).join(' / ')})`,
        Math.abs(spots[0] - spots[1]) < 12 === through,
      );
    }

  // White on the neutral paper: the panel keeps its outline.
  const front = { target: [0, 0, 0], position: [0, 0, 4200] },
    white = await look({ appearance: { preset: 'paint-9010', scene: 'studio' }, pose: front });
  check(
    `a white panel stands out (${Math.round(white(0, 0))} / ${Math.round(white(0, 600))})`,
    white(0, 0) > white(0, 600) + 25,
  );

  const besideNumber = (read) => read(-25, -800),
    marked = besideNumber(white);
  await click('Repères');
  await wait(300);
  const bare = besideNumber(reader(canvas, front));
  check(`the findings' discs can be hidden (${Math.round(marked)} / ${Math.round(bare)})`, marked < 150 && bare > 200);

  for (const [scene, words] of [
    ['studio', 'studio neutre'],
    ['raking', 'lumière rasante'],
    ['garden', 'ambiance jardin'],
  ]) {
    await look({ appearance: { preset: 'corten', scene }, pose: front });
    check(
      `${scene}: the view says the aspect is indicative`,
      stage() === scene && caption().includes('Aspect indicatif') && caption().includes(words),
    );
  }

  // The lawn beside the panel and the panel itself, once the sun has set, then at noon.
  const lawn = { target: [0, 0, 0], position: [3000, 1500, 4200] },
    lit = async (sun) => {
      const read = await look({ appearance: { preset: 'corten', scene: 'garden' }, sun, pose: lawn });
      return [read(1500, -1400), read(0, 0)].map(Math.round);
    },
    night = await lit({ month: 12, hour: 4, facing: 'S' }),
    day = await lit({ month: 6, hour: 12, facing: 'S' });
  check(`the garden follows the hour (${day.join(' / ')} then ${night.join(' / ')})`, day[0] > night[0] + 40);

  for (const details of document.querySelectorAll('.view3d-advanced, .material-appearance')) details.open = true;
  await until(() => button('Placer à contre-jour'), 'the garden did not offer the backlight');
  await click('Placer à contre-jour');
  await tick();
  check('the sun goes behind the panel', document.querySelector('.material-sun p').textContent.includes('contre-jour'));
  await enter(document.querySelector('[aria-label="Ambiance 3D"]'), 'raking');
  await until(() => stage() === 'raking');
  check('raking light is chosen from the panel', !document.querySelector('.material-sun'));

  // A year plays from delivery to one year, stage by stage.
  materialLight.set({ appearance: { preset: 'corten', exposure: '3y', scene: 'studio' }, pose: front });
  await wait(900);
  const seen = [],
    plates = new Map(),
    named = () =>
      caption()
        .split(' · ')
        .find((part) => /livraison|exposition/.test(part)),
    // The plate as the caption names it: solid metal away from the openings, on a fixed camera.
    plate = () => {
      const at = reader(canvas, front);
      return [-300, -150, 0, 150, 300].flatMap((x) => [-300, 250, 750].map((y) => at(x, y)));
    },
    shownStage = () => document.querySelector('[for=corten-exposure]').textContent;
  await click('Voir un an d’évolution');
  for (const deadline = performance.now() + 30000; performance.now() < deadline; await tick()) {
    if (seen.at(-1) !== shownStage()) seen.push(shownStage());
    const name = named();
    plates.set(name, [...(plates.get(name) ?? []), plate()]);
    if (button('Voir un an d’évolution')) break;
  }
  check(
    `the year plays in order (${seen.join(', ')})`,
    seen.join() === 'Livraison,2 semaines,1 mois,3 mois,6 mois,1 an',
  );
  // A caption changes with its plate, at most a few frames apart: composing the next stage takes far longer.
  const drift = [...plates].slice(1, -1).map(([name, frames]) => {
    const settled = frames.slice(3),
      mean = (values) => values.reduce((sum, value) => sum + value, 0) / values.length;
    return [name, settled.length, mean(settled[0].map((value, i) => Math.abs(value - settled.at(-1)[i])))];
  });
  check(
    `the caption names the stage on the plate (${drift.map(([name, n, d]) => `${name} ${n} ${d.toFixed(1)}`).join(', ')})`,
    drift.length >= 4 && drift.every(([, , change]) => change < 1),
  );

  // Finish, exposure, hour and light only ever ask for textures; the frozen panel would have thrown on a write.
  for (const exposure of ['delivery', '3m', '3y'])
    await look({ appearance: { exposure, scene: 'garden' }, sun: { hour: 9 }, pose: front });
  window.fetch = fetchNow;
  check(
    `only textures were requested (${asked.length})`,
    asked.every((url) => /\/materials\/|\.(webp|hdr|wasm)/.test(url)),
  );
  return result();
}
