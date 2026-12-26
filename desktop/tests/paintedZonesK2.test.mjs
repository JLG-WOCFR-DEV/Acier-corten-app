import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Effect } from 'effect';
import { isPolygonZone, isValidZone, sameZones, zoneCentroid } from '../src/protectedZones.ts';
import { paintedPolygonFromStroke } from '../src/paintedStroke.ts';
import { drawableZones } from '../src/planLayers.ts';
import { decodeWorkerPayload } from '../src/services/workerContracts.ts';
import { WorkerContractError } from '../src/services/workerErrors.ts';

test('K2 paintedPolygonFromStroke simplifies concave strokes and resolves self-crossings safely', () => {
  // Concave L-shaped stroke around a detail: stays valid, clamped and concave (> 4 vertices).
  const lStroke = [
    { x: 30, y: 70 },
    { x: 45, y: 70 },
    { x: 60, y: 70 },
    { x: 60, y: 82 },
    { x: 42, y: 82 },
    { x: 42, y: 120 },
    { x: 30, y: 120 },
    { x: 30, y: 95 },
  ];
  const poly = paintedPolygonFromStroke(lStroke, 100, 200);
  assert.ok(poly && isPolygonZone(poly));
  assert.ok(poly.length >= 5 && poly.length <= 48);
  assert.equal(isValidZone(poly), true);

  // Self-intersecting figure-8 stroke falls back cleanly to a simple valid convex hull.
  const figure8 = [
    { x: 10, y: 10 },
    { x: 40, y: 40 },
    { x: 40, y: 10 },
    { x: 10, y: 40 },
  ];
  const resolved = paintedPolygonFromStroke(figure8, 100, 200);
  assert.ok(resolved && isValidZone(resolved));
  assert.equal(resolved.length, 4);

  // Degenerate collinear stroke returns null.
  assert.equal(
    paintedPolygonFromStroke(
      [
        { x: 10, y: 10 },
        { x: 20, y: 10 },
        { x: 30, y: 10 },
      ],
      100,
      200,
    ),
    null,
  );
});

test('K2 drawableZones, sameZones and zoneCentroid handle mixed rectangles and painted polygons', () => {
  const rect = [10, 20, 30, 40];
  const poly = [
    [50, 10],
    [80, 10],
    [65, 40],
  ];
  const invalidPoly = [
    [10, 10],
    [20, 10],
  ];
  const mixed = [rect, poly];
  assert.equal(drawableZones([rect, poly, invalidPoly]).length, 2);
  assert.equal(sameZones(mixed, [rect, poly]), true);
  assert.equal(
    sameZones(mixed, [
      rect,
      [
        [50, 10],
        [81, 10],
        [65, 40],
      ],
    ]),
    false,
  );
  assert.deepEqual(zoneCentroid(rect), [25, 40]);
  assert.deepEqual(zoneCentroid(poly), [65, 20]);
});

test('K2 Effect worker contracts accept mixed rectangle/painted zones and fail closed on invalid polygons', async () => {
  const poly = [
    [30, 70],
    [60, 70],
    [60, 82],
    [42, 82],
    [42, 120],
    [30, 120],
  ];
  const validReq = {
    operation: 'apply_correction',
    path: '/projet',
    proposal: 'proposal-123456789abc',
    preserved_zones: [[5, 5, 10, 10], poly],
  };
  assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(validReq)), validReq);

  for (const bad of [
    [
      [
        [5, 5],
        [10, 5],
      ],
    ], // < 3 vertices
    [
      [
        [5, 5],
        [10, 5],
        [20, 5],
      ],
    ], // collinear zero area
    [
      [
        [-1, 5],
        [10, 5],
        [10, 15],
      ],
    ], // negative coord
    Array.from({ length: 17 }, (_, i) => [
      [2, i * 2],
      [10, i * 2],
      [6, i * 2 + 1.5],
    ]), // > 16 zones
  ]) {
    await assert.rejects(
      Effect.runPromise(decodeWorkerPayload({ ...validReq, preserved_zones: bad })),
      WorkerContractError,
    );
  }
});

test('K2 UI provides both painted contour drawing and a complete keyboard vertex editor', () => {
  const editor = readFileSync(new URL('../src/ProtectedZonesEditor.tsx', import.meta.url), 'utf8');
  const drawing = readFileSync(new URL('../src/ProtectedZoneDrawing.tsx', import.meta.url), 'utf8');
  assert.match(editor, /Ajouter un contour peint/);
  assert.match(editor, /Sommet \{vIdx \+ 1\} X/);
  assert.match(editor, /Sommet \{vIdx \+ 1\} Y/);
  assert.match(editor, /Ajouter un sommet au contour/);
  assert.match(editor, /Retirer le sommet/);
  assert.match(drawing, /Contour peint/);
  assert.match(drawing, /<polygon/);
});
