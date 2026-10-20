import assert from 'node:assert/strict';
import test from 'node:test';
import {isShortWindow, saveStatusLabel, shellPrimary, toolEntries} from '../src/shellFrame.ts';
import {navigationKeepsEditing} from '../src/shellContract.ts';

const preview = {native: false, busy: false, hasProject: true, unsaved: false, usable: true, solverAvailable: true};

test('the header names the save state and a disabled preview action keeps its reason', () => {
  assert.equal(saveStatusLabel(false, false), 'Aucun projet ouvert');
  assert.equal(saveStatusLabel(true, false), 'Enregistré');
  assert.equal(saveStatusLabel(true, true), 'Modifications non enregistrées');
  const saved = shellPrimary({...preview, mode: 'geometry'});
  assert.equal(saved.label, 'Analyser la géométrie');
  assert.equal(saved.enabled, false);
  assert.equal(saved.reason, 'Aperçu en lecture seule.');
  const dirty = shellPrimary({...preview, mode: 'results', unsaved: true});
  assert.equal(dirty.id, 'save-config');
  assert.equal(dirty.label, 'Enregistrer');
  const variants = shellPrimary({...preview, mode: 'variants', native: true});
  assert.equal(variants.enabled, false);
  assert.match(variants.reason, /vue/);
});

test('navigation keeps the editing copy and a short window is only a height decision', () => {
  const draft = {settings: {thickness_mm: 7.5}};
  const kept = navigationKeepsEditing({draft, unsaved: true});
  assert.equal(kept.draft.settings.thickness_mm, 7.5);
  assert.equal(kept.unsaved, true);
  assert.equal(isShortWindow(560), true);
  assert.equal(isShortWindow(600), true);
  assert.equal(isShortWindow(768), true);
  assert.equal(isShortWindow(799), true);
  assert.equal(isShortWindow(800), false);
  assert.equal(isShortWindow(940), false);
});

test('Outils groups capabilities and journals, and a blocked action carries a reason', () => {
  const entries = toolEntries({native: false, busy: false, hasProject: true, usable: false});
  assert.deepEqual(entries.filter(entry => entry.group === 'diagnostic').map(entry => entry.id), ['machine-capabilities', 'debug-log']);
  const open = entries.find(entry => entry.id === 'open-project');
  assert.equal(open.enabled, false);
  assert.equal(open.reason, 'Aperçu en lecture seule.');
  const journal = entries.find(entry => entry.id === 'debug-log');
  assert.equal(journal.enabled, true);
  assert.equal(journal.reason, '');
});

test('Site et pose opens on any open project, even in the read-only preview', () => {
  const site = toolEntries({native: false, busy: false, hasProject: true, usable: false}).find(entry => entry.id === 'site-mounting');
  assert.deepEqual([site.label, site.enabled, site.reason], ['Site et pose', true, '']);
  const closed = toolEntries({native: true, busy: false, hasProject: false, usable: false}).find(entry => entry.id === 'site-mounting');
  assert.deepEqual([closed.enabled, closed.reason], [false, 'Ouvrez un projet.']);
});
