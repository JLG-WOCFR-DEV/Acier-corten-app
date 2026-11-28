import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {trialBadge} from '../src/privacyTrialsModel.ts';

const trials = JSON.parse(readFileSync(new URL('../../src/oxypanel/data/motifs/catalog.json', import.meta.url), 'utf8')).entries.filter(row => row.legacy?.kind === 'trial').map(row => ({...row, id:row.legacy.id}));

test('the privacy-screen menu keeps the complexity order and a badge for each cut', () => {
  assert.deepEqual(trials.map(trial => trial.id), ['sparse', 'leaves', 'fronds', 'tight', 'close', 'island']);
  for (const trial of trials) {
    assert.equal(typeof trial.title, 'string');
    assert.equal(typeof trial.summary, 'string');
    assert.equal(typeof trial.lookFor, 'string');
    assert.match(trial.source, /\.svg$/);
  }
  assert.equal(trialBadge('checked_in_supported_scope'), 'Découpe provisoire acceptée');
  assert.equal(trialBadge('review_required'), 'Découpe à revoir');
  assert.equal(trialBadge('rejected'), 'Découpe refusée');
});
