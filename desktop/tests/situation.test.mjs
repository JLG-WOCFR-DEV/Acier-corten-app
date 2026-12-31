import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import * as THREE from 'three';
import {
  defaultSituation,
  EYE_FOV,
  fromMeasurement,
  groundLevel,
  parseSituation,
  photoScale,
  serializeSituation,
  situationCaption,
  situationNotes,
  situationPose,
  targetAtEye,
  targetZ,
} from '../src/situation.ts';
import { situatedProject } from '../src/situatedProject.ts';
import { wrapLines } from '../src/inspection.ts';
import { person, readPerson } from '../src/view3d/figures.ts';
import { PLACES } from '../src/view3d/places.ts';
import { createPresentation } from '../src/view3d/presentation.ts';
import { supportBars } from '../src/view3d/siteScenery.ts';

const panel = { width_mm: 900, height_mm: 1800 };
const canvas = { width: 800, height: 600 };
/** Looking squarely at the panel. */
const square = { ...defaultSituation, angle_deg: 0 };
const site = (supports, more = {}) => ({
  schema_version: 1,
  wind_pressure_kN_m2: 0.6,
  cp_net: 1.3,
  load_factor: 1.5,
  supports,
  brackets_per_edge: null,
  deflection_ratio: 100,
  source: '',
  ...more,
});
/** Canvas pixel of a scene point, as the controller's camera draws it. */
function pixel(pose, point, { width, height } = canvas) {
  const camera = new THREE.PerspectiveCamera(pose.fov, width / height, 20, 6e5);
  if (pose.shift) camera.setViewOffset(width, height, 0, pose.shift, width, height);
  camera.position.set(...pose.position);
  camera.lookAt(...pose.target);
  camera.updateMatrixWorld();
  const at = new THREE.Vector3(...point).project(camera);
  return { x: ((at.x + 1) / 2) * width, y: ((1 - at.y) / 2) * height };
}
const near = (actual, expected, tolerance, message) =>
  assert.ok(Math.abs(actual - expected) <= tolerance, `${message}: ${actual} vs ${expected}`);

test('a stored setting comes back, and each value out of bounds falls back alone', () => {
  const setting = { ...defaultSituation, distance_mm: 4200, side: 'back', ground: 'plain' };
  assert.deepEqual(parseSituation(serializeSituation(setting)), setting);
  const damaged = JSON.stringify({ ...setting, schema_version: 1, eye_mm: 9e9, target: 'cat' });
  assert.deepEqual(parseSituation(damaged), {
    ...setting,
    eye_mm: defaultSituation.eye_mm,
    target: defaultSituation.target,
  });
  for (const raw of [null, '', '{', '[]', '{"schema_version":2}'])
    assert.deepEqual(parseSituation(raw), defaultSituation);
});

test('no shadow is cast until the orientation of the site is entered', () => {
  assert.equal(defaultSituation.shadow, false);
  // Another project, another site: the choice made for the last one does not come back.
  assert.equal(parseSituation(serializeSituation({ ...defaultSituation, shadow: true })).shadow, false);
  const shadow = (ground) =>
    situationNotes({ ...defaultSituation, ground }, null, { standing: true }).find((note) => note.id === 'shadow').text;
  assert.match(shadow('plain'), /Aucune ombre portée/);
  // The light of a photographed place is its own: the view never passes it off as the site's.
  assert.match(shadow('garden'), /ne disent rien de l’ensoleillement de votre site/);
});

test('the eye stands at the chosen distance and height, on the chosen side', () => {
  const ground = groundLevel(panel, 150);
  assert.equal(ground, -1050);
  const front = situationPose({ ...square, clearance_mm: 150 }, panel, ground, canvas);
  assert.deepEqual(front.position, [0, 600, 3000]);
  assert.equal(front.fov, EYE_FOV);
  const back = situationPose({ ...square, side: 'back' }, panel, -900, canvas);
  near(back.position[2], -3000, 1e-6, 'behind the rear face');
  // From the front, the observer's right is +X; from behind it is −X. The distance stays the same.
  for (const [side, sign] of [
    ['front', 1],
    ['back', -1],
  ]) {
    const { position } = situationPose({ ...square, side, angle_deg: 30 }, panel, -900, canvas);
    near(position[0], sign * 1500, 1e-6, side);
    near(Math.hypot(position[0], position[2]), 3000, 1e-6, side);
  }
});

