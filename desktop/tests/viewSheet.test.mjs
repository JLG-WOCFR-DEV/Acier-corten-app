import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  chooseCuts,
  chooseSection,
  cutTarget,
  detailWindow,
  findingSeverity,
  formatMm,
  mergeIntervals,
  sectionAt,
  viewSheet,
} from '../src/viewSheet.ts';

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
  assert.deepEqual(sheet.sections[0].narrowest, [48, 52]);
  // Vertical cuts find nothing thinner than the 4 mm bridge: no B-B.
  assert.equal(sheet.sections.length, 1);
});

test('edge views show the shadow of each connected piece', () => {
  const two = {
    ...plate,
    polygons: [
      { outer: square(0, 0, 40, 200), holes: [] },
      { outer: square(60, 50, 100, 150), holes: [] },
    ],
  };
  const sheet = viewSheet(two, { a_mm: 100, b_mm: null, target: null });
  assert.deepEqual(sheet.top, [
    [0, 40],
    [60, 100],
  ]);
  assert.deepEqual(sheet.side, [[0, 200]]);
});

test('the back face mirrors the front about the vertical axis and both use SVG Y down', () => {
  const sheet = viewSheet(plate, { a_mm: 140, b_mm: null, target: null });
  assert.ok(sheet.front.startsWith('M0,200L100,200L100,0L0,0'));
  assert.ok(sheet.back.startsWith('M100,200L0,200L0,0L100,0'));
  assert.equal((sheet.front.match(/M/g) || []).length, 4);
});

test('the detail window frames the thinnest bridge at true proportions and stays on the plate', () => {
  const section = { axis: 'horizontal', at_mm: 140, metal: sectionAt(plate, 140), narrowest: [48, 52], target: null };
  const window = detailWindow(section, 100, 3);
  assert.deepEqual([window.x0, window.x1], [32, 68]);
  assert.deepEqual(window.bridge, [48, 52]);
  assert.deepEqual(window.metal, [[48, 52]]);
  const edge = detailWindow({ ...section, narrowest: [0, 10] }, 100, 3);
  assert.equal(edge.x0, 0);
  assert.equal(detailWindow({ ...section, narrowest: null }, 100, 3), null);
  // A 200 mm bridge on a 900 mm plate: the window stays 40 thicknesses wide, on the edge meeting the cut.
  const wide = detailWindow(
    {
      axis: 'horizontal',
      at_mm: 0,
      target: null,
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

// 100 × 200 plate with two holes one above the other: the metal between them is
// a horizontal bridge 4 mm high that no horizontal cut can cross narrowly.
const stacked = {
  ...plate,
  polygons: [{ outer: square(0, 0, 100, 200), holes: [square(10, 20, 90, 98), square(10, 102, 90, 180)] }],
};

test('a vertical cut crosses Y-ordered metal from the bottom edge', () => {
  assert.deepEqual(sectionAt(stacked, 50, 'vertical'), [
    [0, 20],
    [98, 102],
    [180, 200],
  ]);
  assert.deepEqual(sectionAt(stacked, 5, 'vertical'), [[0, 200]]);
});

test('a horizontal 4 mm bridge is chosen by B-B, and the detail frames it', () => {
  const cuts = chooseCuts(stacked);
  assert.ok(cuts.b_mm !== null && cuts.b_mm > 10 && cuts.b_mm < 90, `b = ${cuts.b_mm}`);
  assert.equal(cuts.target, null);
  const sheet = viewSheet(stacked, cuts);
  assert.deepEqual(
    sheet.sections.map((cut) => cut.axis),
    ['horizontal', 'vertical'],
  );
  assert.deepEqual(sheet.sections[1].narrowest, [98, 102]);
  // A-A alone only sees the 10 mm side bars.
  assert.equal(sheet.sections[0].narrowest[1] - sheet.sections[0].narrowest[0], 10);
  assert.equal(sheet.detail.axis, 'vertical');
  assert.deepEqual(sheet.detail.bridge, [98, 102]);
  assert.ok(sheet.detail.x0 <= 98 && sheet.detail.x1 >= 102);
});

test('the most severe bending finding sets the cut through its own metal', () => {
  // Findings are Y down: y = 100 from the top is the bridge at 100 mm from the bottom.
  const findings = [
    { code: 'CLOSE_CUTS', position_mm: [30, 100], evidence: { threshold_mm: 5, measured_gap_mm: 4 } },
    { code: 'THIN_METAL', position_mm: [95, 150], evidence: { threshold_mm: 5, mean_width_mm: 4.5 } },
    { code: 'SMALL_CUTOUT', position_mm: [50, 50], evidence: { threshold_mm: 50 } },
    { code: 'CANTILEVER', position_mm: [500, 500], evidence: { stress_MPa: 900, yield_MPa: 355 } },
  ];
  assert.equal(findingSeverity(findings[0]), 1.25);
  assert.equal(findingSeverity({ code: 'CANTILEVER', evidence: { stress_MPa: 710, yield_MPa: 355 } }), 2);
  assert.equal(findingSeverity({ code: 'CLOSE_CUTS', evidence: { threshold_mm: 6, min_gap_mm: 3 } }), 2);
  assert.equal(findingSeverity({ code: 'THIN_METAL', evidence: {} }), 0);
  // The cantilever off the panel is ignored; the close cuts beat the thin metal.
  assert.deepEqual(cutTarget(stacked, findings), { code: 'CLOSE_CUTS', x_mm: 30, y_mm: 100, axis: 'vertical' });
  const cuts = chooseCuts(stacked, findings);
  assert.equal(cuts.b_mm, 30);
  const sheet = viewSheet(stacked, cuts);
  assert.deepEqual(sheet.sections[1].target, [98, 102]);
  assert.deepEqual(sheet.detail.bridge, [98, 102]);

  // On the side-by-side holes, the 4 mm upright between them is crossed by A-A.
  const upright = [{ code: 'THIN_METAL', position_mm: [50, 70], evidence: { threshold_mm: 5, mean_width_mm: 4 } }];
  assert.deepEqual(cutTarget(plate, upright), { code: 'THIN_METAL', x_mm: 50, y_mm: 130, axis: 'horizontal' });
  const aimed = viewSheet(plate, chooseCuts(plate, upright));
  assert.equal(aimed.sections[0].at_mm, 130);
  assert.deepEqual(aimed.sections[0].target, [48, 52]);
  // Moving A-A off the finding drops the aim.
  assert.equal(viewSheet(plate, { ...chooseCuts(plate, upright), a_mm: 100 }).sections[0].target, null);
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
