import { test } from 'node:test';
import assert from 'node:assert/strict';
import { finishDrag, nudge, proposalMatches } from '../src/correctionGesture.ts';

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
  assert.equal(proposalMatches(proposal, 1, 'bridge', points, 0.1), false);
});

import {outlineSegments,snapToOutline} from '../src/outlineSnap.ts';
test('bridge ends snap to either border of an analyzed ring within the current tolerance',()=>{
  const edges=outlineSegments('<path d="M 0,0 L 100,0 L 100,80 L 0,80 Z M 20,20 L 30,20 L 25,30 Z"/>');
  assert.equal(edges.length,7);
  assert.deepEqual(snapToOutline({x:24,y:18},edges,3),{x:24,y:20});
  assert.deepEqual(snapToOutline({x:1,y:40},edges,2),{x:0,y:40});
  assert.deepEqual(snapToOutline({x:12,y:40},edges,2),{x:12,y:40});
});