test('twice as far, the panel is drawn half as high', () => {
  const height = (distance_mm) => {
    const pose = situationPose({ ...square, distance_mm, eye_mm: 900 }, panel, -900, canvas);
    return pixel(pose, [0, -900, 0]).y - pixel(pose, [0, 900, 0]).y;
  };
  near(height(3000) / height(6000), 2, 1e-6, 'ratio');
});

test('the target stands on the panel axis, behind it or on the observer side', () => {
  const at = (side, target_side) => Math.sign(targetZ({ ...square, side, target_side }));
  assert.deepEqual(
    [at('front', 'behind'), at('front', 'before'), at('back', 'behind'), at('back', 'before')],
    [-1, 1, 1, -1],
  );
  assert.equal(targetAtEye(defaultSituation), false);
  const blocking = { ...square, target_side: 'before', target_distance_mm: 3000 };
  assert.equal(targetAtEye(blocking), true);
  assert.ok(situationNotes(blocking, null, { standing: true }).some((note) => note.text.includes('non dessinée')));
});

// A level camera 1 500 mm above the ground, 4 000 mm from a 2 000 mm post, focal length 1 200 px, on a 1 600 × 1 200
// photo whose horizon is 100 px above the middle. The post stands 300 px right of the centre.
const shot = { width: 1600, height: 1200, horizon: 500 / 1200, foot: { x: 1100 / 1600, y: (500 + 450) / 1200 } };
const marked = { ...shot, top: (500 - 150) / 1200, reference_mm: 2000 };

test('a photo without a complete size reference gives no scale and says what is missing', () => {
  for (const [missing, photo] of [
    ['horizon', { ...marked, horizon: undefined }],
    ['pied', { ...marked, foot: undefined }],
    ['haut', { ...marked, top: undefined }],
    ['hauteur réelle', { ...marked, reference_mm: undefined }],
    ['nettement', { ...marked, top: marked.foot.y - 0.01 }],
    ['sous l’horizon', { ...marked, horizon: 0.9 }],
  ]) {
    const scale = photoScale(photo);
    assert.equal(scale.scaled, false, missing);
    assert.ok(scale.missing.includes(missing), scale.missing);
    const notes = situationNotes(defaultSituation, site('two_posts'), { photo, standing: true }),
      shown = notes.map((note) => note.text).join(' ') + situationCaption(defaultSituation, photo, true);
    assert.match(shown, /aucune mesure/);
    // Neither a distance, nor an eye height, nor a target: nothing that reads as a dimension.
    assert.doesNotMatch(shown, /\d (m|mm)\b/);
    assert.ok(!notes.some((note) => note.id === 'target' || note.id === 'view'));
  }
});

test('horizon and reference give back the camera that took the photo', () => {
  const scale = photoScale(marked);
  assert.equal(scale.scaled, true);
  near(scale.pxPerMm, 0.3, 1e-9, 'pixels per millimetre');
  near(scale.eye_mm, 1500, 1e-6, 'eye height');
  const setting = { ...square, distance_mm: 4000 };
  for (const size of [canvas, { width: 400, height: 900 }, { width: 1600, height: 1200 }]) {
    const pose = situationPose(setting, panel, -900, size, marked),
      shown = Math.min(size.width / 1600, size.height / 1200),
      onPhoto = ({ x, y }) => [(x - pose.frame.x) / shown, (y - pose.frame.y) / shown];
    // The panel stands on the foot of the reference, 1 800 mm high at 0.3 px/mm.
    const [footX, footY] = onPhoto(pixel(pose, [0, -900, 0], size)),
      [topX, topY] = onPhoto(pixel(pose, [0, 900, 0], size));
    near(footX, 1100, 0.01, 'foot x');
    near(footY, 950, 0.01, 'foot y');
    near(topX, 1100, 0.01, 'vertical');
    near(topY, 950 - 540, 0.01, 'top y');
    // A point 2 m further away on the ground: the focal length is that of the photo.
    const [, further] = onPhoto(pixel(pose, [0, -900, -2000], size));
    near(further, 500 + (1200 * 1500) / 6000, 0.01, 'depth');
  }
});

