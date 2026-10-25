import { test } from 'node:test';
import assert from 'node:assert/strict';
import { svgReadSummary, svgStrokeChoices } from '../src/svgStrokes.ts';
import { operationIssue } from '../src/actionableError.ts';

test('the stroke choice starts on refusal and offers conversion or ignoring', () => {
  assert.deepEqual(
    svgStrokeChoices.map((choice) => choice.value),
    ['refuse', 'metal', 'ignore'],
  );
});

test('only non-zero reader counts are listed, singular and plural in French', () => {
  assert.equal(
    svgReadSummary({ strokes_converted: 3, strokes_ignored: 0, symbols_resolved: 1 }),
    '3 traits convertis en métal · 1 symbole résolu',
  );
  assert.equal(
    svgReadSummary({ strokes_converted: 0, strokes_ignored: 1, symbols_resolved: 2 }),
    '1 trait ignoré · 2 symboles résolus',
  );
  for (const read of [undefined, null, {}, { strokes_converted: 0, strokes_ignored: 0, symbols_resolved: 0 }])
    assert.equal(svgReadSummary(read), '');
});

test('a thick stroke refusal points to the normalization choice', () => {
  const issue = operationIssue({
    kind: 'worker_error',
    message: 'Convertir les traits graphiques en surfaces avant import.',
    code: 'svg_thick_stroke',
  });
  assert.equal(issue.title, 'Traits épais dans le SVG');
  assert.match(issue.next, /Normaliser le SVG/);
});
