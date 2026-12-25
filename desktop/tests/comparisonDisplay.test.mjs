import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {measuredPoints, variantMetric} from '../src/variantForm.ts';
import {curveSeries, projectExportSelection, sortVariantRows, variantDisplayName, variantExportRequest, variantIdentity, variantValueHeaders} from '../src/comparisonDisplay.ts';

const signature = 'a'.repeat(64);
const longName = 'Variante '.padEnd(120, 'é');

function row(extra) {
  return {index: extra.index, name: extra.name, thickness_mm: extra.thickness_mm, status: extra.status ?? 'completed', missing_reason: extra.missing_reason ?? null, ...extra};
}

test('headers keep the unit separate from the quantity', () => {
  assert.equal(variantValueHeaders.find(column => column.key === 'thickness_mm').label, 'Épaisseur');
  assert.equal(variantValueHeaders.find(column => column.key === 'thickness_mm').unit, 'mm');
  for (const column of variantValueHeaders) {
    assert.equal(column.label.endsWith(column.unit), false);
    assert.ok(column.unit.length > 0);
  }
  assert.equal(variantValueHeaders.find(column => column.key === 'reference_weight_N').unit, 'N');
  assert.equal(variantValueHeaders.find(column => column.key === 'max_von_mises_MPa').unit, 'MPa');
});

test('sorting uses real numbers and leaves cancelled, failed and refused values absent', () => {
  const rows = [
    row({index: 1, thickness_mm: 1, status: 'completed', mass_kg: 0, max_displacement_mm: 4}),
    row({index: 2, thickness_mm: 2, status: 'failed', mass_kg: 9, max_displacement_mm: 0, reason: 'panne'}),
    row({index: 3, thickness_mm: 3, status: 'completed', mass_kg: 2, max_displacement_mm: 1, missing_reason: 'preuve modifiée'}),
    row({index: 4, thickness_mm: 4, status: 'cancelled', mass_kg: 1, max_displacement_mm: 0, reason: 'Annulé par l’utilisateur'}),
    row({index: 5, thickness_mm: 1.5, status: 'completed', mass_kg: 1.5, max_displacement_mm: 2}),
  ];
  const original = rows.map(item => item.index);
  const byMass = sortVariantRows(rows, 'mass_kg', 'asc').map(item => item.index);
  assert.deepEqual(byMass, [1, 5, 2, 3, 4]);
  assert.deepEqual(sortVariantRows(rows, 'mass_kg', 'desc').map(item => item.index), [5, 1, 2, 3, 4]);
  assert.deepEqual(sortVariantRows(rows, 'max_displacement_mm', 'asc').map(item => item.index), [5, 1, 2, 3, 4]);
  assert.equal(variantMetric(rows[1], 'mass_kg'), null);
  assert.deepEqual(rows.map(item => item.index), original);
  assert.deepEqual(sortVariantRows(rows, 'stored', 'desc').map(item => item.index), original);
  assert.deepEqual(sortVariantRows(rows, 'thickness_mm', 'asc').map(item => item.index), [1, 5, 2, 3, 4]);
  const nameless = sortVariantRows([
    row({index: 2, thickness_mm: Number.NaN, status: 'completed', mass_kg: 1}),
    row({index: 1, thickness_mm: 3, status: 'cancelled', mass_kg: 8}),
  ], 'thickness_mm', 'desc');
  assert.deepEqual(nameless.map(item => item.index), [1, 2]);
});

test('a long variant name is kept and the curve names calculated points only', () => {
  assert.equal(longName.length, 120);
  assert.equal(variantDisplayName({name: longName, thickness_mm: 1}), longName);
  assert.equal(variantDisplayName({thickness_mm: 2}), 'Tôle 2 mm');
  assert.equal(variantDisplayName({thickness_mm: 1.5}), 'Tôle 1,5 mm');
  const rows = [
    row({index: 1, name: longName, thickness_mm: 3, mass_kg: 3}),
    row({index: 2, name: 'Annulée', thickness_mm: 1, status: 'cancelled', mass_kg: 9, reason: 'Annulé par l’utilisateur'}),
    row({index: 3, name: 'Échec', thickness_mm: 2, status: 'failed', mass_kg: 4, missing_reason: 'panne', reason: 'panne'}),
  ];
  const series = curveSeries(rows, 'mass_kg');
  assert.deepEqual(series.measured.map(point => ({thickness: point.thickness, value: point.value, name: point.name})), measuredPoints(rows, 'mass_kg').map(point => ({...point, name: longName})));
  assert.equal(series.measured.length, 1);
  assert.equal(series.measured[0].name, longName);
  assert.deepEqual(series.absent.map(item => item.status), ['cancelled', 'failed']);
  assert.equal(series.absent.some(item => item.name === 'Annulée' && item.reason === 'Annulé par l’utilisateur'), true);
  assert.equal(series.measured.some(point => point.value === 0 || point.value === 9 || point.value === 4), false);
});

