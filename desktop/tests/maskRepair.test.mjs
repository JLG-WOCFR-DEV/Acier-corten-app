import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { analysedMaskRepairNotice, maskRepairNotice } from '../src/maskRepair.ts';
import { decodeWorkerResponse } from '../src/services/workerContracts.ts';

const python =
  process.env.ACIER_CORTEN_BASE_PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python', import.meta.url));
const replies = JSON.parse(
  execFileSync(python, ['-I', fileURLToPath(new URL('./maskRepair.fixture.py', import.meta.url))], {
    encoding: 'utf8',
    maxBuffer: 5 * 1024 * 1024,
  }),
);
const decode = (value, operation) => Effect.runPromise(decodeWorkerResponse(value, operation));
const notice =
  'Image nettoyée avant le tracé : les détails de moins de 30 mm ont pu disparaître ou se boucher. Comparez les contours à l’image.';

test('a repaired image says so in the inspector and after the analysis, in millimetres', async () => {
  const preview = await decode(replies.preview, 'preview_import');
  assert.equal(maskRepairNotice(preview.mask_repair, preview.mm_per_pixel), notice);
  const analysed = await decode(replies.analyze, 'analyze');
  assert.equal(analysedMaskRepairNotice(analysed.source_import), notice);
});

test('an exact, outdated or absent reading shows no notice', () => {
  assert.equal(maskRepairNotice(undefined, 10), null);
  assert.equal(analysedMaskRepairNotice(undefined), null);
  assert.equal(analysedMaskRepairNotice({ ...replies.analyze.source_import, state: 'stale' }), null);
});

test('a repair without its extent or its scale is refused', async () => {
  const broken = structuredClone(replies.analyze);
  broken.source_import.contract.preprocessing[2].mask_repair.smoothing_px = 4;
  await assert.rejects(decode(broken, 'analyze'));
  const unscaled = structuredClone(replies.preview);
  delete unscaled.mm_per_pixel;
  await assert.rejects(decode(unscaled, 'preview_import'));
});
