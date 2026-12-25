import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const trials = JSON.parse(readFileSync(new URL('../../src/oxypanel/data/motifs/catalog.json', import.meta.url), 'utf8')).entries.filter(row => row.legacy?.kind === 'trial').map(row => ({...row, id:row.legacy.id}));

test('the privacy-screen trials keep their complexity order and what to look for', () => {
  assert.deepEqual(trials.map(trial => trial.id), ['sparse', 'leaves', 'fronds', 'tight', 'close', 'island']);
  for (const trial of trials) {
    assert.equal(typeof trial.title, 'string');
    assert.equal(typeof trial.summary, 'string');
    assert.equal(typeof trial.lookFor, 'string');
    assert.match(trial.source, /\.svg$/);
  }
});
