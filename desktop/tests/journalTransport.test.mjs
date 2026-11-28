import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, realpathSync, rmSync, readFileSync, readdirSync, unlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createEffectWorkerTransport } from '../src/services/workerService.ts';
import { createCorrelatedWorkerDriver } from '../src/services/correlatedWorker.ts';
import { journalMutationRequest } from '../src/projectSession.ts';
import { WorkerBusinessError, WorkerContractError } from '../src/services/workerErrors.ts';
const repository = fileURLToPath(new URL('../../', import.meta.url));
const python = process.env.ACIER_CORTEN_BASE_PYTHON || repository + '.venv/bin/python';

test('Effect decodes current contexts, persists correlated request IDs and refuses stale writes before execution', async () => {
  // Canonical base: creation paths come back resolved, and macOS's tmpdir sits under /var -> private/var.
  const base = realpathSync(mkdtempSync(join(tmpdir(), 'acier-journal-effect-')));
  let transport;
  try {
    const setup = [
      'import json,sys',
      'from pathlib import Path',
      'from oxypanel import projects',
      'base=Path(sys.argv[1]); source=base/"source.svg"',
      'source.write_text(\'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>\')',
      'projects.new_project(base/"project",source,{"panel_width_mm":100,"panel_height_mm":200})',
      'projects.analyze_project(base/"project")',
      'print(json.dumps(projects.snapshot(base/"project")))',
    ].join('\n');
    const initial = JSON.parse(execFileSync(python, ['-I', '-c', setup, base], { cwd: repository }).toString());
    let calls = 0,
      sequence = 0;
    const raw = {
      async request(payload, id) {
        calls++;
        // Same native framing contract, also tested against the real Rust exchange.
        const { expected_context, ...domain } = payload;
        const input = {
          protocol_version: 1,
          request_id: id,
          payload: domain,
          ...(expected_context === undefined ? {} : { expected_context }),
        };
        let stdout;
        try {
          stdout = execFileSync(python, ['-I', '-m', 'oxypanel.desktop_worker'], {
            cwd: repository,
            // The library follows XDG_DATA_HOME on Linux but HOME on macOS.
            env: {
              ...process.env,
              XDG_DATA_HOME: join(base, 'owned-data'),
              ...(process.platform === 'darwin' ? { HOME: join(base, 'owned-data') } : {}),
            },
            input: JSON.stringify(input),
            stdio: ['pipe', 'pipe', 'pipe'],
          }).toString();
        } catch (error) {
          stdout = error.stdout.toString();
        }
        const events = stdout
          .trim()
          .split('\n')
          .map((line) => JSON.parse(line));
        const error = events.find((event) => event.event === 'error');
        if (error)
          throw JSON.stringify({
            protocol_version: 1,
            request_id: id,
            operation: domain.operation,
            kind: 'worker_error',
            code: error.data.code ?? null,
            message: error.data.message,
          });
        return {
          protocol_version: 1,
          request_id: id,
          operation: domain.operation,
          data: events.find((event) => event.event === 'result').data,
        };
      },
      async cancel() {
        throw Error('No calculation is started');
      },
      async listen() {
        return () => {};
      },
    };
    transport = createEffectWorkerTransport(
      createCorrelatedWorkerDriver(
        raw,
        (error) => {
          throw error;
        },
        () => `effect-native-${++sequence}`,
      ),
    );
    transport.mount();
    const body = {
      operation: 'configure',
      path: initial.path,
      settings: { ...initial.project.settings, panel_width_mm: 110 },
      mechanical: initial.project.mechanical,
      raster: initial.project.raster,
    };
    const request = journalMutationRequest(initial, body);
    const result = await transport.request(request);
    assert.equal(result.project.settings.panel_width_mm, 110);
    assert.notEqual(result.journal_context_sha256, initial.journal_context_sha256);
    assert.equal(calls, 1);
    const plans = () =>
      readdirSync(join(initial.path, 'review-journal', 'transactions')).map((dir) =>
        JSON.parse(readFileSync(join(initial.path, 'review-journal', 'transactions', dir, 'manifest.json'))),
      );
    const plan = plans().find((plan) => plan.origin?.request_id === 'effect-native-1');
    assert.ok(plan);
    assert.equal(plan.request_id, 'effect-native-1');
    assert.equal(plan.origin.expected_context, initial.journal_context_sha256);
    assert.equal(plan.origin.operation, 'configure');
    const count = plans().length;
    await assert.rejects(
      transport.request(request),
      (error) => error instanceof WorkerBusinessError && error.code === 'review_journal_conflict',
    );
    assert.equal(calls, 2);
    assert.equal(plans().length, count);
    await assert.rejects(
      transport.request({ ...request, expected_context: true }),
      (error) => error instanceof WorkerContractError,
    );
    assert.equal(calls, 2);
    const next = await transport.request(
      journalMutationRequest(result, { ...body, settings: { ...body.settings, panel_width_mm: 120 } }),
    );
    assert.equal(next.project.settings.panel_width_mm, 120);
    assert.equal(calls, 3);
    const savedBeforeDraft = readFileSync(join(initial.path, 'project.json'));
    const autosaveBody = journalMutationRequest(next, {
      operation: 'save_settings_draft',
      path: initial.path,
      id: '4df84c69-2a27-4c89-9344-b9340e4b0f48',
      sequence: 1,
      base_sha256: next.settings_base_sha256,
      values: {
        settings: { ...next.project.settings, thickness_mm: next.project.settings.thickness_mm + 1 },
        mechanical: next.project.mechanical,
        raster: next.project.raster,
      },
    });
    const autosaved = await transport.request(autosaveBody);
    assert.equal(autosaved.saved, true);
    const draftPlans = plans().filter((plan) => plan.kind === 'AuxiliaryPublication');
    assert.equal(draftPlans.length, 1);
    assert.equal(draftPlans[0].origin.operation, 'save_settings_draft');
    assert.deepEqual(draftPlans[0].epochs, next.project.review_journal.epochs);
    sequence--;
    assert.deepEqual(await transport.request(autosaveBody), autosaved);
    const secondSave = await transport.request({ ...autosaveBody, sequence: 2 });
    assert.equal(secondSave.sequence, 2);
    const afterAutosave = await transport.request({ operation: 'open_project', path: initial.path });
    assert.equal(afterAutosave.journal_context_sha256, next.journal_context_sha256);
    assert.equal(afterAutosave.settings_drafts[0].sequence, 2);
    assert.deepEqual(readFileSync(join(initial.path, 'project.json')), savedBeforeDraft);
    await transport.request(
      journalMutationRequest(next, {
        operation: 'dismiss_settings_draft',
        path: initial.path,
        id: autosaveBody.id,
      }),
    );
    assert.deepEqual(readFileSync(join(initial.path, 'project.json')), savedBeforeDraft);
    const oldJournal = next.project.review_journal.journal_id;
    const damagedProject = readFileSync(join(initial.path, 'project.json'));
    execFileSync(
      python,
      [
        '-I',
        '-c',
        'from pathlib import Path; import sys; p=sorted((Path(sys.argv[1])/"review-journal"/"events").glob("*.json"))[0]; p.write_text("{")',
        initial.path,
      ],
      { cwd: repository },
    );
    const inspection = await transport.request({ operation: 'inspect_journal_recovery', path: initial.path });
    assert.equal(inspection.recovery.state, 'needed');
    assert.equal(inspection.recovery.can_current, true);
    const repaired = await transport.request({
      operation: 'repair_journal',
      path: initial.path,
      expected_repair_context: inspection.recovery.context_sha256,
      project_copy: 'current',
    });
    assert.equal(repaired.journal_recovery, null);
    assert.notEqual(repaired.project.review_journal.journal_id, oldJournal);
    assert.equal(repaired.project.settings.panel_width_mm, 120);
    assert.equal(repaired.project.journal_recovery.review_status, 'revalidation_required');
    assert.deepEqual(
      readFileSync(join(initial.path, repaired.project.journal_recovery.preserved_directory, 'project.json')),
      damagedProject,
    );
    assert.equal(repaired.project.review_journal.epochs.cutting, next.project.review_journal.epochs.cutting + 1);
    const creationBody = { operation: 'new_project', path: join(base, 'created'), source: join(base, 'source.svg') };
    const created = await transport.request(creationBody);
    const createdBytes = readFileSync(join(created.path, 'project.json'));
    const eventsBefore = readdirSync(join(created.path, 'review-journal', 'events'));
    sequence--; // Explicit repetition of the same native ID after a completed exchange.
    assert.deepEqual(await transport.request(creationBody), created);
    assert.deepEqual(readFileSync(join(created.path, 'project.json')), createdBytes);
    assert.deepEqual(readdirSync(join(created.path, 'review-journal', 'events')), eventsBefore);
    const pendingPath = join(base, 'pending-created');
    execFileSync(
      python,
      [
        '-I',
        '-c',
        [
          'import sys',
          'from oxypanel import worker_commands,review_journal,desktop_worker',
          'def stop(phase):',
          '    if phase=="creation_prepared": raise RuntimeError("Owned interruption")',
          'review_journal._checkpoint=stop',
          'try: worker_commands.run({"operation":"new_project","path":sys.argv[1],"source":sys.argv[2]},"effect-pending-creation",None,desktop_worker.dispatch)',
          'except RuntimeError: pass',
        ].join('\n'),
        pendingPath,
        join(base, 'source.svg'),
      ],
      { cwd: repository },
    );
    const pending = await transport.request({ operation: 'inspect_project_creation', path: pendingPath });
    assert.equal(pending.creation.state, 'prepared');
    assert.equal(pending.creation.can_finish, true);
    const resolved = await transport.request({
      operation: 'resolve_project_creation',
      path: pendingPath,
      expected_creation_context: pending.creation.context_sha256,
      mode: 'finish',
    });
    assert.equal(resolved.path, pendingPath);
    assert.equal(resolved.pending_save, null);
    const motifBody = { operation: 'create_motif_draft', motif: 'preset-rounds' };
    const managed = await transport.request(motifBody);
    assert.ok(managed.path.startsWith(join(base, 'owned-data')));
    sequence--;
    assert.deepEqual(await transport.request(motifBody), managed);
    const sourceBytes = readFileSync(join(managed.path, 'project.json'));
    const variantBody = journalMutationRequest(managed, {
      operation: 'duplicate_project',
      path: managed.path,
      expected_updated_utc: managed.project.updated_utc,
      name: 'Variante Effect',
    });
    const variant = await transport.request(variantBody);
    assert.notEqual(variant.path, managed.path);
    assert.equal(variant.project.name, 'Variante Effect');
    assert.deepEqual(readFileSync(join(managed.path, 'project.json')), sourceBytes);
    assert.equal(variant.project.review_journal.epochs.cutting, managed.project.review_journal.epochs.cutting + 1);
    sequence--;
    assert.deepEqual(await transport.request(variantBody), variant);
    const generated = await transport.request({
      operation: 'create_generated_svg_draft',
      svg: '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="200mm" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>',
      spec: {
        width_mm: 100,
        height_mm: 200,
        thickness_mm: 3,
        bridge_mm: 4,
        hole_mm: 3,
        border_mm: 5,
        tolerance_mm: 0.15,
        process: 'laser',
        material: 'Acier',
        supplier: 'À confirmer',
      },
      prompt: 'Un panneau',
    });
    assert.ok(generated.panels.length);
    assert.equal(generated.project.import_origin.provenance.provider_connected, false);
    const analyzedBatchSource = await transport.request(
      journalMutationRequest(managed, {
        operation: 'analyze',
        path: managed.path,
      }),
    );
    const beforeStudyBytes = readFileSync(join(managed.path, 'project.json'));
    const studyBody = journalMutationRequest(analyzedBatchSource, {
      operation: 'create_variant_study',
      path: managed.path,
      panel: 1,
      solver: 'aster',
      mode: 'run',
      thicknesses: [1, 3],
    });
    const batch = await transport.request(studyBody);
    assert.equal(batch.journal_context_sha256, analyzedBatchSource.journal_context_sha256);
    assert.equal(batch.variant_studies.length, 1);
    assert.equal(batch.variant_studies[0].execution_status, 'created');
    sequence--;
    assert.deepEqual(await transport.request(studyBody), batch);
    const copiedBatch = await transport.request(
      journalMutationRequest(batch, {
        operation: 'duplicate_variant_study',
        path: batch.path,
        study: batch.variant_study_id,
      }),
    );
    assert.notEqual(copiedBatch.variant_study_id, batch.variant_study_id);
    assert.equal(copiedBatch.variant_studies.length, 2);
    assert.deepEqual(readFileSync(join(managed.path, 'project.json')), beforeStudyBytes);
    const creationReceipts = join(base, '.project-creations');
    const receiptName = readdirSync(creationReceipts).find(
      (name) => JSON.parse(readFileSync(join(creationReceipts, name, 'intent.json'))).destination === created.path,
    );
    const brokenReceipt = join(creationReceipts, receiptName);
    unlinkSync(join(brokenReceipt, 'intent.json'));
    const repairOffer = await transport.request({ operation: 'inspect_project_creation_repair', path: brokenReceipt });
    assert.deepEqual(repairOffer.repair.choices, ['published']);
    const recoverBody = {
      operation: 'resolve_project_creation_repair',
      path: brokenReceipt,
      expected_repair_context: repairOffer.repair.context_sha256,
      mode: 'recover',
      project_copy: 'published',
    };
    const recoveredCopy = await transport.request(recoverBody);
    assert.notEqual(recoveredCopy.path, created.path);
    assert.equal(
      recoveredCopy.project.review_journal.epochs.cutting,
      created.project.review_journal.epochs.cutting + 1,
    );
    assert.deepEqual(readFileSync(join(created.path, 'project.json')), createdBytes);
    sequence--;
    assert.deepEqual(await transport.request(recoverBody), recoveredCopy);
  } finally {
    transport?.dispose();
    rmSync(base, { recursive: true, force: true });
  }
});
