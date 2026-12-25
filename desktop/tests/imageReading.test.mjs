import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { Effect } from 'effect';
import { isCurrentReading, readingChoices, readingDoubtNotice, readingLabel } from '../src/imageReading.ts';
import { findingMessage } from '../src/journeyMessages.ts';
import { readEditingCopy } from '../src/settingsRecoveryModel.ts';
import { decodeWorkerResponse } from '../src/services/workerContracts.ts';
import { TRANSIENT_READS } from '../src/services/transientReads.ts';

const python =
  process.env.ACIER_CORTEN_BASE_PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python', import.meta.url));
const replies = JSON.parse(
  execFileSync(python, ['-I', fileURLToPath(new URL('./imageReading.fixture.py', import.meta.url))], {
    encoding: 'utf8',
    maxBuffer: 10 * 1024 * 1024,
  }),
);
const decode = (value, operation) => Effect.runPromise(decodeWorkerResponse(value, operation));

test('the engine proposes readings, best first, and the choice removes the warning', async () => {
  const { readings } = await decode(replies.readings, 'suggest_readings');
  const choices = readingChoices(readings);
  assert.equal(choices[0].reading, 'red_green');
  assert.ok(choices.length >= 1 && choices.length <= 4);
  const doubtful = await decode(replies.doubtful, 'preview_import');
  assert.match(readingDoubtNotice(doubtful.reading_doubt), /peut être faux.*autre lecture/);
  const chosen = await decode(replies.chosen, 'preview_import');
  assert.equal(readingDoubtNotice(chosen.reading_doubt), null);
  assert.ok(isCurrentReading(chosen.raster, choices[0]) && !isCurrentReading(doubtful.raster, choices[0]));
  assert.ok(TRANSIENT_READS.has('suggest_readings'));
});

test('the analysis carries the warning in its findings and the reading in its receipt', async () => {
  const warned = await decode(replies.warned, 'analyze');
  assert.ok(warned.panels[0].findings.some((finding) => finding.code === 'IMAGE_READING'));
  assert.equal(findingMessage('IMAGE_READING').title, 'Lecture de l’image incertaine');
  // Pixel steps left by an older trace have their own words too, not the generic ones.
  assert.equal(findingMessage('STEPPED_CONTOUR').title, 'Contour en marches d’escalier');
  const analysed = await decode(replies.analyze, 'analyze');
  assert.equal(analysed.source_import.contract.preprocessing[2].reading, 'red_green');
  assert.ok(!analysed.panels[0].findings.some((finding) => finding.code === 'IMAGE_READING'));
});

test('a receipt that hides its reading, or an unknown reading, is refused', async () => {
  const silent = structuredClone(replies.analyze);
  delete silent.source_import.contract.preprocessing[2].reading;
  await assert.rejects(decode(silent, 'analyze'));
  const unknown = structuredClone(replies.readings);
  unknown.readings[0].reading = 'blue';
  await assert.rejects(decode(unknown, 'suggest_readings'));
  const remote = structuredClone(replies.readings);
  remote.readings[0].thumbnail = 'https://example.com/image.png';
  await assert.rejects(decode(remote, 'suggest_readings'));
});

test('readings whose metal falls apart are not offered, unless nothing else remains', () => {
  const reading = (detached_percent) => ({ reading: 'light', threshold: 128, invert: false, detached_percent });
  assert.equal(readingChoices([reading(0), reading(90)]).length, 1);
  assert.equal(readingChoices([reading(60), reading(90)]).length, 2);
  assert.equal(readingLabel(undefined), 'Luminosité');
});

test('an editing copy keeps the chosen reading and refuses an unknown one', () => {
  const project = replies.created.project;
  const copy = (reading) =>
    JSON.stringify({
      schema_version: 1,
      id: '01234567-89ab-cdef-0123-456789abcdef',
      base_sha256: 'a'.repeat(64),
      sequence: 1,
      saved_utc: '2026-12-23T00:00:00Z',
      values: {
        settings: project.settings,
        mechanical: project.mechanical,
        raster: { ...project.raster, reading },
      },
    });
  assert.equal(readEditingCopy(copy('red_blue'), project).values.raster.reading, 'red_blue');
  let refused = null;
  try {
    refused = readEditingCopy(copy('blue'), project);
  } catch {
    // Either way the unknown value never reaches the form.
  }
  assert.equal(refused, null);
});
