import './sourceLoader.mjs';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
const { test } = await import('node:test');
const { default: FindingMarkers } = await import('../src/FindingMarkers.tsx');
const drawn = (findings, options = {}) =>
  FindingMarkers({ findings, width: 100, height: 200, onSelect() {}, ...options })
    .props.children.flat()
    .filter(Boolean);
const markerTree = (findings, options) => drawn(findings, options).filter((node) => node.type === 'g');
const dots = (findings, options) => drawn(findings, options).filter((node) => node.type === 'circle');
const number = (node) => node.props.children[1].props.children;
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
test('a crowd of findings leaves the drawing visible and each one reachable', () => {
  const selected = [];
  const findings = Array.from({ length: 800 }, (_, i) => ({
    code: 'CLOSE_CUTS',
    severity: i === 799 ? 'error' : 'warning',
    position_mm: [(i % 20) * 5 + 2, Math.floor(i / 20) * 5 + 2],
  }));
  const options = { onSelect: (value) => selected.push(value) };
  const numbered = markerTree(findings, options),
    points = dots(findings, options);
  assert.equal(numbered.length + points.length, 800);
  const { r } = numbered[0].props.children[0].props;
  const covered = (numbered.length * r * r + points.length * points[0].props.r ** 2) * Math.PI;
  assert.ok(covered < 0.45 * 100 * 200, `${covered}`);
  // An error keeps its number, and a dot selects its own finding.
  assert.ok(numbered.some((node) => number(node) === 800));
  points[0].props.onClick();
  assert.equal(points[0].props.cx, selected[0].position_mm[0]);
  // Zooming in gives more of them a number.
  assert.ok(markerTree(findings, { zoom: 4 }).length > numbered.length * 1.5);
});
test('the selected finding always has its number, alone in its place', () => {
  const findings = [
    { code: 'THIN_METAL', position_mm: [50, 50] },
    { code: 'CLOSE_CUTS', position_mm: [51, 50] },
    { code: 'CLOSE_CUTS', position_mm: [80, 50] },
  ];
  assert.deepEqual(markerTree(findings).map(number), [1, 3]);
  assert.deepEqual(markerTree(findings, { selected: findings[1] }).map(number), [2, 3]);
  assert.equal(dots(findings, { selected: findings[1] })[0].props.cx, 50);
});
test('the markers carry their own style, whichever dialog has been opened before', () => {
  const src = new URL('../src/', import.meta.url);
  const sheets = readdirSync(src, { recursive: true }).filter((name) => String(name).endsWith('.css'));
  const styled = sheets.filter((name) => readFileSync(new URL(String(name), src), 'utf8').includes('.finding-markers'));
  assert.deepEqual(styled, ['findingMarkers.css']);
  assert.match(readFileSync(new URL('FindingMarkers.tsx', src), 'utf8'), /import '\.\/findingMarkers\.css'/);
});
