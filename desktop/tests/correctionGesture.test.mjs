import { test } from 'node:test';
import assert from 'node:assert/strict';
import { bridgeContours, snapBridgePoint } from '../src/bridgeSnap.ts';
import { panelRectangle } from '../src/panelCoordinates.ts';
import { finishDrag, nudge, proposalMatches, retraceLoss } from '../src/correctionGesture.ts';

test('one drag commits once, and a cancelled or outside gesture does not', () => {
  assert.equal(finishDrag(false, true), 'commit');
  assert.equal(finishDrag(true, true), 'drop');
  assert.equal(finishDrag(false, false), 'drop');
});

test('arrow keys nudge one millimetre in SVG coordinates and stay inside the panel', () => {
  assert.deepEqual(nudge({ x: 10, y: 10 }, 'ArrowUp', 1, 100, 80), { x: 10, y: 9 });
  assert.deepEqual(nudge({ x: 0, y: 0 }, 'ArrowLeft', 10, 100, 80), { x: 0, y: 0 });
  assert.deepEqual(nudge({ x: 99, y: 80 }, 'ArrowRight', 10, 100, 80), { x: 100, y: 80 });
  assert.equal(nudge({ x: 1, y: 1 }, 'Enter', 1, 100, 80), null);
});

test('a suggested bridge survives adopting its coordinates but any relevant edit invalidates it', () => {
  const points = { x: 70, y: 80, x2: 20, y2: 80, width: 8, radius: 30, amount: 3 };
  const proposal = { panel: 1, operation: 'bridge', parameters: { start: [70, 80], end: [20, 80], width_mm: 8 } };
  assert.equal(proposalMatches(proposal, 1, 'bridge', points, 0.1), true);
  for (const changed of [
    { ...points, x: 71 },
    { ...points, y: 81 },
    { ...points, x2: 19 },
    { ...points, y2: 81 },
    { ...points, width: 9 },
  ])
    assert.equal(proposalMatches(proposal, 1, 'bridge', changed, 0.1), false);
  assert.equal(proposalMatches(proposal, 2, 'bridge', points, 0.1), false);
  assert.equal(proposalMatches(proposal, 1, 'thicken', points, 0.1), false);
  assert.equal(proposalMatches(proposal, 1, 'bridge', { ...points, radius: 20 }, 0.1), true);
});

test('a grouped plan is invalidated by a width or panel change', () => {
  const points = { x: 70, y: 80, x2: 20, y2: 80, width: 8, radius: 30, amount: 3 };
  const proposal = { panel: 1, operation: 'bridge_group', parameters: { bridges: [{ width_mm: 8 }, { width_mm: 8 }] } };
  assert.equal(proposalMatches(proposal, 1, 'bridge_group', points, 0.1), true);
  assert.equal(proposalMatches(proposal, 1, 'bridge_group', { ...points, width: 10 }, 0.1), false);
  assert.equal(proposalMatches(proposal, 2, 'bridge_group', points, 0.1), false);
  const specks = { bridges: [], specks: { area_mm2: 1.5, count: 17 } };
  assert.equal(proposalMatches({ ...proposal, parameters: specks }, 1, 'bridge_group', points, 0.1), true);
  assert.equal(proposalMatches({ ...proposal, parameters: { bridges: [] } }, 1, 'bridge_group', points, 0.1), false);
  assert.equal(proposalMatches(proposal, 1, 'bridge', points, 0.1), false);
});

test('bridge endpoints snap to the nearest point of each closed cut edge within the view reach', () => {
  const svg =
    '<svg><path d="M 0,0 L 50,0 L 50,50 L 0,50 Z M 10,10 L 40,10 L 40,40 L 10,40 Z"/><path d="M 60,0 L 70,10 L 50,10 Z"/></svg>';
  const rings = bridgeContours(svg);
  assert.equal(rings.length, 3);
  assert.deepEqual(snapBridgePoint({ x: 11, y: 22 }, rings, 2), { x: 10, y: 22, snapped: true });
  assert.deepEqual(snapBridgePoint({ x: 39, y: 22 }, rings, 2), { x: 40, y: 22, snapped: true });
  assert.deepEqual(snapBridgePoint({ x: 63, y: 5 }, rings, 2), { x: 64, y: 4, snapped: true });
  assert.deepEqual(snapBridgePoint({ x: 11, y: 22 }, rings, 0.5), { x: 11, y: 22 });
  assert.deepEqual(bridgeContours('<svg><path d="M 0,0 L 1,1 L 2,0"/></svg>'), []);
});

test('protected zones keep the upper-left origin for either drag direction, including panel edges', () => {
  const start = { x: 180.004, y: 450 },
    end = { x: 630, y: 1350 };
  for (const [a, b] of [
    [start, end],
    [end, start],
  ])
    assert.deepEqual(panelRectangle(a, b, 900, 1800), [180, 450, 450, 900]);
  assert.deepEqual(panelRectangle(start, start, 900, 1800), [180, 450, 0, 0]);
  assert.deepEqual(panelRectangle({ x: 0, y: 0 }, { x: 900, y: 1800 }, 900, 1800), [0, 0, 900, 1800]);
});

