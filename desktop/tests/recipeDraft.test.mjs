import {test} from 'node:test';
import assert from 'node:assert/strict';
import {draftFromStep,sameDraft} from '../src/recipeDraft.ts';

test('editing a step starts from its own parameters', () => {
  const step = {id:'step-a', type:'pattern', parameters:{kind:'rounds', radius_mm:6, columns:2}};
  const draft = draftFromStep(step);
  draft.radius_mm = 18;
  assert.equal(step.parameters.radius_mm, 6);
  assert.equal(sameDraft(draft, step), false);
  assert.equal(sameDraft(draftFromStep(step), step), true);
  assert.equal(sameDraft({}, {id:'import', type:'import'}), true);
});
