import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const repository = fileURLToPath(new URL('../../', import.meta.url));
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  adoptProject,
  currentProjectContext,
  editProjectConfig,
  emptyProjectSession,
  projectContext,
  refreshProjectMetadata,
} from '../src/projectSession.ts';
const snapshot = (path, thickness = 3) => ({ path, project: { settings: { thickness_mm: thickness } }, runs: [] });
test('a project creates an independent editable copy', () => {
  const value = snapshot('A');
  const state = adoptProject(emptyProjectSession(), value);
  state.config.settings.thickness_mm = 9;
  assert.equal(value.project.settings.thickness_mm, 3);
  assert.equal(state.unsaved, false);
});
test('a late response for A cannot replace the selected B', () => {
  const a = adoptProject(emptyProjectSession(), snapshot('A'));
  const captured = projectContext(a);
  const b = adoptProject(a, snapshot('B'));
  assert.equal(adoptProject(b, snapshot('A'), captured), b);
  assert.equal(currentProjectContext(b, captured), false);
});
test('edits made during saving survive the new recorded snapshot and stay unsaved', () => {
  const state = adoptProject(emptyProjectSession(), snapshot('A'));
  const context = projectContext(state);
  const edited = editProjectConfig(state, { settings: { thickness_mm: 7 } });
  const after = adoptProject(edited, snapshot('A', 4), context);
  assert.equal(after.data.project.settings.thickness_mm, 4);
  assert.equal(after.config.settings.thickness_mm, 7);
  assert.equal(after.unsaved, true);
});
test('a new project loading cannot discard edits made in the current copy', () => {
  const a = adoptProject(emptyProjectSession(), snapshot('A'));
  const captured = projectContext(a);
  const edited = editProjectConfig(a, { settings: { thickness_mm: 7 } });
  assert.equal(adoptProject(edited, snapshot('B'), captured), edited);
});
test('explicit saving without a later edit adopts the saved configuration', () => {
  const a = adoptProject(emptyProjectSession(), snapshot('A'));
  const edited = { ...editProjectConfig(a, { settings: { thickness_mm: 7 } }), unsaved: true };
  const result = adoptProject(edited, snapshot('A', 7), projectContext(edited));
  assert.equal(result.unsaved, false);
  assert.equal(result.config.settings.thickness_mm, 7);
});

test('a sidecar snapshot refreshes recorded metadata and preserves an already unsaved copy', () => {
  const state = adoptProject(emptyProjectSession(), snapshot('A'));
  const edited = { ...editProjectConfig(state, { ...state.config, settings: { thickness_mm: 7 } }), unsaved: true };
  const response = snapshot('A');
  response.project.updated_utc = 'new';
  response.project.review_journal = { epochs: { cutting: 2, dossier: 3 } };
  const after = refreshProjectMetadata(edited, response, projectContext(edited));
  assert.equal(after.data, response);
  assert.equal(after.config.settings.thickness_mm, 7);
  assert.equal(after.unsaved, true);
  assert.equal(after.config.updated_utc, 'new');
  assert.deepEqual(after.config.review_journal, response.project.review_journal);
  after.config.review_journal.epochs.dossier = 9;
  assert.equal(response.project.review_journal.epochs.dossier, 3);
});

test('a sidecar refresh cannot rebase a local edit onto changed physical data or a different project', () => {
  const state = adoptProject(emptyProjectSession(), snapshot('A'));
  const context = projectContext(state);
  const edited = { ...editProjectConfig(state, { settings: { thickness_mm: 7 } }), unsaved: true };
  assert.equal(refreshProjectMetadata(edited, snapshot('A', 4), context), edited);
  assert.equal(refreshProjectMetadata(edited, snapshot('B'), context), edited);
  const switched = adoptProject(state, snapshot('B'));
  assert.equal(refreshProjectMetadata(switched, snapshot('A'), context), switched);
});

test('a sidecar refresh preserves edits made during the request and adopts the saved copy when none exists', () => {
  const state = adoptProject(emptyProjectSession(), snapshot('A'));
  const context = projectContext(state);
  const during = editProjectConfig(state, { settings: { thickness_mm: 8 } });
  assert.equal(refreshProjectMetadata(during, snapshot('A'), context).config.settings.thickness_mm, 8);
  const response = snapshot('A');
  const fresh = refreshProjectMetadata(state, response, context);
  assert.equal(fresh.unsaved, false);
  assert.notEqual(fresh.config, response.project);
});

test('a native mutation carries the context of its loaded project without changing domain settings', async () => {
  const { journalMutationRequest, journalMutationOperations } = await import('../src/projectSession.ts');
  const data = { path: '/project', journal_context_sha256: 'a'.repeat(64) };
  const input = { operation: 'configure', path: '/project', settings: { panel_width_mm: 100 } };
  const prepared = journalMutationRequest(data, input);
  assert.deepEqual(prepared, { ...input, expected_context: data.journal_context_sha256 });
  assert.equal(prepared.settings, input.settings);
  assert.equal(input.expected_context, undefined);
  for (const payload of [
    { ...input, path: '/other' },
    { ...input, operation: 'open_project' },
    { ...input, operation: 'recover_project' },
    { ...input, expected_context: 'b'.repeat(64) },
  ])
    assert.equal(journalMutationRequest(data, payload), payload);
  assert.equal(journalMutationRequest(null, input), input);
  assert.equal(journalMutationRequest({ path: '/project' }, input), input);
  const python = process.env.ACIER_CORTEN_BASE_PYTHON || repository + '.venv/bin/python';
  const native = JSON.parse(
    execFileSync(python, [
      '-I',
      '-c',
      'import json; from oxypanel.worker_execution import MUTATIONS; print(json.dumps(sorted(MUTATIONS)))',
    ]).toString(),
  );
  assert.deepEqual([...journalMutationOperations].sort(), native);
});
