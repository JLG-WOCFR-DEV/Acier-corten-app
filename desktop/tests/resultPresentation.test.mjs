import {test} from 'node:test';
import assert from 'node:assert/strict';
import {figuresForChoice, pairedGeometry, presentCalculation} from '../src/resultPresentation.ts';
import {themeChangeKeepsState} from '../src/shellContract.ts';

const balance = {relative_force_error: 0.002, relative_moment_error: 0.003, tolerance: 0.01, passed: true};
const thin = {
  id: 'calculation-thin', revision: 'revision-thin', panel: 1, current: true, solver: 'aster', study: false,
  execution_status: 'completed', numerical_status: 'satisfactory',
  results: {mass_kg: 0.0785, max_displacement_mm: 0.658747, max_von_mises_MPa: 270, balance, model_assessment: {status: 'beyond_elastic_model', yield: {strength_MPa: 250}}},
  data: {case: {thickness_mm: 1, loads: {gravity_m_s2: [0, 0, 0]}}},
};
const thick = {
  ...thin, id: 'calculation-thick', revision: 'revision-thick', current: false,
  results: {mass_kg: 0.2355, max_displacement_mm: 0.024398, max_von_mises_MPa: 30, balance, model_assessment: {status: 'missing_data'}},
  data: {case: {thickness_mm: 3, loads: {gravity_m_s2: [0, 0, 0]}}},
};
const runs = [thin, thick];

test('two revisions keep their own thickness, displacement and reference weight', () => {
  const first = figuresForChoice(runs, 1, thin.id);
  const second = figuresForChoice(runs, 1, thick.id);
  assert.equal(first.calculationId, 'calculation-thin');
  assert.equal(first.revision, 'revision-thin');
  assert.equal(first.thicknessMm, 1);
  assert.equal(first.displacementMm, 0.658747);
  assert.equal(first.referenceWeightN ?? first.weightN, 0.0785 * 9.80665);
  assert.deepEqual(first.gravityForceN, [0, 0, 0]);
  assert.notEqual(first.weightN, first.gravityForceN[1]);
  assert.equal(second.calculationId, 'calculation-thick');
  assert.equal(second.thicknessMm, 3);
  assert.equal(second.displacementMm, 0.024398);
  assert.equal(second.massKg, 0.2355);
  assert.equal(pairedGeometry(second, {calculationId: first.calculationId, mesh: 'thin'}), null);
  assert.equal(pairedGeometry(second, {calculationId: second.calculationId, mesh: 'thick'}).mesh, 'thick');
});

test('a rapid choice never borrows the previous calculation', () => {
  const shown = figuresForChoice(runs, 1, thin.id);
  const next = figuresForChoice(runs, 1, thick.id);
  assert.equal(pairedGeometry(next, {calculationId: shown.calculationId, mesh: 'thin'}), null);
  assert.notEqual(next.displacementMm, shown.displacementMm);
  assert.equal(figuresForChoice(runs, 1, 'calculation-absent').calculationId, null);
  assert.equal(figuresForChoice(runs, 1, 'calculation-absent').displacementMm, null);
  assert.equal(figuresForChoice(runs, 1, 'geometry').displacementMm, null);
  assert.equal(figuresForChoice(runs, 2, '').calculationId, null);
});

test('cancelled, failed and incomplete calculations publish no displacement', () => {
  for (const execution_status of ['cancelled', 'failed', 'timed_out', 'running']) {
    const presented = presentCalculation({...thick, id: execution_status, execution_status, results: {...thick.results, max_displacement_mm: 12}});
    assert.equal(presented.displacementMm, null);
    assert.equal(presented.stressMPa, null);
    assert.equal(presented.massKg, null);
    assert.equal(presented.weightN, null);
    assert.equal(presented.gravityForceN, null);
    assert.equal(presented.usable, false);
    assert.equal(presented.numericalClass, 'non évaluée');
    assert.equal(presented.qualification, 'Non évaluée');
    assert.equal(presented.caseThicknessMm, 3);
  }
  const unread = presentCalculation({...thick, read_error: 'manifest changed', execution_status: 'completed'});
  assert.equal(unread.execution, 'illisible');
  assert.equal(unread.displacementMm, null);
  assert.equal(unread.caseThicknessMm, null);
  const empty = presentCalculation({...thin, results: null});
  assert.equal(empty.execution, 'incomplète');
  assert.equal(empty.displacementMm, null);
});

test('an old result stays old when the draft is unsaved, and keeps its own figures', () => {
  const old = presentCalculation(thick, false);
  assert.equal(old.freshness, 'ancienne');
  assert.equal(old.current, false);
  assert.equal(old.displacementMm, 0.024398);
  const hidden = presentCalculation({...thin, current: true}, true);
  assert.equal(hidden.freshness, 'ancienne');
  assert.equal(hidden.current, false);
  assert.equal(hidden.calculationId, 'calculation-thin');
  assert.equal(hidden.thicknessMm, 1);
});

test('a non-converged study stays unqualified and does not borrow another displacement', () => {
  const study = {
    ...thin, id: 'calculation-study', study: true,
    data: {
      ...thin.data, numerical_status: 'not_converged', case: {thickness_mm: 2, loads: {gravity_m_s2: [0, -9.81, 0]}},
      tolerances: {convergence: 0.01}, runs: [{execution_status: 'completed'}, {execution_status: 'completed'}, {execution_status: 'completed'}],
      convergence: [{levels: [2, 3], characteristic_relative_change: 0.02, field_relative_change: 0.03, passed: false}],
    },
  };
  const presented = presentCalculation(study);
  assert.equal(presented.numericalClass, 'non convergée');
  assert.equal(presented.qualification, 'Non évaluée');
  assert.equal(presented.displacementMm, thin.results.max_displacement_mm);
  assert.equal(presented.thicknessMm, 2);
  assert.equal(pairedGeometry(presented, {calculationId: thick.id, mesh: 'other'}), null);
  assert.notEqual(presented.weightN, 0);
  assert.equal(presented.gravityForceN[0], 0);
  assert.ok(presented.gravityForceN[1] < 0);
});

test('a model without a material limit keeps the calculation and the qualification', () => {
  const presented = presentCalculation(thick);
  assert.equal(presented.materialLimit, 'absente');
  assert.equal(presented.modelStatus, 'missing_data');
  assert.equal(presented.qualification, 'Non évaluée');
  assert.equal(presented.numericalClass, 'isolé');
  assert.equal(presented.displacementMm, 0.024398);
  assert.equal(presented.execution, 'terminée');
  const limited = presentCalculation(thin);
  assert.equal(limited.materialLimit, 'renseignée');
  assert.equal(limited.qualification, 'Non évaluée');
});

test('the presentation does not change when only the theme changes', () => {
  const before = presentCalculation(thin, true);
  const kept = themeChangeKeepsState({draft: before, unsaved: true, sceneKey: 'démonstration:1:calculation-thin'});
  assert.equal(kept.sceneKey, 'démonstration:1:calculation-thin');
  assert.equal(kept.unsaved, true);
  assert.deepEqual(kept.draft, before);
  assert.deepEqual(presentCalculation(thin, true), before);
  assert.equal(JSON.stringify(before).includes('dark'), false);
  assert.equal(JSON.stringify(before).includes('light'), false);
});
