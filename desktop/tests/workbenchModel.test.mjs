import './sourceLoader.mjs';
const { test } = await import('node:test');
import assert from 'node:assert/strict';
const { workbenchModel } = await import('../src/shell/workbenchModel.ts');
import { modelInput, points } from './modelFixture.mjs';
const model = (overrides) => workbenchModel(modelInput(overrides));
test('empty and stale projects cannot supply calculation or export data', () => {
  const empty = model({ data: null, config: null });
  assert.equal(empty.selected, undefined);
  assert.equal(empty.usable, false);
  assert.equal(empty.platesConfig, null);
  for (const changes of [{ unsaved: true }, { unconfirmedProject: true }]) {
    assert.equal(model(changes).usable, false);
    assert.equal(model(changes).exportState.canExport, false);
  }
});
test('a correction is displayed only for matching panel, parameters and geometry mode', () => {
  const proposal = {
    panel: 1,
    operation: 'bridge',
    parameters: { start: [10, 20], end: [30, 40], width_mm: 8 },
    after: { findings: [] },
    preview_svg: '<svg id="proposal" />',
  };
  assert.equal(model({ proposal, showProposal: true }).selected.preview_svg, proposal.preview_svg);
  for (const overrides of [{ panel: 2 }, { mode: 'results' }, { points: { ...points, width: 9 } }]) {
    const value = model({ proposal, showProposal: true, ...overrides });
    assert.equal(value.selected, value.original);
  }
  const livePreview = { after: { findings: [] }, preview_svg: '<svg id="live" />' };
  const value = model({ proposal, livePreview, showProposal: true });
  assert.equal(value.selected.preview_svg, livePreview.preview_svg);
  assert.equal(value.differences, livePreview);
  assert.equal(value.exportState.canExport, false);
});
test('a finding selection waits on its own panel and expires on revision, report replacement or preview', () => {
  const input = modelInput();
  const finding = { code: 'THIN_METAL' };
  input.data.panels[0].findings = [finding];
  const context = JSON.stringify([input.data.path, input.data.project.active_revision, 1]);
  const findingSelections = { [context]: finding };
  assert.equal(workbenchModel({ ...input, findingSelections }).finding, finding);
  for (const overrides of [
    { panel: 2 },
    { findingSelections: { [context]: { ...finding } } },
    { livePreview: { preview_svg: '<svg/>', after: { findings: [] } } },
  ])
    assert.equal(workbenchModel({ ...input, findingSelections, ...overrides }).finding, null);
  // Back on the panel, the same selection is still there.
  assert.equal(workbenchModel({ ...input, findingSelections, panel: 1 }).finding, finding);
  input.data.project.active_revision = 'new-revision';
  assert.equal(workbenchModel({ ...input, findingSelections }).finding, null);
});
test('results choose a valid map over a cancelled latest attempt and stay panel specific', () => {
  const data = modelInput().data;
  const done = { id: 'done', panel: 1, execution_status: 'completed', results: { marker: 'result' } };
  data.runs = [
    { id: 'cancelled', panel: 1, execution_status: 'cancelled' },
    done,
    { id: 'other', panel: 2, execution_status: 'completed', results: {} },
  ];
  const value = model({ data, mode: 'results' });
  assert.equal(value.latest, done);
  assert.equal(value.sceneRun, done);
  assert.equal(value.newestStatus, 'cancelled');
  assert.deepEqual(
    value.panelRuns.map((row) => row.id),
    ['cancelled', 'done'],
  );
  const cancelled = model({ data, mode: 'results', runChoice: 'cancelled' });
  assert.equal(cancelled.unfinished, true);
  assert.equal(cancelled.results, null);
  assert.equal(model({ data, mode: 'geometry' }).sceneRun, null);
});

test('the preview of a running search stays on its own panel', () => {
  const livePreview = {
    purpose: 'screening_not_verified',
    panel: 1,
    after: { findings: [] },
    preview_svg: '<svg id="search" />',
  };
  const own = model({ livePreview, panel: 1 });
  assert.equal(own.selected.preview_svg, livePreview.preview_svg);
  assert.equal(own.differences, livePreview);
  const other = model({ livePreview: { ...livePreview, panel: 2 }, panel: 1 });
  assert.notEqual(other.selected?.preview_svg, livePreview.preview_svg);
  assert.equal(other.differences, null);
});