test('a recorded sightline measurement sets the same scene, and an incomplete one nothing', () => {
  const scene = {
    observer_distance_mm: 4000,
    observer_eye_mm: 1600,
    target_distance_mm: 2500,
    target_top_mm: 1200,
    ground_clearance_mm: 100,
  };
  assert.deepEqual(fromMeasurement(scene), {
    distance_mm: 4000,
    eye_mm: 1600,
    target_distance_mm: 2500,
    clearance_mm: 100,
    angle_deg: 0,
    target: 'seated',
    target_side: 'behind',
  });
  // Measured from the side: the eye stands where it was, at its own distance.
  const aside = fromMeasurement({ ...scene, observer_x_mm: 450 + 3000, assembly_width_mm: 900 });
  assert.deepEqual([aside.distance_mm, aside.angle_deg], [5000, 37]);
  assert.equal(fromMeasurement({ ...scene, observer_x_mm: 20000, assembly_width_mm: 900, observer_distance_mm: 500 }), null);
  assert.equal(fromMeasurement(undefined), null);
  assert.equal(fromMeasurement({ ...scene, observer_eye_mm: null }), null);
  // The measurement accepts 100 mm; this view starts at 500 mm.
  assert.equal(fromMeasurement({ ...scene, observer_distance_mm: 100 }), null);
});

test('only declared supports are drawn, and none is said to be calculated', () => {
  const bars = (value, floor = -900) => supportBars(value, 900, 1800, 3, floor);
  assert.equal(bars(null).length, 0);
  assert.equal(bars(site('two_posts')).length, 2);
  assert.equal(bars(site('top_bottom_rails')).length, 2);
  assert.equal(bars(site('four_edges')).length, 4);
  assert.equal(bars(site('posts_with_brackets', { brackets_per_edge: 3 })).length, 8);
  assert.equal(bars(site('ground_stakes', { embedment_mm: 200 })).length, 0);
  // Posts reach a lower ground, and every bar stays behind the panel's rear face.
  const [post] = bars(site('two_posts'), -1050);
  near(post.y - post.height / 2, -1050, 1e-9, 'post foot');
  const stiffened = site('two_posts', {
    horizontal_stiffeners: {
      count: 2,
      profile: 'Tube',
      section: { shape: 'tube', depth_mm: 60, breadth_mm: 40, wall_mm: 3 },
    },
  });
  const traverses = bars(stiffened).slice(2);
  assert.deepEqual(
    traverses.map(({ y, height, depth }) => [Math.round(y), height, depth]),
    [
      [-300, 40, 60],
      [300, 40, 60],
    ],
  );
  for (const bar of bars(stiffened)) assert.ok(bar.z + bar.depth / 2 <= -1.5 + 1e-9);
  const said = (value) =>
    situationNotes(defaultSituation, value, { standing: true }).find((note) => note.id === 'supports').text;
  assert.match(said(null), /aucun support n’est dessiné/);
  assert.match(said(stiffened), /deux poteaux, 2 traverses\. .*non calculées/);
  assert.equal(groundLevel(panel, 500, site('ground_stakes', { embedment_mm: 200 })), -700);
});

test('a moved camera is no longer said to be at the chosen distance', () => {
  const texts = (standing) =>
    situationNotes(defaultSituation, null, { standing }).map((note) => note.text)[0] +
    situationCaption(defaultSituation, undefined, standing);
  assert.match(texts(true), /3,00 m/);
  assert.doesNotMatch(texts(false), /3,00 m/);
});

test('the lines of an exported image wrap between words and lose none', () => {
  const measure = (text) => text.length,
    lines = ['court', 'une ligne bien trop longue pour la largeur', 'anticonstitutionnellement'];
  const wrapped = wrapLines(lines, 16, measure);
  assert.equal(wrapped.join(' '), lines.join(' '));
  assert.ok(wrapped.every((line) => line.length <= 16 || !line.includes(' ')));
});

