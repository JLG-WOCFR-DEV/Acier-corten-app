import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  defaultProjectsPath,
  joinPath,
  loadProjectsFolder,
  newProjectPath,
  projectName,
  saveProjectsFolder,
} from '../src/projectsFolder.ts';

test('new projects get a readable, unique and safe folder name inside the projects folder', () => {
  const now = new Date(2026, 9, 16, 13, 5, 9);
  assert.equal(projectName('/home/u/Téléchargements/baseten-icon.svg', now), 'baseten-icon 2026-10-16 13h05-09');
  assert.equal(projectName('C:\\motifs\\a:b*c?.svg', now), 'a b c 2026-10-16 13h05-09');
  assert.equal(projectName('/tmp/..svg', now), 'Motif 2026-10-16 13h05-09');
  assert.equal(
    newProjectPath('/home/u/Documents/Acier Corten/', '/x/logo.png', now),
    '/home/u/Documents/Acier Corten/logo 2026-10-16 13h05-09',
  );
  assert.equal(joinPath('C:\\Users\\u\\Documents', 'Acier Corten'), 'C:\\Users\\u\\Documents\\Acier Corten');
});

test('project folder preferences survive storage failure and default to Documents', () => {
  const values = new Map();
  const storage = { getItem: (key) => values.get(key) ?? null, setItem: (key, value) => values.set(key, value) };
  assert.equal(loadProjectsFolder(storage), '');
  saveProjectsFolder(storage, '/chosen');
  assert.equal(loadProjectsFolder(storage), '/chosen');
  saveProjectsFolder(storage, '');
  assert.equal(loadProjectsFolder(storage), '');
  const unavailable = {
    getItem() {
      throw Error('denied');
    },
    setItem() {
      throw Error('denied');
    },
  };
  assert.equal(loadProjectsFolder(unavailable), '');
  assert.doesNotThrow(() => saveProjectsFolder(unavailable, '/session-only'));
  assert.equal(defaultProjectsPath('/home/u/Documents/'), '/home/u/Documents/Acier Corten');
});
