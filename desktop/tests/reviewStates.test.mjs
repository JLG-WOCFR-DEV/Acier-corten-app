import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Effect, Schema } from 'effect';
import { ProjectSnapshot } from '../src/services/contracts/project.ts';
import { CuttingReview } from '../src/services/contracts/cuttingReview.ts';
import { DossierReview } from '../src/services/contracts/dossierReview.ts';
import { decodeWorkerResponse } from '../src/services/workerContracts.ts';
const fixture = JSON.parse(readFileSync(new URL('./reviewStates.fixture.json', import.meta.url)));
const decode = (schema, value) =>
  Effect.runPromise(Schema.decodeUnknownEffect(schema, { onExcessProperty: 'error' })(value));
test('real dispatcher snapshots expose the two review states, causes and publication journal', async () => {
  for (const [key, value] of Object.entries(fixture)) {
    assert.deepEqual(await decode(ProjectSnapshot, value), value, key);
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(value, 'open_project')), value, key);
    assert.equal(value.review_projection_version, 1);
    for (const scope of ['cutting', 'dossier']) {
      const review = value[scope + '_review'];
      assert.deepEqual(await decode(scope === 'cutting' ? CuttingReview : DossierReview, review), review);
      assert.equal(review.diagnostics.state, review.status);
    }
  }
});
test('versioned snapshots refuse missing review, reason, journal and identity fields', async () => {
  const nameless = structuredClone(fixture.accepted);
  for (const field of ['author', 'second_review', 'can_second_review', 'can_revoke', 'record_sha256'])
    delete nameless.dossier_review[field];
  await assert.rejects(decode(ProjectSnapshot, nameless));
  for (const path of [
    'cutting_review',
    'dossier_review',
    'review_people',
    'dossier_review.diagnostics',
    'cutting_review.diagnostics.codes',
    'dossier_review.diagnostics.journal',
    'dossier_review.diagnostics.journal.epochs',
  ]) {
    const value = structuredClone(fixture.accepted);
    const keys = path.split('.');
    let parent = value;
    for (const k of keys.slice(0, -1)) parent = parent[k];
    delete parent[keys.at(-1)];
    await assert.rejects(decode(ProjectSnapshot, value), path);
  }
});
test('contradictory states, causes, journal epochs and future projections fail closed', async () => {
  for (const change of [
    (v) => {
      v.review_projection_version = 2;
    },
    (v) => {
      v.dossier_review.diagnostics.schema_version = 2;
    },
    (v) => {
      v.dossier_review.diagnostics.state = 'stale';
    },
    (v) => {
      v.dossier_review.diagnostics.codes = ['context_changed'];
    },
    (v) => {
      v.dossier_review.diagnostics.journal.epochs.dossier++;
    },
    (v) => {
      v.dossier_review.diagnostics.journal.state = 'inconsistent';
    },
    (v) => {
      v.cutting_review.diagnostics.scope = 'dossier';
    },
    (v) => {
      v.dossier_review.diagnostics.authorizes_export = true;
    },
    (v) => {
      v.dossier_review.diagnostics.codes.push('identity_required');
    },
  ]) {
    const value = structuredClone(fixture.accepted);
    change(value);
    await assert.rejects(decode(ProjectSnapshot, value));
  }
  const blocked = structuredClone(fixture.unreadable);
  blocked.cutting_review.journal_id = fixture.accepted.cutting_review.journal_id;
  await assert.rejects(decode(ProjectSnapshot, blocked));
});
test('historical unversioned projections decode without invented diagnostics', async () => {
  const value = structuredClone(fixture.accepted);
  delete value.review_projection_version;
  for (const scope of ['cutting', 'dossier']) delete value[scope + '_review'].diagnostics;
  assert.deepEqual(await decode(ProjectSnapshot, value), value);
});
