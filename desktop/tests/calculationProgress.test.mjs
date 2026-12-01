import './sourceLoader.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { advanceCalculation, beginCalculation, calculationLabel, elapsedTime } from '../src/calculationProgress.ts';

test('calculation time spans mesh levels and restarts only the current stage clock', () => {
  const start = beginCalculation(150);
  const mesh = advanceCalculation(start, {stage:'mesh'}, 200);
  assert.equal(advanceCalculation(mesh, {stage:'mesh'}, 300), mesh);
  assert.equal(advanceCalculation(mesh, {stage:'analyze'}, 400), mesh);
  const level = advanceCalculation(mesh, {stage:'study-level',level:2}, 1000);
  const solver = advanceCalculation(level, {stage:'solver'}, 1500);
  assert.equal(calculationLabel(solver), 'Niveau 2 · Solveur');
  assert.equal(solver.started, 150);
  assert.equal(solver.stageStarted, 1500);
  assert.equal(elapsedTime(65001), '1 min 05 s');
  assert.equal(elapsedTime(-25), '0 min 00 s');
  const reused = advanceCalculation(start, {stage:'reuse'}, 160);
  assert.match(calculationLabel(reused), /Reprise/);
  assert.equal(calculationLabel(advanceCalculation(reused, {stage:'publication'}, 170)), 'Enregistrement');
});
