import './sourceLoader.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
const { connectedDirection, displacementPeaks, examinationScale, invisibleAtTrueScale, runLength, section } =
  await import('../src/deflectionSection.ts');
const { default: DeflectionPanel } = await import('../src/view3d/DeflectionPanel.tsx');

/** Two sheets of 40 mm in X separated by a 20 mm opening, on a grid of 10 mm; the left one bends as uz = −x²/1000. */
function plate(change = {}) {
  const positions_mm = [],
    displacements_mm = [],
    triangles = [];
  for (const start of [0, 60])
    for (let i = 0; i < 4; i++)
      for (let j = 0; j < 3; j++) {
        const first = positions_mm.length;
        for (const [x, y] of [
          [start + 10 * i, 10 * j],
          [start + 10 * i + 10, 10 * j],
          [start + 10 * i, 10 * j + 10],
          [start + 10 * i + 10, 10 * j + 10],
        ]) {
          positions_mm.push([x, y, 0]);
          displacements_mm.push(start ? [0, -0.3, 0] : [0, 0, -(x * x) / 1000]);
        }
        triangles.push([first, first + 1, first + 2], [first + 2, first + 1, first + 3]);
      }
  return {
    kind: 'result',
    width_mm: 100,
    height_mm: 30,
    thickness_mm: 3,
    max_displacement_mm: 1.6,
    run_id: 'r',
    positions_mm,
    displacements_mm,
    triangles,
    stress: { location: 'element_envelope', element_MPa: triangles.map(() => 1), max_MPa: 1, display_method: 'm' },
    ...change,
  };
}
const text = (node) =>
  renderToStaticMarkup(node)
    .replace(/<[^>]+>/g, ' ')
    .replace(/[\s\u00a0\u202f]+/g, ' ');
const panel = (data, scale = 0, steered = false) =>
  createElement(DeflectionPanel, {
    data,
    scale,
    setScale() {},
    reference: false,
    setReference() {},
    onProbe() {},
    disabled: false,
    steered,
  });

test('a cut follows the metal, on and between nodes, and stops at the opening', () => {
  for (const place of [10, 14]) {
    const runs = section(plate(), 'x', place);
    assert.deepEqual(
      runs.map((run) => [run[0].at, run.at(-1).at]),
      [
        [0, 40],
        [60, 100],
      ],
    );
    assert.ok(Math.abs(runs[0].at(-1).uz + 1.6) < 1e-9);
    assert.ok(runs[0].every((p) => p.uz <= 0) && runs[1].every((p) => p.uz === 0));
  }
  assert.deepEqual(section(plate(), 'y', 50), []);
});

test('the total and the component across the sheet keep their own maximum', () => {
  const data = plate();
  data.displacements_mm[data.displacements_mm.length - 1] = [3, 0, 0];
  const { total, normal } = displacementPeaks(data);
  assert.equal(total.total_mm, 3);
  assert.deepEqual(normal.displacement_mm, [0, 0, -1.6]);
  assert.equal(normal.position_mm[0], 40);
  assert.equal(connectedDirection(data, normal.position_mm), 'x');
  assert.equal(runLength(undefined), 0);
});

test('a partial field gives no figure and no shape, only the reason', () => {
  const data = plate();
  data.displacements_mm.pop();
  assert.equal(displacementPeaks(data), null);
  assert.equal(displacementPeaks(plate({ kind: 'geometry' })), null);
  const shown = text(panel(data));
  assert.match(shown, /Modèle seul : ce calcul ne contient pas de déplacement exploitable/);
  assert.doesNotMatch(shown, /Amplifier/);
});

test('amplifying keeps every figure and changes only the drawn line', () => {
  const markup = [0, 1, 6].map((scale) => renderToStaticMarkup(panel(plate(), scale)));
  const figures = markup.map((html) => html.match(/<dl>.*?<\/dl>/)[0]);
  assert.equal(new Set(figures).size, 1);
  assert.match(text(panel(plate(), 6)), /déplacement ×6\. Flèche maximale sur cette coupe : 1,6 mm/);
  assert.equal(new Set(markup.map((html) => html.match(/class="section-moved" d="([^"]+)"/)[1])).size, 3);
  assert.equal(new Set(markup.map((html) => html.match(/class="section-rest" d="([^"]+)"/)[1])).size, 1);
});

test('a displacement too small for the screen is explained at ×1', () => {
  assert.equal(examinationScale(plate()), 6);
  assert.equal(invisibleAtTrueScale(0.19, 100), true);
  assert.equal(invisibleAtTrueScale(0.2, 100), false);
  const small = plate();
  small.displacements_mm = small.displacements_mm.map((move) => move.map((v) => v / 100));
  assert.match(text(panel(small, 1)), /la tôle paraît droite, le déplacement existe quand même/);
  assert.doesNotMatch(text(panel(small, 0)), /paraît droite/);
  assert.doesNotMatch(text(panel(plate(), 1)), /paraît droite/);
});

test('views driven together by their page show the figures without a second set of buttons', () => {
  const shown = text(panel(plate(), 1, true));
  assert.doesNotMatch(shown, /Au repos/);
  assert.match(shown, /Déplacement total maximal/);
});

test('a sheet that stays in its plane shows no deflection made of rounding', () => {
  const upright = plate();
  upright.displacements_mm = upright.displacements_mm.map(([, , z]) => [0, z / 26, z * 1e-10]);
  const shown = text(panel(upright, 0));
  assert.match(shown, /perpendiculaire à la tôle Aucune : tout le déplacement reste dans le plan/);
  assert.match(shown, /Pas de coupe à dessiner/);
  assert.doesNotMatch(shown, /Coupe dans le sens|0,0000/);
});