test('identity reads the frozen batch and does not invent a missing revision', () => {
  const id = variantIdentity({
    revision_id: 'revision-fbba2e46a339',
    thicknesses_mm: [3, 1, 2],
    context: {
      support: 'clamped_perimeter',
      loads: {pressure_MPa: 1e-5, gravity_m_s2: [0, 0, 0]},
      material: {name: 'Acier élastique générique expérimental', density_kg_m3: 7850},
    },
  });
  assert.deepEqual(id.thicknesses_mm, [3, 1, 2]);
  assert.equal(id.material, 'Acier élastique générique expérimental');
  assert.equal(id.density_kg_m3, 7850);
  assert.equal(id.support, 'clamped_perimeter');
  assert.equal(id.pressure_MPa, 1e-5);
  assert.deepEqual(id.gravity_m_s2, [0, 0, 0]);
  assert.equal(id.revision_id, 'revision-fbba2e46a339');
  const empty = variantIdentity({});
  assert.deepEqual(empty.thicknesses_mm, []);
  assert.equal(empty.material, null);
  assert.equal(empty.revision_id, null);
  assert.equal(empty.support, null);
});

test('export keeps the selection captured at the click', () => {
  const comparison = {
    study_id: 'lot', index_a: 1, index_b: 2, result_signature_sha256: signature, superposition_allowed: true,
    variants: [{index: 1, thickness_mm: 1, max_displacement_mm: 0.2, min_uz_mm: -0.2, max_uz_mm: 0, max_von_mises_MPa: 12}],
  };
  const frozen = variantExportRequest({
    studyId: 'lot', indexA: 1, indexB: 2, signature, contents: 'complete', comparison,
    camera: {position: [0, 0, 1], target: [0, 0, 0]}, field: 'stress', amplification: 1, localScale: false,
  });
  comparison.index_b = 4;
  comparison.variants[0].max_displacement_mm = 9;
  comparison.result_signature_sha256 = 'b'.repeat(64);
  assert.equal(frozen.study, 'lot');
  assert.equal(frozen.index_a, 1);
  assert.equal(frozen.index_b, 2);
  assert.equal(frozen.signature, signature);
  assert.equal(frozen.contents, 'complete');
  assert.equal(frozen.capture.variants[0].max_displacement_mm, 0.2);
  const moved = variantExportRequest({
    studyId: 'lot', indexA: 1, indexB: 4, signature, contents: 'light', comparison,
    camera: null, field: 'stress', amplification: 1, localScale: false,
  });
  assert.equal(moved.capture, null);
  assert.equal(moved.index_b, 4);
  const refused = variantExportRequest({
    studyId: 'lot', indexA: 1, indexB: 2, signature, contents: 'light',
    comparison: {...comparison, index_b: 2, result_signature_sha256: signature, superposition_allowed: false},
    camera: null, field: 'stress', amplification: 1, localScale: false,
  });
  assert.equal(refused.capture, null);
  assert.equal(refused.index_a, 1);
});

test('a project export copies the two displayed calculations', () => {
  const comparison = {results: [
    {path: '/projets/a', id: 'calculation-a', signature: 'a'.repeat(64), name: longName},
    {path: '/projets/b', id: 'calculation-b', signature: 'b'.repeat(64), name: 'B'},
  ]};
  const selection = projectExportSelection(comparison);
  comparison.results[0].id = 'calculation-later';
  comparison.results[0].signature = 'c'.repeat(64);
  comparison.results.push({path: '/projets/c', id: 'calculation-c', signature: 'd'.repeat(64)});
  assert.deepEqual(selection, {
    left: {path: '/projets/a', run_id: 'calculation-a', signature: 'a'.repeat(64)},
    right: {path: '/projets/b', run_id: 'calculation-b', signature: 'b'.repeat(64)},
  });
  assert.equal(projectExportSelection({results: [comparison.results[0]]}), null);
  assert.equal(projectExportSelection(null), null);
});

test('variant chrome follows the theme and the 2D paper stays light', () => {
  const style = readFileSync(new URL('../src/style.css', import.meta.url), 'utf8');
  const workbench = readFileSync(new URL('../src/workbench.css', import.meta.url), 'utf8');
  const panel = readFileSync(new URL('../src/views/VariantsView.tsx', import.meta.url), 'utf8');
  const variant = style.slice(style.search(/\.variant-layout\s*\{/), style.search(/@media\s*\(max-width:\s*1100px\)\s*\{\s*\.variant-layout/));
  assert.equal(variant.includes('#f7f6f1'), false);
  assert.equal(variant.includes('#fffefb'), false);
  assert.equal(variant.includes('#985236'), false);
  assert.match(variant, /var\(--surface\)/);
  assert.match(variant, /var\(--surface-raised\)/);
  assert.match(workbench, /\.result-plan \{[^}]*var\(--drawing-background\)/);
  assert.equal(panel.includes('#985236'), false);
  assert.equal(panel.includes('stroke="#985236"'), false);
  assert.equal(/filter\s*:\s*invert/.test(workbench), false);
});