test('the set of a situation is drawn as asked and released with the view', async (t) => {
  // No photographed person here: the plain mannequin takes its place.
  t.mock.method(console, 'warn', () => {});
  const image = { width: 4, height: 4 },
    set = {
      floor: -1050,
      ground: 'plain',
      supports: site('two_posts'),
      target: { kind: 'seated', z: -2000 },
      shadow: false,
    };
  const shown = async (change) => {
    const scene = new THREE.Scene(),
      key = new THREE.DirectionalLight();
    key.castShadow = true;
    scene.add(key);
    const presentation = createPresentation(scene, 900, 1800, 3, 'site', undefined, undefined, { ...set, ...change });
    await new Promise((resolve) => setTimeout(resolve, 20));
    const roles = presentation.group.children.map((item) => item.userData.role).filter(Boolean),
      figure = presentation.group.children.find((item) => item.userData.role === 'target'),
      casts = key.castShadow;
    let expected = 0,
      released = 0;
    presentation.group.traverse((item) => {
      if (!item.isMesh) return;
      for (const resource of [item.geometry, item.material]) {
        expected++;
        resource.addEventListener('dispose', () => released++);
      }
    });
    const box = figure && new THREE.Box3().setFromObject(figure);
    presentation.dispose();
    assert.equal(released, expected);
    assert.deepEqual([scene.children, scene.fog, key.castShadow], [[key], null, true]);
    return { roles, casts, box };
  };
  const plain = await shown({});
  assert.deepEqual(plain.roles, ['ground', 'support', 'support', 'target']);
  assert.equal(plain.casts, false);
  near(plain.box.min.y, -1050.1, 12, 'the target stands on the ground');
  near(plain.box.max.y, -1050 + 1300, 2, 'and is 1.30 m tall seated');
  assert.equal((await shown({ shadow: true })).casts, true);
  // A place that cannot be read leaves the plain ground.
  assert.deepEqual((await shown({ supports: null, target: null, ground: 'garden' })).roles, ['ground']);
  // On a photo: no drawn ground, and nobody beside a panel whose size means nothing.
  const photo = { id: 'p', image, scaled: false };
  assert.deepEqual((await shown({ photo })).roles, ['photo', 'support', 'support']);
  assert.deepEqual((await shown({ photo, shadow: true })).roles, ['photo', 'support', 'support']);
  assert.deepEqual((await shown({ photo: { ...photo, scaled: true }, shadow: true, supports: null })).roles, [
    'photo',
    'ground',
    'target',
  ]);
});

test('the published people stand at the heights their labels give', () => {
  const file = (name) => {
    const bytes = readFileSync(new URL(`../public/materials/figure-${name}.bin`, import.meta.url));
    return bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  };
  for (const [name, height] of [
    ['standing', 1750],
    ['seated', 1300],
  ]) {
    const source = readPerson(file(name)),
      figure = person(source),
      box = new THREE.Box3().setFromObject(figure.mesh);
    near(box.min.y, 0, 10, `${name}: feet on the ground`);
    near(box.max.y, height, 1, `${name}: height`);
    assert.ok(source.opaque < source.index.length && Math.max(...source.index) < source.position.length / 3);
    figure.dispose();
  }
  assert.throws(() => readPerson(file('seated').slice(0, -2)), /illisible/);
});

test('the lights of the places agree with the published pictures', () => {
  const { places } = JSON.parse(readFileSync(new URL('../public/materials/manifest.json', import.meta.url)));
  assert.deepEqual(Object.keys(places).sort(), Object.keys(PLACES).sort());
  for (const [id, { exposure, sun }] of Object.entries(places)) {
    const place = PLACES[id];
    assert.equal(place.exposure, exposure);
    if (!sun) continue;
    near((Math.asin(place.sun.direction.y) * 180) / Math.PI, sun.elevation_deg, 0.1, `${id}: height of the sun`);
    assert.equal(place.sun.intensity, sun.irradiance);
    assert.equal(place.shaded, sun.shaded);
  }
  // Someone looking at the front face of the default garden has the sun on it.
  assert.ok(PLACES.garden.sun.direction.z > 0.2);
});

test('the supports come from the site recorded beside the settings', () => {
  const posts = site('two_posts');
  const snapshot = {
    path: '/projects/a',
    project: { settings: { panel_width_mm: 900 }, site: posts },
    report: { panels: [{}, {}] },
    privacy_measurement: { scene: { observer_eye_mm: 1600 } },
  };
  assert.deepEqual(situatedProject(snapshot), {
    key: '/projects/a',
    site: posts,
    panels: 2,
    measured: { observer_eye_mm: 1600 },
  });
  assert.deepEqual(situatedProject({ path: '/b', project: { settings: {} }, report: null }), {
    key: '/b',
    site: null,
    panels: 1,
    measured: undefined,
  });
});
