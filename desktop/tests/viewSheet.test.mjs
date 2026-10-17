import { test } from 'node:test';
import assert from 'node:assert/strict';
import { chooseSection, detailWindow, formatMm, mergeIntervals, sectionAt, viewSheet } from '../src/viewSheet.ts';

const square = (x0, y0, x1, y1) => [
  [x0, y0],
  [x1, y0],
  [x1, y1],
  [x0, y1],
  [x0, y0],
];
// 100 × 200 plate (Y up), two holes side by side between y = 120 and 160 leave
// bridges of 10, 4 and 10 mm; one lower hole crosses fewer bridges.
const plate = {
  kind: 'geometry',
  width_mm: 100,
  height_mm: 200,
  thickness_mm: 3,
  polygons: [
    {
      outer: square(0, 0, 100, 200),
      holes: [square(10, 120, 48, 160), square(52, 120, 90, 160), square(20, 20, 80, 60)],
    },
  ],
};

test('a horizontal cut pairs crossings of outer rings and holes into metal intervals', () => {
  assert.deepEqual(sectionAt(plate, 140), [
    [0, 10],
    [48, 52],
    [90, 100],
  ]);
  assert.deepEqual(sectionAt(plate, 100), [[0, 100]]);
  assert.deepEqual(sectionAt(plate, 250), []);
});

test('a cut through a vertex counts it once', () => {
  const diamond = {
    ...plate,
    polygons: [
      {
        outer: [
          [50, 0],
          [100, 100],
          [50, 200],
          [0, 100],
          [50, 0],
        ],
        holes: [],
      },
    ],
  };
  assert.deepEqual(sectionAt(diamond, 100), [[0, 100]]);
});

test('the chosen section goes through the thinnest bridge, then the most bridges', () => {
  const y = chooseSection(plate);
  // Middle of the band of equivalent cuts, not its grazing edge at y = 120.
  assert.ok(Math.abs(y - 140) < 2, `y = ${y}`);
  const sheet = viewSheet(plate);
  assert.deepEqual(sheet.section.narrowest, [48, 52]);
});

test('edge views show the shadow of each connected piece', () => {
  const two = {
    ...plate,
    polygons: [
      { outer: square(0, 0, 40, 200), holes: [] },
      { outer: square(60, 50, 100, 150), holes: [] },
    ],
  };
  const sheet = viewSheet(two, 100);
  assert.deepEqual(sheet.top, [
    [0, 40],
    [60, 100],
  ]);
  assert.deepEqual(sheet.side, [[0, 200]]);
});

test('the back face mirrors the front about the vertical axis and both use SVG Y down', () => {
  const sheet = viewSheet(plate, 140);
  assert.ok(sheet.front.startsWith('M0,200L100,200L100,0L0,0'));
  assert.ok(sheet.back.startsWith('M100,200L0,200L0,0L100,0'));
  assert.equal((sheet.front.match(/M/g) || []).length, 4);
});

test('the detail window frames the thinnest bridge at true proportions and stays on the plate', () => {
  const section = { y_mm: 140, metal: sectionAt(plate, 140), narrowest: [48, 52] };
  const window = detailWindow(section, 100, 3);
  assert.deepEqual([window.x0, window.x1], [32, 68]);
  assert.deepEqual(window.metal, [[48, 52]]);
  const edge = detailWindow({ ...section, narrowest: [0, 10] }, 100, 3);
  assert.equal(edge.x0, 0);
  assert.equal(detailWindow({ ...section, narrowest: null }, 100, 3), null);
  // A 200 mm bridge on a 900 mm plate: the window stays 40 thicknesses wide, on the edge meeting the cut.
  const wide = detailWindow(
    {
      y_mm: 0,
      metal: [
        [0, 200],
        [700, 900],
      ],
      narrowest: [0, 200],
    },
    900,
    3,
  );
  assert.deepEqual([wide.x0, wide.x1], [140, 260]);
});

test('intervals merge when they touch and dimensions read in French', () => {
  assert.deepEqual(
    mergeIntervals([
      [5, 8],
      [0, 5],
      [9, 9],
      [10, 12],
    ]),
    [
      [0, 8],
      [10, 12],
    ],
  );
  assert.equal(formatMm(3), '3');
  assert.equal(formatMm(2.55), '2,6');
  assert.equal(formatMm(1800), '1 800');
});
