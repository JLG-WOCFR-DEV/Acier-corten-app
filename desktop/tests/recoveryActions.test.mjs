import {test} from 'node:test';
import assert from 'node:assert/strict';
import {recoveryActions} from '../src/recoveryActions.ts';

test('a structured recovery message names the explicit action', () => {
  assert.deepEqual(recoveryActions('project.json illisible. Reprise explicite : recover_project.'), ['recover_project']);
  assert.deepEqual(recoveryActions('Reprise explicite : resume_pending_project.'), ['resume_pending_project']);
  assert.deepEqual(recoveryActions('Version future conservée.'), []);
});
