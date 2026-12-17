import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {Effect} from 'effect';
import {validateCatalog} from '../src/motifCatalog.ts';
import {decodeWorkerPayload} from '../src/services/workerContracts.ts';
import {filterMotifs, initialLibraryQuery, libraryImport, libraryOpenRequest, libraryUse, motifDraftRequest, reopenDraftRequest} from '../src/motifLibraryQuery.ts';

const catalog = validateCatalog(JSON.parse(readFileSync(new URL('../../src/oxypanel/data/motifs/catalog.json', import.meta.url))));
const titles = (rows) => rows.map(row => row.title);
const query = (patch) => ({...initialLibraryQuery(), ...patch});

test('the atelier collection is the default and technical examples stay out of it', () => {
  const initial = initialLibraryQuery();
  assert.deepEqual(initial, {collection: 'atelier', family: 'all', panels: 'all', name: ''});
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
