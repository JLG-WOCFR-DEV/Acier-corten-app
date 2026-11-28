import {test} from 'node:test';
import assert from 'node:assert/strict';
import {solidGeometry} from '../src/plateGeometry.ts';
import {prepareBendGeometry} from '../src/bendGeometry.ts';
import {defaultBend} from '../src/workshopBendingModel.ts';
import {packSolidInput, tiledSolidBuffers, unpackSolidInput} from '../src/tiledSolid.ts';

const closed = (ring) => [...ring, ring[0]];
const rect = (x0, y0, x1, y1) => closed([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]);
function ringArea(ring) {
  let area = 0;
  for (let i = 0; i + 1 < ring.length; i++) area += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1];
  return area / 2;
}
const surface = (polygons) => polygons.reduce((sum, p) => sum + Math.abs(ringArea(p.outer)) - p.holes.reduce((s, h) => s + Math.abs(ringArea(h)), 0), 0);

// 57 × 117 = 6 669 round holes on a 15 mm pitch: ten pitches per 150 mm tile, so
// every hole lies inside one tile and the tile pieces can be written directly.
function denseScene() {
  const width = 900, height = 1800, size = 150, pitch = 15, xs = [], ys = [];
  for (let x = 0; x <= width; x += size) xs.push(x);
  for (let y = 0; y <= height; y += size) ys.push(y);
  const holes = new Map();
  for (let i = 0; i < 57; i++)
    for (let j = 0; j < 117; j++) {
      const cx = 22.5 + i * pitch, cy = 22.5 + j * pitch;
      const ring = [...Array(16)].map((_, k) => [cx + 5 * Math.cos((k * Math.PI) / 8), cy + 5 * Math.sin((k * Math.PI) / 8)]);
      const key = `${Math.floor(cx / size)}:${Math.floor(cy / size)}`;
      holes.set(key, [...(holes.get(key) ?? []), closed(ring)]);
    }
  const pieces = [];
  for (let a = 0; a + 1 < xs.length; a++)
    for (let b = 0; b + 1 < ys.length; b++)
      pieces.push({outer: rect(xs[a], ys[b], xs[a + 1], ys[b + 1]), holes: holes.get(`${a}:${b}`) ?? []});
  const polygons = [{outer: rect(0, 0, width, height), holes: [...holes.values()].flat()}];
  return {kind: 'geometry', width_mm: width, height_mm: height, thickness_mm: 3, polygons,
    tiles: {size_mm: size, x_mm: xs, y_mm: ys, polygons: pieces}};
}

// One square hole straddles the joint at x = 150: the tiles turn it into two notches.
const straddling = {kind: 'geometry', width_mm: 300, height_mm: 150, thickness_mm: 2,
  polygons: [{outer: rect(0, 0, 300, 150), holes: [rect(140, 40, 160, 60)]}],
  tiles: {size_mm: 150, x_mm: [0, 150, 300], y_mm: [0, 150], polygons: [
    {outer: closed([[0, 0], [150, 0], [150, 40], [140, 40], [140, 60], [150, 60], [150, 150], [0, 150]]), holes: []},
    {outer: closed([[150, 0], [300, 0], [300, 150], [150, 150], [150, 60], [160, 60], [160, 40], [150, 40]]), holes: []},
  ]}};

