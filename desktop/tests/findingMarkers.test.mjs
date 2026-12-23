import './sourceLoader.mjs';
import assert from 'node:assert/strict';
const { test } = await import('node:test');
const { default: FindingMarkers } = await import('../src/FindingMarkers.tsx');
const markerTree = (findings, options = {}) =>
  FindingMarkers({ findings, width: 100, height: 200, onSelect() {}, ...options }).props.children.filter(Boolean);
test('marker numbering follows report indices even when unpositioned observations are skipped', () => {
  const findings = [
    { code: 'EMPTY' },
    { code: 'THIN_METAL', position_mm: [10, 20] },
    { code: 'WIND_YIELD', position_mm: [30, 40] },
  ];
  const nodes = markerTree(findings, { selected: findings[2] });
  assert.equal(nodes.length, 2);
  assert.match(nodes[0].props['aria-label'], /^Observation 2 :/);
  assert.equal(nodes[0].props.children[1].props.children, 2);
  assert.equal(nodes[1].props.children[1].props.children, 3);
  assert.equal(nodes[0].props['aria-pressed'], false);
  assert.equal(nodes[1].props['aria-pressed'], true);
  assert.equal(nodes[0].props.children[0].props.cx, 10);
  assert.equal(nodes[0].props.children[0].props.cy, 20);
});
test('Enter and Space select the exact finding, stop propagation and prevent scrolling', () => {
  const finding = { code: 'THIN_METAL', position_mm: [10, 20] },
    selected = [];
  const node = markerTree([finding], { onSelect: (value) => selected.push(value) })[0];
  assert.equal(node.props.role, 'button');
  assert.equal(node.props.tabIndex, 0);
  for (const key of ['Enter', ' ', 'ArrowRight']) {
    const events = [];
    node.props.onKeyDown({
      key,
      preventDefault: () => events.push('prevent'),
      stopPropagation: () => events.push('stop'),
    });
    assert.deepEqual(events, key === 'ArrowRight' ? [] : ['prevent', 'stop']);
  }
  assert.deepEqual(selected, [finding, finding]);
  node.props.onClick({ stopPropagation() {} });
  assert.equal(selected.at(-1), finding);
});
test('malformed and nonfinite positions are not drawn', () => {
  for (const position_mm of [null, [], [1], [1, 2, 3], [NaN, 10], [10, Infinity]])
    assert.equal(markerTree([{ position_mm }]).length, 0);
});
test('positions outside the physical format are not drawn, edges are', () => {
  for (const position_mm of [
    [-1, 20],
    [101, 20],
    [20, -1],
    [20, 201],
  ])
    assert.equal(markerTree([{ position_mm }]).length, 0);
  for (const position_mm of [
    [0, 0],
    [100, 200],
  ])
    assert.equal(markerTree([{ position_mm }]).length, 1);
});
test('a marker at the edge stays whole and still covers its finding', () => {
  const place = (position_mm, options) => {
    const { cx, cy, r } = markerTree([{ position_mm }], options)[0].props.children[0].props;
    assert.ok(Math.hypot(cx - position_mm[0], cy - position_mm[1]) <= r * Math.SQRT2 + 1e-9);
    return [cx, cy, r];
  };
  const [x, y, r] = place([0, 100]);
  assert.deepEqual([x, y], [r, 100]);
  assert.deepEqual(place([100, 200]).slice(0, 2), [100 - r, 200 - r]);
  // Narrower than a marker: nothing to gain by moving it.
  assert.equal(place([1, 100], { width: 5 })[0], 1);
});
