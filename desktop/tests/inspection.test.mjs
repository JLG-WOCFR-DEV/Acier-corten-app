import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {resultGeometry} from '../src/plateGeometry.ts';
import {captureLayout,clipKeeps,clipSpecification,deformedBounds,formatProbe,frameDistance,inspectionFilename,inspectionRecord,parseViewPreference,probeFromVertices,probeMesh,serializeViewPreference,viewPose} from '../src/inspection.ts';

const triangle = {
  kind: 'result', panel: 1, current: true, revision_id: 'rev-3', run_id: 'run-a', width_mm: 10, height_mm: 10, thickness_mm: 2,
  mass_kg: 0.001, weight_N: 0.01, solver: 'aster', numerical_status: 'satisfactory',
  positions_mm: [[0, 0, 0], [10, 0, 0], [0, 10, 0]], triangles: [[0, 1, 2]],
  displacements_mm: [[0, 0, 0], [0, 0, 10], [0, 0, 20]],
  stress: {location: 'node_faces', top_MPa: [4, 8, 12], bottom_MPa: [1, 2, 3], max_MPa: 12, display_method: 'Faces DKT de test', units: 'MPa'},
};

test('a vertex and the known interior point match the linear shell weights', () => {
  const vertex = probeMesh(triangle, [0, 0], 1);
  assert.equal(vertex.covered, true);
  assert.equal(vertex.element, 1);
  assert.deepEqual(vertex.displacement_mm, [0, 0, 0]);
  assert.equal(vertex.von_mises_MPa, 4);
  assert.equal(vertex.position_mm[2], 1);
  // Same point as sample_fields([[2, 3]]) on this triangle: u = [0, 0, 8].
  const interior = probeMesh(triangle, [2, 3], 1);
  assert.equal(interior.covered, true);
  interior.displacement_mm.forEach((value, index) => assert.ok(Math.abs(value - [0, 0, 8][index]) < 1e-9));
  assert.ok(Math.abs(interior.von_mises_MPa - (0.5 * 4 + 0.2 * 8 + 0.3 * 12)) < 1e-9);
  assert.equal(interior.displacement_norm_mm, 8);
  const bottom = probeMesh(triangle, [0, 0], -1);
  assert.equal(bottom.von_mises_MPa, 1);
  assert.equal(bottom.position_mm[2], -1);
  assert.match(formatProbe(interior), /Ux 0 mm · Uy 0 mm · Uz 8 mm · norme 8 mm · σVM/);
  assert.match(formatProbe(interior), /interpolation linéaire des sommets/);
});

test('holes and exterior points have no value, and an edge keeps the lowest element', () => {
  assert.equal(probeMesh(triangle, [10, 10]).covered, false);
  assert.equal(formatProbe({covered: false}), 'Hors métal : aucune valeur');
  const plate = {
    ...triangle, width_mm: 10, height_mm: 10,
    positions_mm: [[0, 0, 0], [10, 0, 0], [0, 10, 0], [10, 10, 0]],
    triangles: [[0, 1, 2], [2, 1, 3]],
    displacements_mm: [[0, 0, 0], [0, 0, 10], [0, 0, 20], [0, 0, 30]],
    stress: {location: 'element_envelope', element_MPa: [2, 9], max_MPa: 9, display_method: 'Enveloppe de test', units: 'MPa'},
  };
  const edge = probeMesh(plate, [5, 5]);
  assert.equal(edge.element, 1);
  assert.equal(edge.von_mises_MPa, 2);
  edge.displacement_mm.forEach((value, index) => assert.ok(Math.abs(value - [0, 0, 15][index]) < 1e-9));
  const other = probeFromVertices(plate, 2, 1, [1, 0, 0], [2, 1, 3]);
  assert.equal(other.element, 2);
  assert.equal(other.von_mises_MPa, 9);
});

