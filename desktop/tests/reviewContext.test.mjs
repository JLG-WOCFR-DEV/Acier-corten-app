import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect, Schema } from 'effect';
import { ReviewContext, ReviewDecisionBinding, ReviewContextMatch } from '../src/services/contracts/reviewContext.ts';

const python =
  process.env.ACIER_CORTEN_BASE_PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python', import.meta.url));
const records = JSON.parse(
  execFileSync(python, ['-I', fileURLToPath(new URL('./reviewContext.fixture.py', import.meta.url))], {
    encoding: 'utf8',
  }),
);
const decode = (schema, value) =>
  Effect.runPromise(Schema.decodeUnknownEffect(schema, { onExcessProperty: 'error' })(value));

test('real source, all panel, quantity and profile contexts survive Effect without loss', async () => {
  for (const context of records.contexts) assert.deepEqual(await decode(ReviewContext, context), context);
  assert.deepEqual(await decode(ReviewDecisionBinding, records.binding), records.binding);
  for (const match of records.matches) assert.deepEqual(await decode(ReviewContextMatch, match), match);
  const [cutting, one, many, changed] = records.contexts;
  assert.equal(one.bindings.cutting_context_sha256, cutting.context_sha256);
  assert.equal(many.bindings.cutting_context_sha256, cutting.context_sha256);
  assert.equal(changed.bindings.cutting_context_sha256, cutting.context_sha256);
  assert.notEqual(one.context_sha256, many.context_sha256);
  assert.notEqual(one.context_sha256, changed.context_sha256);
  assert.ok(records.matches.every((m) => m.authorizes_export === false));
});

test('future, missing, malformed and inconsistent review contexts are rejected', async () => {
  const changes = [
    (c) => {
      c.schema_version = 2;
    },
    (c) => {
      c.matrix_version = 2;
    },
    (c) => {
      delete c.bindings.controls_sha256;
    },
    (c) => {
      c.geometry_eligible = false;
    },
    (c) => {
      c.bindings.panels[1].panel = 1;
    },
    (c) => {
      c.bindings.panels[0].dxf_sha256 = null;
    },
    (c) => {
      c.bindings.panels[0].wkt_sha256 = 'unknown';
    },
    (c) => {
      c.extra = true;
    },
  ];
  for (const change of changes) {
    const context = structuredClone(records.contexts[0]);
    change(context);
    await assert.rejects(decode(ReviewContext, context));
  }
  const dossier = structuredClone(records.contexts[1]);
  dossier.bindings.pieces[2].quantity = 1.5;
  await assert.rejects(decode(ReviewContext, dossier));
  dossier.bindings.pieces[2].quantity = 10001;
  await assert.rejects(decode(ReviewContext, dossier));
});

test('content match never becomes an export authorization or an accepted unknown decision', async () => {
  await assert.rejects(decode(ReviewContextMatch, { ...records.matches[0], authorizes_export: true }));
  await assert.rejects(decode(ReviewContextMatch, { ...records.matches[1], context_matches: true }));
  await assert.rejects(decode(ReviewDecisionBinding, { ...records.binding, status: 'approved' }));
  await assert.rejects(decode(ReviewDecisionBinding, { ...records.binding, schema_version: 2 }));
});