function measure(geometry) {
  const p = geometry.getAttribute('position'), index = geometry.getIndex().array, [faces, walls] = geometry.groups;
  const vertex = (i) => [p.getX(i), p.getY(i), p.getZ(i)];
  let volume = 0, top = 0;
  const wallSegments = [];
  for (const group of [faces, walls])
    for (let i = group.start; i < group.start + group.count; i += 3) {
      const [a, b, c] = [index[i], index[i + 1], index[i + 2]].map(vertex);
      volume += (a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6;
      const flat = ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2;
      if (group === faces) {
        assert.ok(a[2] === b[2] && b[2] === c[2], 'faces stay horizontal');
        if (a[2] > 0) top += flat;
      } else {
        assert.ok(Math.abs(flat) < 1e-9, 'walls stay vertical');
        wallSegments.push([a, b, c]);
      }
    }
  return {volume, top, wallSegments};
}

// Every wall must stand on an edge of an original contour, never on a tile joint.
function assertWallsOnContours(data, wallSegments) {
  const dx = data.width_mm / 2, dy = data.height_mm / 2, edges = [];
  for (const polygon of data.polygons)
    for (const ring of [polygon.outer, ...polygon.holes])
      for (let i = 0; i + 1 < ring.length; i++) edges.push([ring[i], ring[i + 1]]);
  const onEdge = ([x, y], [[ax, ay], [bx, by]]) => {
    const length = Math.hypot(bx - ax, by - ay), t = ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / length ** 2;
    // Float32 positions: a micrometre of tolerance along and across the edge.
    const slack = 1e-3 / length;
    return t > -slack && t < 1 + slack && Math.abs((x - ax) * (by - ay) - (y - ay) * (bx - ax)) / length < 1e-3;
  };
  for (const triangle of wallSegments) {
    const points = triangle.map(([x, y]) => [x + dx, y + dy]);
    assert.ok(edges.some((edge) => points.every((point) => onEdge(point, edge))), `wall off contour at ${points[0]}`);
  }
}

test('tiled faces keep the area and volume of the straddled plate, with no wall at the joint', () => {
  const g = solidGeometry(straddling), {volume, top, wallSegments} = measure(g), area = 300 * 150 - 400;
  assert.ok(Math.abs(top - area) < 1e-6);
  assert.ok(Math.abs(volume - area * 2) < 1e-6);
  assertWallsOnContours(straddling, wallSegments);
  // Four plate and four hole edges; the two of each that cross the joint are split there.
  assert.equal(wallSegments.length, 2 * (4 + 2 + 4 + 2));
  assert.equal(g.groups[0].materialIndex, 0);assert.equal(g.groups[1].materialIndex, 1);
  g.dispose();
});

test('a dense plate of 6 669 holes builds in well under half a second with exact area and volume', () => {
  const data = denseScene(), expected = surface(data.polygons);
  assert.equal(data.polygons[0].holes.length, 6669);
  assert.ok(Math.abs(surface(data.tiles.polygons) - expected) < 1e-6);
  solidGeometry(straddling).dispose(); // Warm up the triangulation code once.
  // Best of three, so a busy machine does not fail the budget; the first build is logged too.
  const times = [];
  let g;
  for (let run = 0; run < 3; run++) {
    g?.dispose();
    const start = performance.now();
    g = solidGeometry(data);
    times.push(performance.now() - start);
  }
  console.log(`6 669 trous : ${times.map((t) => t.toFixed(0)).join(', ')} ms`);
  assert.ok(Math.min(...times) < 500, `${Math.min(...times).toFixed(0)} ms`);
  const {volume, top, wallSegments} = measure(g);
  assert.ok(Math.abs(top - expected) / expected < 1e-6, `${top} vs ${expected}`);
  assert.ok(Math.abs(volume - expected * 3) / (expected * 3) < 1e-6);
  assertWallsOnContours({...data, polygons: [{outer: data.polygons[0].outer, holes: []}, ...data.polygons[0].holes.map((h) => ({outer: h, holes: []}))]}, wallSegments.slice(0, 2000));
  // Plate edges split at the 5 + 11 interior grid lines they cross, twice each.
  assert.equal(wallSegments.length, 2 * (4 + 2 * 5 + 2 * 11 + 6669 * 16));
  g.dispose();
});

test('packed scenes cross to a worker unchanged and give the same buffers', () => {
  const packed = packSolidInput(straddling), round = unpackSolidInput(packed);
  assert.deepEqual(round.polygons, straddling.polygons);
  assert.deepEqual(round.tiles, straddling.tiles);
  const direct = tiledSolidBuffers(straddling), viaWorker = tiledSolidBuffers(round);
  assert.deepEqual(viaWorker.positions, direct.positions);
  assert.deepEqual(viaWorker.index, direct.index);
});

test('scenes written before tiles keep the single extrusion', () => {
  const {tiles, ...legacy} = straddling, g = solidGeometry(legacy);
  assert.equal(tiles.polygons.length, 2);
  assert.equal(g.getIndex(), null);
  const p = g.getAttribute('position');
  let volume = 0;
  for (let i = 0; i < p.count; i += 3) {
    const [a, b, c] = [i, i + 1, i + 2].map((k) => [p.getX(k), p.getY(k), p.getZ(k)]);
    volume += (a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6;
  }
  assert.ok(Math.abs(volume - (300 * 150 - 400) * 2) < 1e-6);
  g.dispose();
});

test('the bend preview cuts tiled solids triangle by triangle, faces and walls apart', () => {
  const data = {...straddling, schema_version: 1, panel: 1, current: true, mass_kg: 1, weight_N: 9.8};
  const prepared = prepareBendGeometry(data, defaultBend(data)), g = prepared.geometry;
  assert.equal(g.getIndex(), null);
  assert.deepEqual(g.groups.map((group) => group.materialIndex), [0, 1]);
  assert.equal(g.groups[0].count + g.groups[1].count, g.getAttribute('position').count);
  g.dispose();
});
