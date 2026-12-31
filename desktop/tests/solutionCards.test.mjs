import './sourceLoader.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
const { default: SolutionCards, firstShown, solutionTitle } = await import('../src/SolutionCards.tsx');

const solution = (name, change = {}) => ({
  name,
  status: 'calculated',
  reason: null,
  proposal_id: null,
  roles: [],
  descriptions: ['Pont 12 mm (10, 20) → (40, 20)'],
  deflection_mm: 0.12,
  improvement_percent: 30.4,
  mesh_mm: 3,
  checked_meshes: 1,
  added_mass_g: 8.44,
  visible_length_mm: 30,
  added_cut_mm: -12,
  findings: [],
  excluded: [],
  beaten_by: [],
  two_people: false,
  ...change,
});
const other = { id: 'proposal-2' };
const proposal = (solutions, alternatives = [other]) => ({
  id: 'proposal-1',
  alternatives,
  reinforcement_search: { solutions, alternatives_admitted_mm: 0.15, verification: [{ baseline_mm: 0.18 }] },
});
const markup = (value, shown = 'proposal-1', onShow = () => {}) =>
  renderToStaticMarkup(
    createElement(SolutionCards, {
      proposal: value,
      shown,
      busy: false,
      onShow,
      comparator: { path: '/p', panel: 1, native: true, perform: async () => undefined },
    }),
  );
const text = (html) => html.replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0\u202f]+/g, ' ');

test('an answer carries every name it earned, or only a number', () => {
  assert.equal(
    solutionTitle(solution('a', { roles: ['short_link', 'min_mass'] }), 1),
    'Liaison courte et masse ajoutée minimale',
  );
  assert.equal(solutionTitle(solution('a'), 2), 'Solution 3');
});

test('each calculated answer opens its own proposal and shows what it costs', () => {
  const html = markup(
    proposal([
      solution('s1', { roles: ['min_deflection'] }),
      solution('s2', { proposal_id: 'proposal-2', roles: ['min_mass'] }),
    ]),
  );
  assert.match(text(html), /2 solutions distinctes Dessin actuel : flèche 0,18 mm/);
  assert.match(text(html), /Flèche 0,12 mm \(−30,4 %\) Masse ajoutée 8,4 g Barres visibles 30 mm Coupe ajoutée −12 mm/);
  assert.match(text(html), /Preuve éléments finis, maille 3 mm, une seule maille/);
  assert.match(html, /aria-pressed="true"[^>]*>Affichée sur le dessin/);
  assert.match(html, /aria-pressed="false"[^>]*>Voir cette solution/);
  assert.match(text(html), /estimations de poutre, à ne pas classer/);
});

test('an answer still to calculate has no figure, no button and no rank', () => {
  const failed = solution('s2', {
    status: 'to_calculate',
    reason: 'Mémoire insuffisante',
    deflection_mm: null,
    improvement_percent: null,
    mesh_mm: null,
    checked_meshes: 0,
    excluded: ['Mémoire insuffisante'],
  });
  const html = markup(proposal([solution('s1'), failed], undefined));
  assert.match(text(html), /Flèche à calculer/);
  assert.match(text(html), /criblage seul, reste à calculer Écartée du classement : Mémoire insuffisante/);
  assert.equal(html.match(/aria-pressed=/g).length, 1);
});

test('one distinct answer is announced as such, and a beaten one names the better', () => {
  assert.match(text(markup(proposal([solution('s1')]))), /Une seule solution distincte .*Aucune autre piste/);
  const html = markup(
    proposal([
      solution('s1', { roles: ['min_mass'] }),
      solution('s2', { proposal_id: 'proposal-2', beaten_by: ['s1'] }),
    ]),
  );
  assert.match(html, /data-state="beaten"/);
  assert.match(text(html), /« Masse ajoutée minimale » fait aussi bien ou mieux sur chaque critère/);
});

test('a bar that a shorter one matches is neither shown first nor listed first', () => {
  const value = proposal([
    solution('s1', { roles: ['min_deflection'], beaten_by: ['s2'] }),
    solution('s2', { roles: ['short_link'], proposal_id: 'proposal-2' }),
  ]);
  assert.equal(firstShown(value).id, 'proposal-2');
  assert.deepEqual(
    [...markup(value).matchAll(/data-solution="(s\d)"/g)].map((match) => match[1]),
    ['s2', 's1'],
  );
  assert.equal(firstShown(proposal([solution('s1', { excluded: ['x'] })])).id, 'proposal-1');
  assert.equal(firstShown({ id: 'old', reinforcement_search: {} }).id, 'old');
});

test('once the drawing has changed the figures stay, with nothing left to apply', () => {
  const html = markup(proposal([solution('s1'), solution('s2', { proposal_id: 'proposal-2' })]), 'proposal-1', null);
  assert.match(text(html), /Le dessin a changé depuis cette recherche.*relancez la recherche/);
  assert.match(text(html), /Dessin de départ : flèche 0,18 mm/);
  assert.doesNotMatch(html, /Voir cette solution|Affichée sur le dessin/);
});
