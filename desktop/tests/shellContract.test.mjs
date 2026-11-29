import {test} from 'node:test';
import assert from 'node:assert/strict';
import {PANEL_WIDTH_STORAGE_KEY, PROBE_THEME_STORAGE_KEY, THEME_STORAGE_KEY, cancellationDisplay, loadThemePreference, navigationKeepsEditing, presentResult, readThemePreference, repairedThemeWrite, resolveTheme, saveThemePreference, sceneReadOperation, tabChangeOperations, themeChangeKeepsState, themeTracksSystem} from '../src/shellContract.ts';

function memoryStorage(initial = {}) {
  const data = {...initial};
  return {
    getItem(key) { return Object.prototype.hasOwnProperty.call(data, key) ? data[key] : null; },
    setItem(key, value) { data[key] = String(value); },
    dump() { return {...data}; },
  };
}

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

test('theme storage writes only the display preference and survives a storage error', () => {
  assert.equal(loadThemePreference(null), 'system');
  assert.equal(loadThemePreference(memoryStorage()), 'system');
  assert.equal(loadThemePreference(memoryStorage({[THEME_STORAGE_KEY]: 'dark'})), 'dark');
  assert.equal(loadThemePreference(memoryStorage({[THEME_STORAGE_KEY]: 'clair'})), 'system');

  const storage = memoryStorage({[PANEL_WIDTH_STORAGE_KEY]: '{"parameters":280}', notes: 'keep'});
  assert.equal(saveThemePreference(storage, 'light'), true);
  assert.deepEqual(storage.dump(), {[PANEL_WIDTH_STORAGE_KEY]: '{"parameters":280}', notes: 'keep', [THEME_STORAGE_KEY]: 'light'});
  assert.equal(Object.hasOwn(storage.dump(), 'project.json'), false);

  const absent = memoryStorage();
  assert.equal(repairedThemeWrite(absent), 'unchanged');
  assert.equal(Object.hasOwn(absent.dump(), THEME_STORAGE_KEY), false);
  const invalid = memoryStorage({[THEME_STORAGE_KEY]: 'dark '});
  assert.equal(repairedThemeWrite(invalid), 'repaired');
  assert.equal(invalid.getItem(THEME_STORAGE_KEY), 'system');
  const valid = memoryStorage({[THEME_STORAGE_KEY]: 'dark'});
  assert.equal(repairedThemeWrite(valid), 'unchanged');
  assert.equal(valid.getItem(THEME_STORAGE_KEY), 'dark');

  const broken = {
    getItem() { throw new Error('storage blocked'); },
    setItem() { throw new Error('storage blocked'); },
  };
  assert.equal(loadThemePreference(broken), 'system');
  assert.equal(saveThemePreference(broken, 'dark'), false);
  assert.equal(repairedThemeWrite(broken), 'unavailable');
  assert.equal(saveThemePreference(null, 'dark'), false);

  assert.equal(resolveTheme('system', true), 'dark');
  assert.equal(resolveTheme('system', false), 'light');
  assert.equal(resolveTheme('light', true), 'light');
  assert.equal(resolveTheme('dark', false), 'dark');
  assert.equal(themeTracksSystem('system'), true);
  assert.equal(themeTracksSystem('light'), false);
  assert.equal(themeTracksSystem('dark'), false);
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
  assert.equal(sceneReadOperation({...base, mode: 'results', view: 'modal', hasSceneRun: true}), null);
  // The dimensioned sheet draws from the same geometry scene as the 3D view.
  assert.equal(sceneReadOperation({...base, view: 'sheet'}), 'view_3d');
  assert.equal(sceneReadOperation({...base, mode: 'results', view: '2d', hasSceneRun: true}), 'view_3d');
  assert.equal(sceneReadOperation({...base, mode: 'results', view: '2d', hasSceneRun: false}), null);
  assert.equal(sceneReadOperation({...base, mode: 'results', view: '3d', hasSceneRun: false}), 'view_3d');
  assert.equal(sceneReadOperation({...base, mode: 'mechanics', view: '3d'}), null);
  assert.equal(sceneReadOperation({...base, mode: 'variants', view: '3d'}), null);
  assert.equal(sceneReadOperation({...base, view: '3d', busy: true}), null);
  assert.equal(sceneReadOperation({...base, view: '3d', alreadyAttempted: true}), null);
  assert.equal(sceneReadOperation({...base, view: '3d', sceneKey: ''}), null);
  assert.equal(sceneReadOperation({...base, view: '3d', hasData: false}), null);
  assert.equal(sceneReadOperation({...base, mode: 'results', view: '3d', hasSceneRun: true, stressMap: false}), null);
  assert.equal(sceneReadOperation({...base, mode: 'results', view: '2d', hasSceneRun: true, stressMap: false}), null);
  assert.equal(sceneReadOperation({...base, view: '3d', hasSceneRun: false, stressMap: false}), 'view_3d');
});

test('a finished calculation stays physically unqualified', () => {
  const presented = presentResult({calculationId: 'calculation-1', revision: 'revision-1', executionStatus: 'completed', numerical: 'Non étudiée · calcul isolé'});
  assert.equal(presented.executionStatus, 'completed');
  assert.equal(presented.qualification, 'Non évaluée');
  assert.equal(cancellationDisplay.required, 'keep-last-valid-view');
  assert.equal(cancellationDisplay.current, 'keep-last-valid-view');
  assert.equal(cancellationDisplay.history, 'show-cancelled-attempt');
  assert.equal(cancellationDisplay.relaunch, 'new-execution-id');
  assert.equal(cancellationDisplay.fictitiousDisplacement, false);
});
