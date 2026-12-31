import assert from 'node:assert/strict';
import test from 'node:test';
import {
  asked,
  consequences,
  newFindings,
  edgesText,
  frameText,
  interval,
  sameRequest,
  scaleText,
  seriesProblem,
  targetProblem,
} from '../src/formatAdaptation.ts';
import { declaredPost, startingNeed } from '../src/privacyNeed.ts';
import { formatPreview, hole } from './formatFixture.mjs';

test('a fixed element says the edge it is tied to, and only what changes', () => {
  const centred = {
    ...hole,
    y: 'center',
    edges_before_mm: { left: 20, top: 900, right: 868, bottom: 888 },
    edges_after_mm: { left: 20, top: 914.4, right: 882.4, bottom: 902.4 },
  };
  assert.equal(edgesText(centred), 'gauche 20 mm · haut 900 → 914,4 mm');
  assert.deepEqual(Object.keys(asked(centred)), ['panel', 'kind', 'rect_mm', 'x', 'y', 'position_mm']);
});

test('an even frame is said once', () => {
  assert.equal(frameText({ left: 60, top: 60, right: 60, bottom: 60 }), '60 mm partout');
  assert.match(frameText({ left: 60, top: 80, right: 60, bottom: 60 }), /haut 80/);
  assert.equal(frameText(null), 'plaque pleine');
});

test('only what the original did not have is said, broken rules apart', () => {
  const [panel] = formatPreview({ width_mm: 500, height_mm: 1800, mode: 'crop' }).panels;
  assert.deepEqual(newFindings(panel), {
    broken: ['La flexion dépasse la limite élastique.'],
    toExamine: ['Métal étroit à vérifier.'],
  });
  assert.deepEqual(newFindings({ before: panel.after, after: panel.after }), { broken: [], toExamine: [] });
  const twice = { ...panel.after, findings: [...panel.after.findings, panel.after.findings[0]] };
  assert.deepEqual(newFindings({ before: panel.after, after: twice }).toExamine, ['Métal étroit à vérifier.']);
  assert.deepEqual(newFindings({ before: panel.after, after: null }), { broken: [], toExamine: [] });
});

test('lost bars and cut openings are said', () => {
  const [panel] = formatPreview({ width_mm: 800, height_mm: 1800, mode: 'crop' }).panels;
  const drawing = { ...panel.drawing, merged_openings: 3, dropped_openings: 1, cut_openings: 2, scale: 1.02 };
  const lines = consequences({ ...panel, drawing, after: panel.after });
  assert.equal(lines.length, 3);
  assert.match(lines[0], /3 ajours se rejoignent/);
  assert.match(scaleText(1.02), /de 2 %/);
  assert.match(scaleText(3.4), /3,4 fois/);
  assert.equal(scaleText(1), '');
  assert.deepEqual(consequences({ ...panel, after: null, drawing: null }), []);
});

test('the target must be another readable format', () => {
  assert.match(targetProblem(900, 1800, [900, 1800]), /différent/);
  assert.match(targetProblem(Number.NaN, 1800, [900, 1800]), /entre 50/);
  assert.equal(targetProblem(914.4, 1828.8, [900, 1800]), '');
  assert.ok(!sameRequest(null, { width_mm: 1, height_mm: 1, mode: 'crop' }));
});

test('the interval counts the play on each side of a post, once without one', () => {
  assert.equal(interval(60, 5), 70);
  assert.equal(interval(0, 5), 5);
  assert.equal(seriesProblem({ post_width_mm: 60, play_mm: 5 }), '');
  assert.match(seriesProblem({ post_width_mm: Number.NaN, play_mm: 5 }), /montant/);
  assert.match(seriesProblem({ post_width_mm: 0, play_mm: 101 }), /Jeu/);
});

test('the declared post serves the sightlines while the interval is its own', () => {
  const project = { settings: { gap_mm: 70 }, format_adaptation: { series: { gap_mm: 70, post_width_mm: 60 } } };
  assert.equal(declaredPost(project), 60);
  assert.equal(declaredPost({ ...project, settings: { gap_mm: 80 } }), undefined);
  assert.equal(declaredPost({ settings: {} }), undefined);
  assert.equal(startingNeed(null, 70, 60).post_width_mm, 60);
  assert.equal(startingNeed(null, 70).post_width_mm, 40);
  assert.equal(startingNeed(null, 0).post_width_mm, 0);
});
