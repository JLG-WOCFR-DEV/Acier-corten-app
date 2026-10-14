import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Effect, Schema } from 'effect';
import { DossierReview, DossierChoices } from '../src/services/contracts/dossierReview.ts';
import { ProjectSnapshot } from '../src/services/contracts/project.ts';
import { decodeWorkerPayload } from '../src/services/workerContracts.ts';
const fixture = JSON.parse(readFileSync(new URL('./dossierReview.fixture.json', import.meta.url)));
const decode = (schema, value) =>
  Effect.runPromise(Schema.decodeUnknownEffect(schema, { onExcessProperty: 'error' })(value));
test('real dossier checklist snapshots decode without treating supplier or mechanical results as qualified', async () => {
  for (const name of [
    'empty',
    'ready',
    'foldMissing',
    'beforeExam',
    'examined',
    'allExamined',
    'accepted',
    'foreign',
    'reportCurrent',
    'reportOld',
  ]) {
    assert.deepEqual(await decode(ProjectSnapshot, fixture[name]), fixture[name], name);
    assert.equal(fixture[name].dossier_review.authorizes_export, false);
    assert.equal(fixture[name].dossier_review.qualification_status, 'not_evaluated');
  }
  assert.equal(fixture.accepted.dossier_review.status, 'accepted');
  assert.equal(fixture.foldMissing.dossier_review.items.find((i) => i.kind === 'bending').blocking, true);
  assert.equal(fixture.reportCurrent.dossier_review.items.find((i) => i.kind === 'mechanics').blocking, false);
  assert.equal(fixture.reportOld.dossier_review.items.find((i) => i.kind === 'mechanics').state, 'stale');
});
test('dossier requests require native review context and strict per-panel choices', async () => {
  for (const request of [fixture.choicesRequest, fixture.examineRequest])
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
  const choice = fixture.choicesRequest.choices;
  for (const bad of [
    { ...choice, schema_version: 2 },
    { ...choice, panel_count: 1 },
    { ...choice, pieces: choice.pieces.map((p, i) => (i ? p : { ...p, bending_required: 'false' })) },
  ])
    await assert.rejects(decode(DossierChoices, bad));
  await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...fixture.examineRequest, review_epoch: -1 })));
});
test('contradictory review summaries cannot advertise acceptance or examine optional mechanical work', async () => {
  const ready = fixture.ready.dossier_review;
  for (const edit of [
    { ...ready, can_accept: true },
    { ...ready, status: 'accepted' },
    { ...ready, remaining: 0 },
    { ...ready, authorizes_export: true },
    { ...ready, context: { ...ready.context, matrix_version: 1 } },
    {
      ...ready,
      items: ready.items.map((item) => (item.state === 'not_required' ? { ...item, examined: true } : item)),
    },
    { ...ready, items: [...ready.items, ready.items[0]] },
  ])
    await assert.rejects(decode(DossierReview, edit));
});
test('snapshot choices must agree with saved per-panel scope and current panel count', async () => {
  const changed = structuredClone(fixture.ready);
  changed.dossier_choices.choices.pieces[0].bending_required = true;
  await assert.rejects(decode(ProjectSnapshot, changed));
  const missing = structuredClone(fixture.ready);
  missing.dossier_choices.state = 'missing';
  await assert.rejects(decode(ProjectSnapshot, missing));
});
