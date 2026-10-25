import { test } from 'node:test';
import assert from 'node:assert/strict';
import { occlusionText } from '../src/occlusionDisplay.ts';

test('occlusion reads square on first, then each side angle, with the edges counted', () => {
  const text = occlusionText({
    occlusion: { angles_deg: [0, 30, 45, 60], occluded: [0.62, 0.6858, 0.734, 0.8175], thickness_mm: 3 },
  });
  assert.equal(text.summary, 'Occulte 62 % de face, 69 % à 30°, 73 % à 45°, 82 % à 60°');
  assert.match(text.detail, /chants de 3 mm compris/);
  assert.match(text.detail, /sans cadre, poteaux/);
});

test('older or malformed analyses show no occlusion line', () => {
  for (const metrics of [
    undefined,
    {},
    { occlusion: null },
    { occlusion: { angles_deg: [0, 45], occluded: [0.5] } },
    { occlusion: { angles_deg: [], occluded: [] } },
    { occlusion: { angles_deg: [0], occluded: [NaN] } },
  ])
    assert.equal(occlusionText(metrics), null);
});