test('a new mesh does not honour an element index from the previous one', () => {
  const first = probeMesh(triangle, [2, 3]);
  const next = {
    ...triangle,
    positions_mm: [[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
    triangles: [[1, 2, 3], [0, 2, 3]],
    displacements_mm: [[0, 0, 1], [0, 0, 1], [0, 0, 5], [0, 0, 5]],
    stress: {...triangle.stress, top_MPa: [1, 1, 5, 5], bottom_MPa: [1, 1, 5, 5]},
  };
  const recycled = probeFromVertices(next, first.element, 1, [1, 0, 0], [0, 1, 2]);
  assert.equal(recycled.covered, false);
  const fresh = probeMesh(next, [2, 3]);
  assert.equal(fresh.covered, true);
  assert.equal(fresh.element, 2);
  assert.ok(Math.abs(fresh.displacement_mm[2] - 1) > 1);
  const again = probeMesh(triangle, [2, 3]);
  assert.equal(again.element, first.element);
  assert.equal(again.displacement_mm[2], first.displacement_mm[2]);
});

test('rendered vertex attributes agree with the probe at a corner', () => {
  const {faces, walls} = resultGeometry(triangle);
  assert.deepEqual([faces.getAttribute('displacement').getX(0), faces.getAttribute('displacement').getY(0), faces.getAttribute('displacement').getZ(0)], [0, 0, 0]);
  assert.equal(faces.getAttribute('element').getX(0), 1);
  assert.equal(faces.getAttribute('faceSign').getX(0), 1);
  assert.equal(faces.getAttribute('faceSign').getX(3), -1);
  assert.equal(faces.getAttribute('node').getX(0), 0);
  const reading = probeFromVertices(triangle, 1, 1, [1, 0, 0], [0, 1, 2]);
  assert.equal(reading.von_mises_MPa, faces.getAttribute('stress').getX(0));
  faces.dispose(); walls.dispose();
});

test('clip keeps the low side of a bounded plane and framing includes the deformed depth', () => {
  const bounds = {min: [-5, -4, -1], max: [5, 4, 1]};
  const mid = clipSpecification(bounds, 'z', 0.5);
  assert.deepEqual(mid.normal, [0, 0, -1]);
  assert.equal(mid.position_mm, 0);
  assert.equal(clipKeeps(mid, [0, 0, 0]), true);
  assert.equal(clipKeeps(mid, [0, 0, 0.1]), false);
  assert.equal(clipKeeps(mid, [0, 0, -0.1]), true);
  const open = clipSpecification(bounds, 'x', 1);
  assert.equal(clipKeeps(open, bounds.max), true);
  assert.equal(clipKeeps(open, [bounds.max[0] + 0.2, 0, 0]), false);
  const shut = clipSpecification(bounds, 'y', 0);
  assert.equal(clipKeeps(shut, [0, bounds.min[1], 0]), true);
  assert.equal(clipKeeps(shut, [0, 0, 0]), false);
  const flat = deformedBounds(triangle, 0);
  const bent = deformedBounds(triangle, 10);
  assert.ok(frameDistance(bent, 1) > frameDistance(flat, 1));
  assert.ok(bent.max[2] > flat.max[2]);
});

test('named views place the camera on the labelled side, with an explicit top up axis', () => {
  const bounds = deformedBounds(triangle, 0);
  const front = viewPose('front', bounds, 1.5);
  assert.ok(front.position[2] > front.target[2]);
  assert.deepEqual(front.up, [0, 1, 0]);
  const camera = new THREE.PerspectiveCamera();
  camera.up.set(...front.up);
  camera.position.set(...front.position);
  camera.lookAt(...front.target);
  camera.updateMatrixWorld();
  const direction = new THREE.Vector3();
  camera.getWorldDirection(direction);
  assert.ok(direction.z < -0.9);
  const top = viewPose('top', bounds, 1);
  assert.ok(top.position[1] > top.target[1]);
  assert.deepEqual(top.up, [0, 0, 1]);
  camera.up.set(...top.up);
  camera.position.set(...top.position);
  camera.lookAt(...top.target);
  camera.updateMatrixWorld();
  camera.getWorldDirection(direction);
  assert.ok(direction.y < -0.9);
  const screenUp = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);
  assert.ok(screenUp.z > 0.9);
  const side = viewPose('side', bounds, 1);
  assert.ok(side.position[0] > side.target[0]);
  const back = viewPose('back', bounds, 1);
  assert.ok(back.position[2] < back.target[2]);
});

test('the annotated capture keeps the legend below the view and names the calculation', () => {
  const record = inspectionRecord(triangle, {
    projection: 'orthographic', scale: 1, reference: true, clipAxis: 'x', clipPositionMm: 3.5,
    field: 'stress', shownMax: 12, physicalMax: 12,
  });
  assert.match(inspectionRecord({...triangle,current:false},{projection:'orthographic',scale:1,reference:false,clipAxis:'x',clipPositionMm:3.5,field:'stress',shownMax:12,physicalMax:12}).lines.join(' '),/ancienne configuration/);
  const loadRecord=inspectionRecord({...triangle,load_context:{status:'available',support:'clamped_bottom',pressure_MPa:-.1,gravity_force_N:[0,0,0]}},{projection:'orthographic',scale:1,reference:false,showLoads:true,clipAxis:'z',clipPositionMm:0,field:'stress',shownMax:12,physicalMax:12});
  assert.match(loadRecord.lines.join(' '),/pression violette -0,1 MPa/);
  assert.match(loadRecord.lines.join(' '),/sans échelle de force/);
  const text = record.lines.join('\n');
  for (const part of ['run-a', 'rev-3', 'configuration courante', 'masse 0,001 kg', 'poids de référence 0,01 N', 'panneau 1', 'Code_Aster', 'Satisfaisant', 'mm', 'MPa', '×1', 'orthographique', 'X = 3,5', 'pas un pli permanent', 'Faces DKT de test']) {
    assert.match(text, new RegExp(part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
  }
  const layout = captureLayout(640, 480, record.lines.length);
  assert.ok(layout.totalHeight > 480);
  assert.ok(layout.legendTop > record.lines.length * layout.lineHeight);
  assert.ok(layout.labelBaseline + 12 <= layout.footerHeight);
  assert.equal(layout.legendBottom <= layout.footerHeight, true);
  assert.equal(inspectionFilename(triangle), 'inspection-panneau-1-aster-run-a.png');
  const preference = parseViewPreference(serializeViewPreference({projection: 'orthographic', view: 'top'}));
  assert.deepEqual(preference, {projection: 'orthographic', view: 'top'});
  assert.equal(parseViewPreference('nope').view, 'iso');
  assert.match(serializeViewPreference({projection: 'perspective', view: 'front'}), /"units":"mm"/);
});
