import {test} from 'node:test';
import assert from 'node:assert/strict';
import {CANCELLATION_SENTENCE, calculationJournal, displayedCalculationChoice, harmonizedCancellationReason, outcomeView} from '../src/cancellationDisplay.ts';
import {presentCalculation} from '../src/resultPresentation.ts';
import {sceneReadOperation} from '../src/shellContract.ts';
import {shellPrimary} from '../src/shellFrame.ts';
import {runIssue} from '../src/actionableError.ts';

const sentence = 'Annulé par l\u2019utilisateur';
const legacy = 'Annulation utilisateur';
const kept = {
  id: 'calculation-kept', panel: 1, execution_status: 'completed', current: true, solver: 'aster', study: false,
  results: {mass_kg: 0.0785, max_displacement_mm: 0.5, max_von_mises_MPa: 10},
  data: {execution_status: 'completed', case: {thickness_mm: 1, loads: {gravity_m_s2: [0, 0, 0]}}},
};
const cancelled = {
  id: 'calculation-cancelled', panel: 1, execution_status: 'cancelled', numerical_status: 'not_evaluated',
  reason: legacy, current: true, solver: 'aster', study: false,
  results: {max_displacement_mm: 12, mass_kg: 1, max_von_mises_MPa: 9},
  data: {
    execution_status: 'cancelled', reason: sentence,
    case: {thickness_mm: 1, loads: {gravity_m_s2: [0, 0, 0]}},
    results: {max_displacement_mm: 12},
  },
};

test('the project summary and the result detail share one cancellation sentence', () => {
  assert.equal(CANCELLATION_SENTENCE, sentence);
  assert.equal(harmonizedCancellationReason(legacy, sentence), sentence);
  assert.equal(harmonizedCancellationReason('', sentence), sentence);
  assert.equal(harmonizedCancellationReason(legacy, ''), sentence);
  assert.equal(harmonizedCancellationReason('cause mesurée', ''), 'cause mesurée');
  const issue = runIssue(cancelled);
  assert.equal(issue.title, 'Calcul annulé');
  assert.equal(issue.detail, sentence);
  assert.equal(runIssue({execution_status: 'cancelled', reason: legacy}).detail, sentence);
});

test('an empty choice keeps the last map and a reread leaves the cancellation cancelled', () => {
  const history = [cancelled, kept];
  const stored = structuredClone(history);
  assert.equal(displayedCalculationChoice(stored, ''), kept.id);
  assert.equal(displayedCalculationChoice(structuredClone(stored), ''), kept.id);
  assert.equal(displayedCalculationChoice(stored, cancelled.id), cancelled.id);
  assert.equal(displayedCalculationChoice(stored, 'calculation-other-panel'), cancelled.id);
  assert.equal(stored[0].execution_status, 'cancelled');
  assert.equal(stored[0].reason, legacy);
  assert.equal(presentCalculation(stored[0]).displacementMm, null);
  assert.equal(presentCalculation(stored[1]).displacementMm, 0.5);
  assert.equal(presentCalculation(stored[1]).calculationId, kept.id);
});

test('cancellation keeps the previous view and a relaunch opens a new execution', () => {
  const before = [kept];
  const afterCancel = [cancelled, kept];
  const stayed = outcomeView({mode: 'mechanics', view: '2d', runChoice: ''}, before, afterCancel);
  assert.equal(stayed.mode, 'results');
  assert.equal(stayed.view, '2d');
  assert.equal(stayed.runChoice, '');
  assert.equal(displayedCalculationChoice(afterCancel, stayed.runChoice), kept.id);
  assert.notEqual(displayedCalculationChoice(afterCancel, stayed.runChoice), cancelled.id);
  const journal = calculationJournal(afterCancel[0]);
  assert.equal(journal.level, 'error');
  assert.match(journal.text, /Annulé par l’utilisateur/);
  assert.match(journal.text, /vue précédente/);
  const relaunched = {...kept, id: 'calculation-relaunched', results: {...kept.results, max_displacement_mm: 0.4}};
  const opened = outcomeView(stayed, afterCancel, [relaunched, cancelled, kept]);
  assert.equal(opened.mode, 'results');
  assert.equal(opened.view, '3d');
  assert.equal(opened.runChoice, relaunched.id);
  assert.notEqual(opened.runChoice, cancelled.id);
  assert.equal(afterCancel[0].execution_status, 'cancelled');
  assert.equal(afterCancel[1].results.max_displacement_mm, 0.5);
  assert.equal(calculationJournal(relaunched).text, 'Calcul terminé. Résultats à examiner.');
  assert.equal(sceneReadOperation({mode: 'results', view: '3d', hasData: true, sceneKey: 'p:1:cancelled', busy: false, alreadyAttempted: false, hasSceneRun: true, stressMap: false}), null);
});

test('Relancer is available only when the case can be calculated again', () => {
  const ready = {mode: 'results', native: true, busy: false, hasProject: true, unsaved: false, usable: true, solverAvailable: true, interrupted: true};
  const again = shellPrimary(ready);
  assert.equal(again.id, 'calculate');
  assert.equal(again.label, 'Relancer');
  assert.equal(again.enabled, true);
  assert.equal(shellPrimary({...ready, busy: true}).enabled, false);
  assert.equal(shellPrimary({...ready, busy: true}).reason, 'Opération en cours.');
  assert.equal(shellPrimary({...ready, native: false}).enabled, false);
  assert.equal(shellPrimary({...ready, native: false}).reason, 'Aperçu en lecture seule.');
  assert.equal(shellPrimary({...ready, unsaved: true}).id, 'save-config');
  assert.equal(shellPrimary({...ready, usable: false}).enabled, false);
  assert.equal(shellPrimary({...ready, solverAvailable: false}).enabled, false);
  assert.equal(shellPrimary({...ready, interrupted: false}).label, 'Lancer le calcul');
});
