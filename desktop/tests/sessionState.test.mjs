import {test} from 'node:test';
import assert from 'node:assert/strict';
import {UNSAVED_MESSAGE, WEBGL_LOST, WEBGL_UNAVAILABLE, acceptSceneResponse, configurationReady, displayedScene, explicitSaveBlock, geometryViewMessage, resultContext, studiesForPanel} from '../src/sessionState.ts';

test('an unsaved form blocks analysis and calculation without sending the draft', () => {
  assert.equal(explicitSaveBlock(true), UNSAVED_MESSAGE);
  assert.equal(explicitSaveBlock(false), null);
  assert.equal(configurationReady(false, true, true, 1), false);
  assert.equal(configurationReady(true, false, true, 1), false);
  assert.equal(configurationReady(false, false, false, 1), false);
  assert.equal(configurationReady(false, false, true, 0), false);
  assert.equal(configurationReady(false, false, true, 1), true);
});

test('a batch from another panel is not shown under the selected panel', () => {
  const studies = [{id: 'lot-1', panel: 1}, {id: 'lot-2', panel: 2}];
  assert.deepEqual(studiesForPanel(studies, 2).map(study => study.id), ['lot-2']);
  assert.deepEqual(studiesForPanel(studies, 3), []);
});

test('a late 3D answer is kept only for the request still on screen', () => {
  const scene = {key: 'projet:1:geometry', data: {kind: 'solid'}};
  assert.equal(displayedScene(scene, 'projet:1:geometry'), scene);
  assert.equal(displayedScene(scene, 'projet:2:geometry'), null);
  assert.equal(acceptSceneResponse('ancien', 'ancien'), true);
  assert.equal(acceptSceneResponse('ancien', 'nouveau'), false);
});

test('labels follow the calculated context, including unsaved settings', () => {
  assert.deepEqual(resultContext(true, false), {long: 'Configuration courante', short: 'courant'});
  assert.deepEqual(resultContext(true, true), {long: 'Ancienne configuration', short: 'ancien'});
  assert.deepEqual(resultContext(false, false), {long: 'Ancienne configuration', short: 'ancien'});
});

test('missing geometry and WebGL explain the fallback instead of waiting', () => {
  assert.equal(geometryViewMessage(false), 'Analysez le motif pour afficher la tôle en 3D.');
  assert.equal(geometryViewMessage(true), null);
  assert.match(WEBGL_UNAVAILABLE, /WebGL 2/);
  assert.match(WEBGL_LOST, /vue 2D/);
});
