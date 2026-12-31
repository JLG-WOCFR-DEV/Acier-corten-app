import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {Effect} from 'effect';
import {validateCatalog} from '../src/motifCatalog.ts';
import {createProjectDrawingReader} from '../src/services/projectDrawings.ts';
import {TRANSIENT_READS} from '../src/services/transientReads.ts';
import {decodeWorkerPayload} from '../src/services/workerContracts.ts';
import {LIBRARY_FILTERS_KEY, activeFilters, filterMotifs, filterProjects, inSection, initialLibraryQuery, projectMotif, projectTraits, readLibraryFilters, saveLibraryFilters, libraryImport, libraryOpenRequest, libraryUse, motifDraftRequest, reopenDraftRequest} from '../src/motifLibraryQuery.ts';

const catalog = validateCatalog(JSON.parse(readFileSync(new URL('../../src/oxypanel/data/motifs/catalog.json', import.meta.url))));
const titles = (rows) => rows.map(row => row.title);
const query = (patch) => ({...initialLibraryQuery(), ...patch});

test('the atelier collection is the default and technical examples stay out of it', () => {
  const initial = initialLibraryQuery();
  assert.deepEqual(initial, {collection: 'atelier', family: 'all', panels: 'all', density: 'all', usage: 'all', name: ''});
  const rows = filterMotifs(catalog.entries, initial);
  assert.ok(titles(rows).includes('Ramures'));
  assert.equal(rows.every(row => row.category === 'decorative' && row.collection === 'atelier'), true);
  assert.equal(titles(rows).includes('Plein'), false);
  assert.equal(titles(rows).some(title => /best-?seller/i.test(title)), false);
});

test('family then name search narrows the atelier, and reset restores it', () => {
  const vegetal = filterMotifs(catalog.entries, query({family: 'botanical'}));
  assert.ok(titles(vegetal).includes('Ramures'));
  assert.equal(titles(vegetal).includes('Chevrons'), false);
  const named = filterMotifs(catalog.entries, query({family: 'botanical', name: 'ramures'}));
  assert.deepEqual(titles(named), ['Ramures', 'Ramures denses']);
  assert.deepEqual(titles(filterMotifs(catalog.entries, query({family: 'botanical', name: 'chevrons'}))), []);
  assert.ok(titles(filterMotifs(catalog.entries, initialLibraryQuery())).includes('Ramures'));
});

test('panel count finds a triptych and an empty count can be cleared', () => {
  const triptychs = filterMotifs(catalog.entries, query({family: 'triptych'}));
  assert.ok(triptychs.length >= 1);
  assert.equal(triptychs.every(row => row.panels === 3 && row.family === 'triptych'), true);
  assert.ok(titles(triptychs).includes('Canopée'));
  assert.deepEqual(filterMotifs(catalog.entries, query({panels: 2})), []);
  assert.equal(filterMotifs(catalog.entries, query({panels: 3, name: 'horizon'})).every(row => row.panels === 3), true);
});

test('using a motif is a copy without a file dialog, and import stays separate', () => {
  const use = libraryUse(true);
  assert.equal(use.label, 'Utiliser ce motif');
  assert.equal(use.operation, 'create_motif_draft');
  assert.equal(use.opensFileDialog, false);
  assert.equal(libraryUse(false).operation, 'preview');
  assert.equal(libraryUse(false).opensFileDialog, false);
  assert.equal(libraryImport.label, 'Importer mon fichier…');
  assert.equal(libraryImport.opensFileDialog, true);
  assert.notEqual(libraryImport.operation, use.operation);
  const draft = motifDraftRequest('atelier-ramures', {thickness_mm: 3, density_kg_m3: 7850});
  assert.deepEqual(Object.keys(draft), ['operation', 'motif', 'options']);
  assert.equal(draft.operation, 'create_motif_draft');
  assert.equal(draft.motif, 'atelier-ramures');
  assert.equal('source' in draft, false);
  const reopen = reopenDraftRequest('/tmp/ramures');
  assert.equal(reopen.operation, 'open_project');
  assert.equal(libraryOpenRequest().operation, 'list_drafts');
  for (const operation of [draft.operation, reopen.operation, libraryOpenRequest().operation]) {
    assert.equal(['calculate', 'analyze', 'configure', 'view_3d'].includes(operation), false);
  }
});

