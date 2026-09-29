import {test} from 'node:test';
import assert from 'node:assert/strict';
import {PANEL_WIDTH_STORAGE_KEY, PROBE_THEME_STORAGE_KEY, THEME_STORAGE_KEY, cancellationDisplay, navigationKeepsEditing, presentResult, readThemePreference, sceneReadOperation, tabChangeOperations, themeChangeKeepsState} from '../src/shellContract.ts';

test('an invalid theme preference recovers to system', () => {
  assert.equal(readThemePreference(null), 'system');
  assert.equal(readThemePreference(undefined), 'system');
  assert.equal(readThemePreference(''), 'system');
  assert.equal(readThemePreference('clair'), 'system');
  assert.equal(readThemePreference('dark '), 'system');
  assert.equal(readThemePreference('light'), 'light');
  assert.equal(readThemePreference('dark'), 'dark');
  assert.equal(readThemePreference('system'), 'system');
});

test('a theme change keeps the draft and emits no worker operation', () => {
  const draft = {settings: {thickness_mm: 3}, mechanical: {name: 'S355'}};
  const kept = themeChangeKeepsState({draft, unsaved: true, sceneKey: 'projet:1:run-a'});
  assert.deepEqual(kept.operations, []);
  assert.equal(kept.draft, draft);
  assert.equal(kept.unsaved, true);
  assert.equal(kept.sceneKey, 'projet:1:run-a');
  assert.equal(THEME_STORAGE_KEY, 'oxypanel.theme');
  assert.equal(PROBE_THEME_STORAGE_KEY, 'oxypanel.theme.probe');
  assert.equal(PANEL_WIDTH_STORAGE_KEY, 'oxypanel.panels');
});

test('a tab change keeps the editing copy and emits no worker operation', () => {
  const draft = {settings: {panels: 1}};
  const kept = navigationKeepsEditing({draft, unsaved: true});
  assert.equal(kept.draft, draft);
  assert.equal(kept.unsaved, true);
  assert.deepEqual(tabChangeOperations(), []);
});

test('entering the selected scene may read view_3d once', () => {
  const base = {mode: 'geometry', view: '2d', hasData: true, sceneKey: 'p:1:geometry', busy: false, alreadyAttempted: false, hasSceneRun: false};
  assert.equal(sceneReadOperation(base), null);
  assert.equal(sceneReadOperation({...base, view: '3d'}), 'view_3d');
  assert.equal(sceneReadOperation({...base, mode: 'results', view: '2d', hasSceneRun: true}), 'view_3d');
  assert.equal(sceneReadOperation({...base, mode: 'results', view: '2d', hasSceneRun: false}), null);
  assert.equal(sceneReadOperation({...base, mode: 'results', view: '3d', hasSceneRun: false}), 'view_3d');
  assert.equal(sceneReadOperation({...base, mode: 'mechanics', view: '3d'}), null);
  assert.equal(sceneReadOperation({...base, mode: 'variants', view: '3d'}), null);
  assert.equal(sceneReadOperation({...base, view: '3d', busy: true}), null);
  assert.equal(sceneReadOperation({...base, view: '3d', alreadyAttempted: true}), null);
  assert.equal(sceneReadOperation({...base, view: '3d', sceneKey: ''}), null);
  assert.equal(sceneReadOperation({...base, view: '3d', hasData: false}), null);
});

test('a finished calculation stays physically unqualified', () => {
  const presented = presentResult({calculationId: 'calculation-1', revision: 'revision-1', executionStatus: 'completed', numerical: 'Non étudiée · calcul isolé'});
  assert.equal(presented.executionStatus, 'completed');
  assert.equal(presented.qualification, 'Non évaluée');
  assert.equal(cancellationDisplay.required, 'keep-last-valid-view');
  assert.equal(cancellationDisplay.current, 'opens-3d-and-reports-interruption');
  assert.equal(cancellationDisplay.history, 'show-cancelled-attempt');
  assert.equal(cancellationDisplay.relaunch, 'new-execution-id');
  assert.equal(cancellationDisplay.fictitiousDisplacement, false);
});