test('a one-click finding repair stays applicable whatever tool is selected, on its panel only', () => {
  // Recette 2.4: the repair was previewed but « Appliquer et réanalyser » stayed disabled under the bridge tool.
  const points = { x: 40, y: 80, x2: 70, y2: 80, width: 8, radius: 30, amount: 3 };
  const repair = {
    panel: 1,
    operation: 'reinforcement_set',
    parameters: { steps: [] },
    finding_repair: { code: 'OPEN_AREA' },
  };
  for (const tool of ['bridge', 'thicken', 'remove_hole', 'simplify_contours'])
    assert.equal(proposalMatches(repair, 1, tool, points, 0.1), true);
  assert.equal(proposalMatches(repair, 2, 'bridge', points, 0.1), false);
  const search = { panel: 1, operation: 'reinforcement_set', parameters: { steps: [] } };
  assert.equal(proposalMatches(search, 1, 'bridge', points, 0.1), false);
});

test('a junction, an AI retouch or a reinforcement search previewed in its panel can be applied, on its tool only', () => {
  const points = { x: 70, y: 80, x2: 20, y2: 80, width: 8, radius: 30, amount: 3 };
  const junction = { panel: 1, operation: 'reinforce_junction', parameters: { zone_mm: [295, 1668, 55, 27] } };
  const retouch = { panel: 1, operation: 'ai_retouch', parameters: {} };
  const search = { panel: 1, operation: 'reinforcement_set', parameters: { steps: [] }, reinforcement_search: {} };
  assert.equal(proposalMatches(junction, 1, 'reinforce_junction', points, 0.1), true);
  assert.equal(proposalMatches(retouch, 1, 'ai_retouch', points, 0.1), true);
  assert.equal(proposalMatches(search, 1, 'reinforcement_search', points, 0.1), true);
  assert.equal(proposalMatches(junction, 2, 'reinforce_junction', points, 0.1), false);
  assert.equal(proposalMatches(junction, 1, 'bridge', points, 0.1), false);
  assert.equal(proposalMatches(junction, 1, 'ai_retouch', points, 0.1), false);
  assert.equal(proposalMatches(search, 1, 'reinforce_junction', points, 0.1), false);
  const plainSet = { panel: 1, operation: 'reinforcement_set', parameters: { steps: [] } };
  assert.equal(proposalMatches(plainSet, 1, 'reinforcement_search', points, 0.1), false);
});

test('a proposal computed with other protected zones is no longer current', () => {
  // Roadmap A2: changing a zone after the preview must force a new calculation.
  const points = { x: 70, y: 80, x2: 20, y2: 80, width: 8, radius: 30, amount: 3 };
  const leaf = [115, 110, 25, 25];
  const repair = (zones) => ({
    panel: 1,
    operation: 'reinforcement_set',
    finding_repair: { code: 'CUTOUT_NECK' },
    parameters: { steps: [], ...(zones ? { preserved_zones: zones } : {}) },
  });
  assert.equal(proposalMatches(repair(), 1, 'bridge', points, 0.1), true);
  assert.equal(proposalMatches(repair(), 1, 'bridge', points, 0.1, []), true);
  assert.equal(proposalMatches(repair(), 1, 'bridge', points, 0.1, [leaf]), false);
  assert.equal(proposalMatches(repair([leaf]), 1, 'bridge', points, 0.1, [leaf]), true);
  assert.equal(proposalMatches(repair([leaf]), 1, 'bridge', points, 0.1, [[115, 110, 25, 26]]), false);
  assert.equal(proposalMatches(repair([leaf]), 1, 'bridge', points, 0.1, []), false);
  for (const [tool, proposal] of [
    ['reinforce_junction', { panel: 1, operation: 'reinforce_junction', parameters: { preserved_zones: [leaf] } }],
    ['ai_retouch', { panel: 1, operation: 'ai_retouch', parameters: { preserved_zones: [leaf] } }],
    [
      'reinforcement_search',
      { panel: 1, operation: 'reinforcement_set', reinforcement_search: {}, parameters: { preserved_zones: [leaf] } },
    ],
  ]) {
    assert.equal(proposalMatches(proposal, 1, tool, points, 0.1, [leaf]), true, tool);
    assert.equal(proposalMatches(proposal, 1, tool, points, 0.1, [leaf, [0, 0, 10, 10]]), false, tool);
  }
  // Roadmap A2: hand-drawn tools also record top-level preserved_zones and expire if zones change.
  const bridge = { panel: 1, operation: 'bridge', parameters: { start: [70, 80], end: [20, 80], width_mm: 8 } };
  assert.equal(proposalMatches(bridge, 1, 'bridge', points, 0.1, []), true);
  assert.equal(proposalMatches(bridge, 1, 'bridge', points, 0.1, [leaf]), false);
  const protectedBridge = { ...bridge, preserved_zones: [leaf] };
  assert.equal(proposalMatches(protectedBridge, 1, 'bridge', points, 0.1, [leaf]), true);
  assert.equal(proposalMatches(protectedBridge, 1, 'bridge', points, 0.1, []), false);
});

test('a drawing traced again applies as it was prepared, and says what leaves with it', () => {
  const points = { x: 0, y: 0, x2: 0, y2: 0, width: 8, radius: 30, amount: 3 };
  const proposal = { panel: 1, operation: 'retrace', parameters: { corrections: 2 }, preserved_zones: undefined };
  assert.equal(proposalMatches(proposal, 1, 'retrace', points, 0.1), true);
  assert.equal(proposalMatches(proposal, 1, 'bridge', points, 0.1), false);
  assert.equal(proposalMatches(proposal, 1, 'retrace', points, 0.1, [[0, 0, 10, 10]]), false);
  assert.equal(retraceLoss(0), '');
  assert.match(retraceLoss(1), /^Une correction .* quittera /);
  assert.match(retraceLoss(2), /^2 corrections .* quitteront /);
});
