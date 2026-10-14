import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Effect, Schema } from 'effect';
import { ReviewPeopleState, ReviewPeopleChange, ReviewHistory } from '../src/services/contracts/reviewPeople.ts';
import { ProjectSnapshot } from '../src/services/contracts/project.ts';
import { decodeWorkerPayload } from '../src/services/workerContracts.ts';
const fixture = JSON.parse(readFileSync(new URL('./reviewPeople.fixture.json', import.meta.url)));
const decode = (schema, value) =>
  Effect.runPromise(Schema.decodeUnknownEffect(schema, { onExcessProperty: 'error' })(value));
test('declared names and second reviews decode real snapshots while rename preserves author identity', async () => {
  for (const key of [
    'unnamed',
    'named',
    'awaiting',
    'renamed',
    'reviewer',
    'reread',
    'revoked',
    'cuttingRevoked',
    'longName',
  ])
    assert.deepEqual(await decode(ProjectSnapshot, fixture[key]), fixture[key], key);
  const a = fixture.awaiting.dossier_review.author;
  assert.equal(fixture.renamed.review_people.value.active_id, a.identity_id);
  assert.deepEqual(fixture.renamed.dossier_review.author, a);
  assert.equal(fixture.renamed.dossier_review.can_second_review, false);
  assert.notEqual(fixture.reread.dossier_review.second_review.identity_id, a.identity_id);
  assert.equal(fixture.awaiting.dossier_review.decision, null);
  assert.equal(fixture.revoked.dossier_review.decision, null);
});
test('review history preserves withdrawn decisions and dates without granting export authority', async () => {
  for (const key of ['awaitingHistory', 'rereadHistory', 'revokedHistory', 'cuttingHistory']) {
    assert.deepEqual(await decode(ReviewHistory, fixture[key]), fixture[key]);
    assert.equal(fixture[key].authorizes_export, false);
  }
  const row = fixture.revokedHistory.records[0];
  assert.equal(row.state, 'revoked');
  assert.equal(row.decision.status, 'accepted');
  assert.equal(row.author.declared_name, 'Alice');
});
test('identity and action requests are strict before IPC', async () => {
  for (const key of [
    'nameRequest',
    'renameRequest',
    'createReviewerRequest',
    'secondRequest',
    'revokeRequest',
    'cuttingRevokeRequest',
  ])
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(fixture[key])), fixture[key]);
  for (const change of [
    { action: 'create', name: ' ' },
    { action: 'rename', id: 'Bob', name: 'Alice' },
    { action: 'policy', required: 'true' },
    { action: 'select', id: fixture.awaiting.review_people.value.active_id, name: 'Alias' },
  ])
    await assert.rejects(decode(ReviewPeopleChange, change));
  await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...fixture.secondRequest, record_sha256: 'unknown' })));
});
test('contradictory current reviewer flags and duplicate identity IDs fail closed', async () => {
  const copied = structuredClone(fixture.renamed);
  copied.dossier_review.can_second_review = true;
  await assert.rejects(decode(ProjectSnapshot, copied));
  const same = structuredClone(fixture.reread);
  same.dossier_review.second_review.identity_id = same.dossier_review.author.identity_id;
  await assert.rejects(decode(ProjectSnapshot, same));
  const duplicated = structuredClone(fixture.reviewer.review_people);
  duplicated.value.people.push(duplicated.value.people[0]);
  await assert.rejects(decode(ReviewPeopleState, duplicated));
  const qualified = structuredClone(fixture.reread);
  qualified.dossier_review.author.authorizes_export = true;
  await assert.rejects(decode(ProjectSnapshot, qualified));
  const unpublished = structuredClone(fixture.rereadHistory);
  unpublished.records[0].publication_verified = false;
  await assert.rejects(decode(ReviewHistory, unpublished));
});
