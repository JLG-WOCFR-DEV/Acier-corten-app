import './sourceLoader.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
const { partialLevels, provenance, validityRows } = await import('../src/validity.ts');
const { default: ValidityReport } = await import('../src/ValidityReport.tsx');

const balance = { relative_force_error: 1e-9, relative_moment_error: 1e-9, tolerance: 1e-3, passed: true };
const results = {
  max_displacement_mm: 0.1873,
  max_von_mises_MPa: 42.5,
  mass_kg: 1.1,
  balance,
  model_assessment: { status: 'no_limit_detected', yield: { ratio: 0.12 } },
};
const material = {
  name: 'S355J2W',
  E_MPa: 210000,
  poisson: 0.3,
  yield_strength_MPa: 355,
  yield_strength_source: 'EN 10025-5',
};
const lone = {
  id: 'r1',
  execution_status: 'completed',
  numerical_status: 'satisfactory',
  results,
  data: {
    execution_status: 'completed',
    mesh: { minimum_angle_deg: 28.4, passed_basic_checks: true },
    case: { support: 'simply_supported_perimeter', mesh: { size_mm: 3, levels: 3 }, material },
  },
};
const level = (n, mm) => ({
  execution_status: 'completed',
  mesh_size_mm: n,
  results: { max_displacement_mm: mm },
});
const study = (status, change) => ({
  ...lone,
  id: 's1',
  study: true,
  numerical_status: status,
  data: {
    ...lone.data,
    mesh: undefined,
    numerical_status: status,
    tolerances: { convergence: 0.01 },
    runs: [level(6, 0.18), level(3, 0.187), level(1.5, 0.1873)],
    convergence: [
      { levels: [1, 2], characteristic_relative_change: 0.03, field_relative_change: 0.03, passed: false },
      {
        levels: [2, 3],
        characteristic_relative_change: change,
        field_relative_change: change,
        passed: change <= 0.01,
      },
    ],
  },
});
const states = (evidence) => Object.fromEntries(validityRows(evidence).map((row) => [row.id, row.state]));
const NONE = { buckling: 'not_computed', unloading: 'not_computed', permanent: 'not_computed' };

test('a single mesh confirms nothing, and no quantity is left out', () => {
  assert.deepEqual(states({ run: lone }), {
    deflection: 'unconfirmed',
    stress: 'unconfirmed',
    distortion: 'not_computed',
    ...NONE,
  });
});

test('a converged deflection does not vouch for the stress peak', () => {
  const found = states({ run: study('satisfactory', 0.004) });
  assert.equal(found.deflection, 'confirmed');
  assert.equal(found.stress, 'unconfirmed');
  assert.equal(states({ run: study('not_converged', 0.05) }).deflection, 'not_converged');
});

test('a peak that keeps growing from mesh to mesh is not converged, whatever the deflection says', () => {
  // Measured on the 400 mm pilot sheet standing on its lower edge, 12 → 6 → 3 mm.
  const run = study('satisfactory', 0.0057);
  run.data.runs = [5.902549, 8.042289, 10.692963].map((max_von_mises_MPa, i) => ({
    ...level(12 / 2 ** i, 0.061),
    results: { max_displacement_mm: 0.061, max_von_mises_MPa },
  }));
  const [deflection, stress] = validityRows({ run });
  assert.equal(deflection.state, 'confirmed');
  assert.equal(stress.state, 'not_converged');
  assert.match(stress.detail, /le pic passe de 8,04 à 10,7 MPa/);
  run.data.runs[2].results.max_von_mises_MPa = 8.1;
  assert.equal(validityRows({ run })[1].state, 'unconfirmed');
});

test('studies count only for the run they were made on', () => {
  const stability = { status: 'completed', run_id: 's1', convergence: 'converged', factors: [12.5, 20, 30] };
  const cycle = {
    status: 'completed',
    run_id: 's1',
    convergence: 'not_converged',
    stress_convergence: 'not_converged',
    levels: [{ phases: { unloaded: { peak_resultant_mm: 0.0004 } } }],
  };
  const run = study('satisfactory', 0.004);
  const rows = Object.fromEntries(validityRows({ run, stability, cycle }).map((row) => [row.id, row]));
  assert.equal(rows.buckling.state, 'confirmed');
  assert.equal(rows.buckling.value, '× 12,5 le poids');
  assert.equal(rows.unloading.state, 'not_converged');
  assert.match(rows.unloading.detail, /pas un pli de la tôle/);
  assert.equal(rows.stress.state, 'not_converged');
  assert.equal(rows.permanent.value, null);
  assert.equal(states({ run: lone, stability, cycle }).buckling, 'not_computed');
  assert.equal(states({ run: lone, stability, cycle }).unloading, 'not_computed');
});

test('a study stopped by memory keeps its last mesh, marked as unconfirmed', () => {
  const stopped = {
    id: 's2',
    study: true,
    execution_status: 'failed',
    results: null,
    data: {
      execution_status: 'failed',
      reason: 'Mémoire insuffisante',
      case: lone.data.case,
      runs: [level(12, 1.2), { execution_status: 'failed', mesh_size_mm: 6 }],
    },
  };
  assert.equal(partialLevels(stopped).length, 1);
  const [deflection, stress] = validityRows({ run: stopped });
  assert.equal(deflection.value, '1,2 mm');
  assert.equal(deflection.state, 'unconfirmed');
  assert.match(deflection.detail, /Étude arrêtée avant la fin .* \(12 mm\)/);
  assert.equal(stress.state, 'not_computed');
  assert.ok(
    provenance(stopped).some(([label, value]) => label === 'Raison de l’arrêt' && value === 'Mémoire insuffisante'),
  );
  assert.deepEqual(partialLevels(study('satisfactory', 0.004)), []);
});

test('the table shows the distortion indicator, the mesh and the source of the grade', () => {
  const metrics = { flatness: { max_local_cut_density_m_per_m2: 31.4, cut_density_limit_m_per_m2: 40 } };
  const text = renderToStaticMarkup(createElement(ValidityReport, { run: lone, metrics }))
    .replace(/<[^>]+>/g, ' ')
    .replace(/[\s\u00a0\u202f]+/g, ' ');
  assert.match(text, /Voile de découpe 31,4 m\/m² de coupe Repère, pas un calcul/);
  assert.match(text, /La flèche sous charge n’est pas une déformation permanente/);
  assert.match(text, /contrôles de base satisfaits, angle minimal 28,4°/);
  assert.match(text, /355 MPa, source : EN 10025-5/);
});
