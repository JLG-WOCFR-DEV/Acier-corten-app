import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { framingInput, photoInput, revisionsOfPicture } from '../src/importFraming.ts';
import {
  coarsestMm,
  homography,
  initialCorners,
  moveCorner,
  straightenPixels,
  validCorners,
} from '../src/straighten.ts';
import { decodeWorkerPayload, decodeWorkerResponse } from '../src/services/workerContracts.ts';
import { journalMutationOperations } from '../src/projectSession.ts';

const python =
  process.env.ACIER_CORTEN_BASE_PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python', import.meta.url));
const replies = JSON.parse(
  execFileSync(python, ['-I', fileURLToPath(new URL('./straighten.fixture.py', import.meta.url))], {
    encoding: 'utf8',
    maxBuffer: 20 * 1024 * 1024,
  }),
);
const decode = (value, operation) => Effect.runPromise(decodeWorkerResponse(value, operation));
const corners = replies.request.corners;

test('the engine replies are accepted, before, after and once undone', async () => {
  await Effect.runPromise(decodeWorkerPayload(replies.request));
  const created = await decode(replies.created, 'new_project');
  const straightened = await decode(replies.straightened, 'straighten_photo');
  const analysed = await decode(replies.analysed, 'analyze');
  const undone = await decode(replies.undone, 'undo');
  assert.ok(journalMutationOperations.includes('straighten_photo'));
  // The photograph stays the picture to place corners on; the drawing is placed from the straightened one.
  assert.deepEqual(photoInput(created), { image: created.original_image, width: 900, height: 1100 });
  assert.deepEqual(photoInput(straightened).corners, corners);
  assert.equal(photoInput(analysed).image, created.original_image);
  assert.equal(framingInput(created).image, created.original_image);
  assert.equal(framingInput(straightened).image, straightened.source_image);
  assert.notEqual(straightened.source_image, created.original_image);
  assert.equal(analysed.panels[0].metrics.metal_components, 1);
  assert.equal(photoInput(undone).corners, undefined);
  assert.equal(framingInput(undone).image, created.original_image);
});

test('impossible corners never leave the interface', async () => {
  for (const wrong of [corners.slice(0, 3), [[-0.1, 0], ...corners.slice(1)], [['0', 0], ...corners.slice(1)]])
    await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...replies.request, corners: wrong })));
  const [a, b, c, d] = corners;
  assert.ok(validCorners(corners) && validCorners(initialCorners()));
  for (const wrong of [
    [b, a, d, c],
    [a, c, b, d],
    [
      [0.2, 0.2],
      [0.8, 0.2],
      [0.4, 0.3],
      [0.2, 0.8],
    ],
    [
      [0.1, 0.1],
      [0.5, 0.1],
      [0.9, 0.1],
      [0.1, 0.9],
    ],
  ])
    assert.equal(validCorners(wrong), false);
  assert.deepEqual(moveCorner(corners, 1, 1.4, -0.2)[1], [1, 0]);
  assert.deepEqual(moveCorner(corners, 1, 1.4, -0.2)[0], corners[0]);
});

test('the preview uses the engine’s perspective', () => {
  homography(corners, 900, 1100).forEach((value, i) =>
    assert.ok(Math.abs(value - replies.homography[i]) <= 1e-9 * Math.max(1, Math.abs(value))),
  );
  // Detail stated by the interface and recorded by the engine: the same, within the rounding to whole pixels.
  const { density, size_px } = replies.straightened.project.source.straightening;
  const engine = 600 / size_px[0] / density;
  assert.ok(Math.abs(coarsestMm(corners, { width: 900, height: 1100 }, 600, 1200) / engine - 1) < 0.005);
});

test('a face-on rectangle is copied as it is, and a gradient stays straight', () => {
  const photo = { width: 8, height: 8, data: new Uint8ClampedArray(8 * 8 * 4) };
  for (let i = 0; i < 64; i++) photo.data.set([(i % 8) * 30, Math.floor(i / 8) * 30, 0, 255], i * 4);
  const square = [
    [0.25, 0.25],
    [0.75, 0.25],
    [0.75, 0.75],
    [0.25, 0.75],
  ];
  const out = straightenPixels(photo, square, 4, 4);
  for (let i = 0; i < 16; i++)
    assert.deepEqual([...out.slice(i * 4, i * 4 + 4)], [((i % 4) + 2) * 30, (Math.floor(i / 4) + 2) * 30, 0, 255]);
});

test('a drawing that no longer comes from the photograph cannot be straightened', () => {
  const { straightened } = replies;
  assert.equal(photoInput({ ...straightened, input_metadata: { format: 'svg' } }), null);
  assert.equal(photoInput(null), null);
});

test('an analysis across a straightening is no reference for the proportions', () => {
  const photo = { sha256: 'photo' },
    flat = { sha256: 'flat', straightening: {} },
    bridged = { sha256: 'bridged' };
  const revisions = ['photo', 'flat', 'bridged'].map((source_sha256) => ({ source_sha256 }));
  const at = (source_cursor, source_versions = [photo, flat, bridged]) =>
    revisionsOfPicture({ source: source_versions[source_cursor], source_versions, source_cursor, revisions }).map(
      (revision) => revision.source_sha256,
    );
  assert.deepEqual(at(0), ['photo']);
  assert.deepEqual(at(1), ['flat', 'bridged']);
  assert.deepEqual(at(2), ['flat', 'bridged']);
  // Straightened twice, each picture has its own analyses.
  assert.deepEqual(at(2, [photo, flat, { ...bridged, straightening: {} }]), ['bridged']);
  // Without straightening, nothing changes: a correction keeps the proportions, even one since abandoned.
  assert.deepEqual(at(0, [photo]), ['photo', 'flat', 'bridged']);
  assert.deepEqual(
    revisionsOfPicture({ source: photo, revisions }).map((revision) => revision.source_sha256),
    ['photo', 'flat', 'bridged'],
  );
});
