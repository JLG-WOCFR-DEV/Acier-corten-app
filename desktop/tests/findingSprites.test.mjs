import './sourceLoader.mjs';
import assert from 'node:assert/strict';
const { test } = await import('node:test');
const { findingSprites } = await import('../src/view3d/findingSprites.ts');

const plate = { width_mm: 900, height_mm: 1800, thickness_mm: 3 };

test('findings sit on the front face of the centred plate, drawing Y down turned up', () => {
  const findings = [
    { code: 'THIN_METAL', position_mm: [0, 0] },
    { code: 'CLOSE_CUTS', position_mm: [900, 1800] },
    { code: 'CANTILEVER', position_mm: [450, 300] },
  ];
  assert.deepEqual(
    findingSprites(plate, findings).map((sprite) => sprite.position),
    [
      [-450, 900, 1.5],
      [450, -900, 1.5],
      [0, 600, 1.5],
    ],
  );
});

test('numbers follow the report like the 2D markers, skipping unplaced and off-format findings', () => {
  const findings = [
    { code: 'EMPTY' },
    { code: 'THIN_METAL', position_mm: [10, 20] },
    { code: 'OFF', position_mm: [-1, 20] },
    { code: 'NAN', position_mm: [NaN, 20] },
    { code: 'CLOSE_CUTS', position_mm: [30, 40] },
  ];
  const sprites = findingSprites(plate, findings);
  assert.deepEqual(
    sprites.map((sprite) => sprite.number),
    [2, 5],
  );
  assert.equal(sprites[1].finding, findings[4]);
});

test('on a calculated result the discs follow the amplified deformation of the nearest node', () => {
  const result = {
    ...plate,
    kind: 'result',
    // Mesh nodes are Y up from the bottom-left corner.
    positions_mm: [
      [0, 0, 0],
      [900, 0, 0],
      [450, 1500, 2],
    ],
    displacements_mm: [
      [0, 0, 0],
      [0, 0, 0],
      [0.1, 0, 4],
    ],
  };
  const findings = [{ code: 'THIN_METAL', position_mm: [450, 300] }];
  assert.deepEqual(findingSprites(result, findings).map((s) => s.position), [[0, 600, 3.5]]);
  assert.deepEqual(findingSprites(result, findings, 10).map((s) => s.position), [[1, 600, 43.5]]);
  // Geometry previews have no mesh: the front face, whatever the amplification.
  assert.deepEqual(findingSprites(plate, findings, 10).map((s) => s.position), [[0, 600, 1.5]]);
});
