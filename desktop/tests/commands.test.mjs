import {test} from 'node:test';
import assert from 'node:assert/strict';
import {clampPanelWidth,filterCommands,fitPanelWidths,isTypingTarget,readPanelWidths} from '../src/commands.ts';
import {median,profileCachedSolid,profileFieldChange,profileResult,profileSolid} from '../src/profileView.ts';

const commands = [
  {id: 'go-geometry', label: 'Motif et géométrie', shortcut: 'Alt+1', enabled: true, reason: ''},
  {id: 'export-review', label: 'Exporter la revue', shortcut: 'Alt+E', enabled: false, reason: 'Aperçu en lecture seule'},
];

test('two resized inspectors preserve a 340px canvas after reducing the window',()=>{
  for(const width of [1050,1100,1366]){
    const next=fitPanelWidths({parameters:420,inspection:420},width);
    assert.ok(next.parameters>=220&&next.inspection>=200);
    assert.ok(width-next.parameters-next.inspection-16>=340);
  }
});

test('search keeps a disabled command and its reason', () => {
  assert.deepEqual(filterCommands(commands, 'revue').map(command => command.reason), ['Aperçu en lecture seule']);
  assert.equal(filterCommands(commands, 'absent').length, 0);
  assert.equal(filterCommands(commands, '  ').length, 2);
});

test('letter shortcuts ignore text fields and panel widths stay usable', () => {
  const input = {tagName: 'INPUT', isContentEditable: false};
  const button = {tagName: 'BUTTON', isContentEditable: false};
  assert.equal(isTypingTarget(input), true);
  assert.equal(isTypingTarget(button), false);
  assert.equal(isTypingTarget(null), false);
  const narrow = readPanelWidths(JSON.stringify({parameters: 900, inspection: 10}), 800);
  assert.equal(narrow.parameters, 220);
  assert.equal(narrow.inspection, 200);
  const wide = clampPanelWidth(500, 1600, 'parameters');
  assert.ok(wide >= 220 && wide <= 420);
  assert.deepEqual(readPanelWidths('nope', 1600), {parameters: 270, inspection: 290});
});

function leafRing(cx, cy, length, width) {
  const ring = [];
  const steps = 12;
  for (let i = 0; i <= steps; i++) {
    const t = i / steps, profile = Math.sin(Math.PI * t);
    ring.push([cx + width / 2 * profile, cy - length / 2 + length * t]);
  }
  for (let i = steps - 1; i >= 1; i--) {
    const t = i / steps, profile = Math.sin(Math.PI * t);
    ring.push([cx - width / 2 * profile, cy - length / 2 + length * t]);
  }
  ring.push(ring[0]);
  return ring;
}

const foliage = {
  kind: 'geometry', width_mm: 900, height_mm: 1800, thickness_mm: 3, mass_kg: 25, weight_N: 245,
  polygons: [{outer: [[0, 0], [900, 0], [900, 1800], [0, 1800], [0, 0]], holes: Array.from({length: 216}, (_, index) => {
    const column = index % 12, row = Math.floor(index / 12);
    return leafRing(70 + column * 64 + (row % 2 ? 32 : 0), 80 + row * 94, 80, 50);
  })}],
};

test('three repetitions profile the dense foliage extrusion and keep the same vertex count', () => {
  const extrusion = profileSolid(foliage, 3);
  assert.equal(extrusion.milliseconds.length, 3);
  assert.ok(extrusion.milliseconds.every(value => value >= 0 && Number.isFinite(value)));
  assert.ok(extrusion.vertices > 1000);
  const again = profileSolid(foliage, 1);
  assert.equal(again.vertices, extrusion.vertices);
  const side = 40;
  const nodes = [], triangles = [], displacement = [], stress = [];
  for (let y = 0; y <= side; y++) for (let x = 0; x <= side; x++) {
    nodes.push([x, y, 0]); displacement.push([0, 0, x / side]); stress.push(x + y);
  }
  for (let y = 0; y < side; y++) for (let x = 0; x < side; x++) {
    const a = y * (side + 1) + x;
    triangles.push([a, a + 1, a + side + 1], [a + 1, a + side + 2, a + side + 1]);
  }
  const result = {kind: 'result', width_mm: side, height_mm: side, thickness_mm: 2, positions_mm: nodes, triangles, displacements_mm: displacement,
    stress: {location: 'node_faces', top_MPa: stress, bottom_MPa: stress.map(value => value / 2), max_MPa: side * 2, display_method: 'test', units: 'MPa'},
    model_assessment: {yield: {strength_MPa: 10, ratio: 1}}};
  const buffers = profileResult(result, 3);
  const field = profileFieldChange(result, 3);
  assert.equal(buffers.milliseconds.length, 3);
  assert.equal(field.vertices, buffers.vertices);
  assert.ok(median(buffers.milliseconds) >= 0);
  const cached = profileCachedSolid(foliage, 3);
  assert.equal(cached.vertices, extrusion.vertices);
  assert.ok(cached.milliseconds[2] < extrusion.milliseconds[0]);
  console.log(JSON.stringify({extrusion, cached, buffers, field}));
});