test('dimensions stay available and open area is shown only from reference data', () => {
  const ramures = catalog.entries.find(row => row.title === 'Ramures');
  assert.ok(ramures.panelWidthMm > 0 && ramures.panelHeightMm > 0);
  assert.equal(typeof ramures.reference.openAreaPercent, 'number');
  const bare = catalog.entries.find(row => !row.reference);
  assert.ok(bare);
  assert.ok(bare.panelWidthMm > 0 && bare.panelHeightMm > 0);
  assert.equal(bare.reference, undefined);
});

test('the library also lists the projects folder where imports are saved', async () => {
  // Recette of 17 December 2026 (D22): an imported project was missing from "Vos projets".
  assert.deepEqual(libraryOpenRequest('/home/a/Documents/Acier Corten'), {operation: 'list_drafts', folders: ['/home/a/Documents/Acier Corten']});
  assert.deepEqual(libraryOpenRequest(null), {operation: 'list_drafts'});
  for (const request of [libraryOpenRequest('/home/a/Documents/Acier Corten'), libraryOpenRequest()])
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
});

test('a bamboo is found by word, title first, and a technical case stays in its own section', () => {
  const found = titles(filterMotifs(catalog.entries, query({name: 'BAMBOU'})));
  assert.deepEqual(found.slice(0, 2), ['Bambou', 'Bambou serré']);
  assert.ok(found.includes('Piquet bambou'));
  // Several words, in any order, reach the description and the family.
  assert.deepEqual(titles(filterMotifs(catalog.entries, query({name: 'vegetal  élancées'}))), ['Ramures']);
  assert.ok(titles(filterMotifs(catalog.entries, query({collection: 'technical', name: 'pont'}))).includes('Pont mince'));
  assert.deepEqual(filterMotifs(catalog.entries, query({name: 'pont mince'})), []);
});

test('open area and usage come from the reference; without one they are unknown', () => {
  const area = (rows) => rows.map((row) => row.reference?.openAreaPercent);
  const atelier = filterMotifs(catalog.entries, initialLibraryQuery());
  const by = (patch) => filterMotifs(catalog.entries, query(patch));
  assert.ok(area(by({density: 'closed'})).every((value) => value < 25));
  assert.ok(area(by({density: 'medium'})).every((value) => value >= 25 && value <= 45));
  assert.ok(area(by({density: 'open'})).every((value) => value > 45));
  assert.equal(by({density: 'closed'}).length + by({density: 'medium'}).length + by({density: 'open'}).length, atelier.length);
  assert.equal(by({usage: 'screen'}).length + by({usage: 'openwork'}).length, atelier.length);
  assert.ok(titles(by({usage: 'screen'})).includes('Bambou serré') && titles(by({usage: 'openwork'})).includes('Bambou'));
  assert.deepEqual(titles(by({usage: 'planted'})), ['Piquet fentes', 'Piquet bambou', 'Piquet graminées']);
  assert.deepEqual(by({usage: 'unknown'}), []);
  const old = by({collection: 'examples', density: 'unknown', usage: 'unknown'});
  assert.ok(old.length > 0 && old.every((row) => !row.reference));
});

const project = (name, summary) => ({path: '/' + name, name, state: 'ready', summary: {source_name: 'photo.jpg', source_sha256: 'a'.repeat(64), origin_name: null, revision: null, dirty: true, catalog_id: null, open_area_percent: null, settings: {panels: 1}, raster: {}, material: {}, support: '', loads: {}, ...summary}});

