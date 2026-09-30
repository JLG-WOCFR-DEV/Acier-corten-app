import {test} from 'node:test';
import assert from 'node:assert/strict';
import {motifPreviewStaysOpen, targetInsideDialog} from '../src/shellContract.ts';
import {THICKNESS_UNIT, readThicknessMm, thicknessError, thicknessFieldValue} from '../src/probe/thicknessField.ts';

test('a numeric thickness keeps millimetres and rejects null, zero, and a non-finite value', () => {
  assert.equal(THICKNESS_UNIT, 'mm');
  assert.equal(readThicknessMm(Number.NaN), null);
  assert.equal(readThicknessMm(7.5), 7.5);
  assert.equal(thicknessFieldValue(null), '');
  assert.equal(thicknessFieldValue(7.5), 7.5);
  assert.equal(thicknessError(null), 'Saisissez une épaisseur positive et finie. L’unité reste le mm.');
  assert.match(thicknessError(0) ?? '', /mm/);
  assert.match(thicknessError(-1) ?? '', /mm/);
  assert.match(thicknessError(Number.POSITIVE_INFINITY) ?? '', /mm/);
  assert.equal(thicknessError(7.5), null);
  assert.equal(thicknessError(1e-6), null);
});

test('escape closes the motif preview unless the target is already inside a dialog', () => {
  assert.equal(motifPreviewStaysOpen('Escape', false, false, false, false), false);
  assert.equal(motifPreviewStaysOpen('Escape', false, false, false, true), true);
  assert.equal(motifPreviewStaysOpen('Escape', true, false, false, false), true);
  assert.equal(motifPreviewStaysOpen('Escape', false, true, false, false), true);
  assert.equal(motifPreviewStaysOpen('Escape', false, false, true, false), true);
  assert.equal(motifPreviewStaysOpen('Enter', false, false, false, false), true);
  assert.equal(targetInsideDialog(null), false);
});
