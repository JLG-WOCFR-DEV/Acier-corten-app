import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';
import { snapshot, points } from './modelFixture.mjs';

// Recette 2.4 (D3): the summary of a one-click repair appeared under an unrelated "Ajouter un pont" form.
test('a one-click repair shows its own summary in place of the correction tool form', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.finding-repair-summary-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/views/GeometryView.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'geometry.mjs' } },
      },
    });
    const { GeometryParameters } = await import(directory + '/geometry.mjs');
    const data = snapshot();
    const empty = { metrics: { metal_components: 1 }, findings: [] };
    const repair = {
      id: 'proposal-1',
      operation: 'thicken',
      added_metal_mm2: 12,
      removed_metal_mm2: 0,
      before: { metrics: { metal_components: 1 }, findings: [{ code: 'CUTOUT_NECK' }] },
      after: empty,
      finding_repair: {
        code: 'CUTOUT_NECK',
        chosen: 'Élargissement du col',
        lifted: true,
        notice: 'Flèche non recalculée.',
      },
    };
    const render = (proposal) =>
      renderToStaticMarkup(
        React.createElement(GeometryParameters, {
          stage: 'cutting',
          settings: data.project.settings,
          edit() {},
          proportions: null,
          restoreProportions() {},
          data,
          config: data.project,
          busy: false,
          native: true,
          unsaved: false,
          exportState: { tone: 'warning', title: 'À examiner', next: '' },
          panel: 1,
          correctionsOpen: true,
          setCorrectionsOpen() {},
          correction: 'bridge',
          setCorrection() {},
          setProposal() {},
          setLivePreview() {},
          points,
          setPoints() {},
          contourTolerance: 0.01,
          setContourTolerance() {},
          usable: true,
          previewCorrection: async () => {},
          proposal,
          livePreview: null,
          setFinding() {},
          showDifferences: true,
          setShowDifferences() {},
          showProposal: true,
          setShowProposal() {},
          proposalCurrent: true,
          perform: async () => undefined,
          importBlocked: false,
        }),
      );
    const tool = render(null);
    assert.match(tool, /Ajouter un pont/);
    assert.match(tool, /Largeur du pont/);
    const html = render(repair);
    assert.match(html, /Correction du constat · /);
    assert.match(html, /Élargissement du col · constat levé/);
    assert.match(html, /Appliquer et réanalyser/);
    assert.match(html, /Abandonner la proposition/);
    for (const unrelated of [/Ajouter un pont/, /Largeur du pont/, /Arrivée X/, /Prévisualiser la proposition/])
      assert.doesNotMatch(html, unrelated);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
