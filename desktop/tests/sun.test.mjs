import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {backlitFacing, defaultSun, facings, parseSun, serializeSun, shadowFrame, skylight, sunCaption, sunDirection, sunlight, sunPosition, sunSide} from '../src/view3d/sun.ts';
import {PLACES} from '../src/view3d/places.ts';

const near = (a, b, tolerance, label) => assert.ok(Math.abs(a - b) <= tolerance, `${label}: ${a} vs ${b}`);

test('solar noon reaches 90° − latitude + declination, due south', () => {
  // Solstices and equinox at 48° N: 65.4°, 18.6° and 42°.
  for (const [month, expected] of [[6, 65.44], [12, 18.56], [3, 42]]) {
    const noon = sunPosition({month, hour: 12, latitude: 48});
    near(noon.elevation, expected, 0.8, `month ${month}`);
    near(noon.azimuth, 180, 1e-6, `azimuth ${month}`);
  }
});

test('the morning sun is east of south and the afternoon mirrors it; June sunrise is just after 4 h', () => {
  const morning = sunPosition({month: 6, hour: 9, latitude: 48}),
    afternoon = sunPosition({month: 6, hour: 15, latitude: 48});
  assert.ok(morning.azimuth > 90 && morning.azimuth < 180);
  near(morning.azimuth + afternoon.azimuth, 360, 1e-6, 'symmetry');
  near(morning.elevation, afternoon.elevation, 1e-9, 'elevation');
  assert.ok(sunPosition({month: 6, hour: 4, latitude: 48}).elevation < 0);
  assert.ok(sunPosition({month: 6, hour: 4.5, latitude: 48}).elevation > 0);
  // Northern summer: the sun rises north of east.
  assert.ok(sunPosition({month: 6, hour: 4.5, latitude: 48}).azimuth < 90);
});

test('scene direction: front face +Z towards its bearing, east on the right of a south-facing panel', () => {
  const noon = sunDirection({elevation: 30, azimuth: 180}, 'S');
  near(noon.x, 0, 1e-12, 'x');
  assert.ok(noon.z > 0 && noon.y > 0);
  near(noon.length(), 1, 1e-12, 'unit');
  assert.ok(sunDirection({elevation: 30, azimuth: 90}, 'S').x > 0);
  // The same noon sun lights a north-facing panel from behind.
  assert.ok(sunDirection({elevation: 30, azimuth: 180}, 'N').z < 0);
  assert.ok(sunDirection({elevation: 30, azimuth: 90}, 'E').z > 0.8);
});

test('the shadow box holds the scene and its whole floor shadow, even for a low sun', () => {
  const box = new THREE.Box3(new THREE.Vector3(-500, -900, -50), new THREE.Vector3(500, 900, 5));
  for (const elevation of [70, 25, 8]) {
    const direction = sunDirection({elevation, azimuth: 230}, 'S'),
      frame = shadowFrame(direction, box, -900),
      camera = new THREE.OrthographicCamera(frame.left, frame.right, frame.top, frame.bottom, frame.near, frame.far);
    camera.position.copy(frame.center).addScaledVector(direction, frame.distance);
    camera.lookAt(frame.center);
    camera.updateMatrixWorld();
    const top = new THREE.Vector3(500, 900, 5),
      cast = top.clone().addScaledVector(direction, -(top.y + 900) / direction.y);
    for (const point of [box.min, box.max, top, cast]) {
      const ndc = point.clone().project(camera);
      for (const value of ndc.toArray()) assert.ok(Math.abs(value) <= 1, `elevation ${elevation}: ${ndc.toArray()}`);
    }
  }
  // Near the horizon the shadow is cut instead of stretching the box without end.
  const grazing = shadowFrame(sunDirection({elevation: 0.5, azimuth: 180}, 'S'), box, -900);
  assert.ok(grazing.far - grazing.near < 40 * 1800);
});

test('daylight dims and warms towards the horizon and is off below it', () => {
  assert.equal(sunlight(-3).scale, 0);
  assert.equal(sunlight(40).scale, 1);
  assert.ok(sunlight(5).scale < 1 && sunlight(5).scale > 0);
  assert.ok(sunlight(3).color.b < sunlight(40).color.b);
});

test('settings are stored, validated and described', () => {
  const custom = {month: 12, hour: 9.5, facing: 'SE', latitude: 43.5};
  assert.deepEqual(parseSun(serializeSun(custom)), custom);
  assert.deepEqual(parseSun(null), defaultSun);
  assert.deepEqual(parseSun('{"schema_version":1,"month":13,"hour":9,"facing":"S","latitude":48}'), defaultSun);
  assert.deepEqual(parseSun(serializeSun({...custom, facing: 'up'})), defaultSun);
  assert.match(sunCaption(custom), /21 décembre, 9 h 30 solaire, face avant vers sud-est, latitude 43.5° N · hauteur \d+°/);
  assert.match(sunCaption({...custom, hour: 4}), /sous l’horizon/);
});

test('the backlight turns the front face away from the sun at any hour, and the caption says so', () => {
  for (const month of [3, 6, 12])
    for (let hour = 9; hour <= 15; hour++) {
      const position = sunPosition({month, hour, latitude: 48}),
        facing = backlitFacing(position.azimuth);
      assert.ok(facings.some((f) => f.id === facing));
      assert.equal(sunSide(position, facing), 'behind', `${month}, ${hour} h`);
      assert.match(sunCaption({month, hour, latitude: 48, facing}), /contre-jour$/);
    }
  assert.equal(backlitFacing(180), 'N');
  assert.equal(backlitFacing(359), 'S');
  assert.equal(sunSide({elevation: 20, azimuth: 180}, 'S'), 'front');
  assert.equal(sunSide({elevation: 20, azimuth: 90}, 'S'), 'along');
});

test('a photographed place keeps its light by day, warms near the horizon and turns blue at night', () => {
  const light = (elevation) => skylight(elevation).toArray(),
    level = (elevation) => light(elevation).reduce((sum, c) => sum + c, 0);
  assert.deepEqual(light(40), [1, 1, 1]);
  const low = light(3),
    night = light(-20);
  assert.ok(low[0] > low[2] * 1.1, 'warm');
  assert.ok(night[2] > night[0] * 1.5, 'blue');
  assert.ok(night.every((c) => c > 0.1), 'the panel stays readable');
  for (let e = -12; e < 24; e += 2) assert.ok(level(e + 2) >= level(e), `${e}°`);
});

test('the first garden shown has its sun on the side of the photographed one', () => {
  const sun = sunDirection(sunPosition(defaultSun), defaultSun.facing),
    seen = PLACES.garden.sun.direction,
    turn = (v) => (Math.atan2(v.x, v.z) * 180) / Math.PI;
  assert.ok(Math.abs(turn(sun) - turn(seen)) < 5, `${turn(sun)} / ${turn(seen)}`);
  assert.equal(sunSide(sunPosition(defaultSun), defaultSun.facing), 'front');
});