test('projects are searched like motifs, and an import keeps its unknowns', () => {
  const bamboo = catalog.entries.find((row) => row.id === 'atelier-bambou-dense');
  const copy = project('Terrasse', {catalog_id: bamboo.id, source_sha256: bamboo.sourceSha256, open_area_percent: 40.2, settings: {panels: 2}});
  const imported = project('Jardin', {source_name: 'bambou-photo.jpg'});
  const redrawn = project('Retouche', {catalog_id: bamboo.id, source_sha256: 'b'.repeat(64)});
  const broken = {path: '/x', name: 'Copie interrompue', state: 'incomplete', error: 'Projet incomplet'};
  const rows = [copy, imported, redrawn, broken];
  const by = (patch) => filterProjects(rows, catalog.entries, query({collection: 'projects', ...patch})).map((row) => row.name);
  assert.deepEqual(by({}), ['Terrasse', 'Jardin', 'Retouche', 'Copie interrompue']);
  assert.deepEqual(by({name: 'bambou'}), ['Terrasse', 'Jardin']);
  assert.deepEqual(by({name: 'interrompue'}), ['Copie interrompue']);
  assert.deepEqual(by({family: 'botanical'}), ['Terrasse']);
  assert.deepEqual(by({family: 'unknown', panels: 1}), ['Jardin', 'Retouche']);
  assert.deepEqual(by({usage: 'screen', density: 'medium', panels: 2}), ['Terrasse']);
  assert.deepEqual(by({density: 'unknown'}), ['Jardin', 'Retouche', 'Copie interrompue']);
  assert.equal(projectMotif(copy, catalog.entries), bamboo);
  // The drawing is no longer the motif's: its family is not guessed from where it came.
  assert.equal(projectMotif(redrawn, catalog.entries), null);
  assert.deepEqual(projectTraits(broken, catalog.entries), {title: 'Copie interrompue', words: '', family: null, panels: null, openArea: null, planted: false});
});

test('the last filters are remembered without the search text, and damage falls back to all', () => {
  const chosen = query({collection: 'technical', family: 'botanical', panels: 3, density: 'open', usage: 'planted', name: 'feuille'});
  assert.deepEqual(readLibraryFilters(saveLibraryFilters(chosen)), {...chosen, name: ''});
  assert.equal(activeFilters(chosen), 4);
  assert.match(LIBRARY_FILTERS_KEY, /^oxypanel\./);
  for (const stored of [null, '', '{', 'null', '3', '[]', '{"collection":"other","panels":"2","family":7,"density":"x"}'])
    assert.deepEqual(readLibraryFilters(stored), initialLibraryQuery(), String(stored));
  // The families of one section do not hide another; the search goes on.
  assert.deepEqual(inSection(chosen, 'atelier'), {...chosen, collection: 'atelier', family: 'all'});
  assert.equal(inSection(chosen, 'technical'), chosen);
});

test('project drawings are read one at a time, and a failure does not stop the others', async () => {
  const calls = [], received = [];
  let cancelled = 0;
  const reader = createProjectDrawingReader({
    request: (payload) => new Promise((resolve, reject) => calls.push({payload, resolve, reject})),
    cancel: async () => { cancelled++; },
    listen: async () => () => undefined,
  }, (path, value) => received.push([path, value]));
  const settle = () => new Promise((resolve) => setImmediate(resolve));
  for (const path of ['/a', '/b', '/b', '/c', '/d']) reader.request(path);
  assert.deepEqual(calls.map(({payload}) => payload), [{operation: 'project_drawing', path: '/a'}]);
  calls[0].resolve({panels: ['<svg/>']});
  await settle();
  calls[1].reject(new Error('illisible'));
  await settle();
  assert.deepEqual(calls.map(({payload}) => payload.path), ['/a', '/b', '/c']);
  assert.deepEqual(received, [['/a', {panels: ['<svg/>']}], ['/b', null]]);
  reader.dispose();
  calls[2].resolve({panels: []});
  await settle();
  assert.equal(calls.length, 3);
  assert.equal(received.length, 2);
  assert.equal(cancelled, 1);
  assert.ok(TRANSIENT_READS.has('project_drawing'));
});
