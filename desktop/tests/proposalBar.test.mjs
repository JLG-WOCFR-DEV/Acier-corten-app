import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';
import { snapshot } from './modelFixture.mjs';

// Roadmap D2: with one pane at a time, the decision cannot live in the pane that may be closed.
test('a proposal keeps Appliquer and Abandonner above the panes, an unverified search does not offer them', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.proposal-bar-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/shell/ProposalBar.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'bar.mjs' } },
      },
    });
    const { ProposalBar } = await import(directory + '/bar.mjs');
    const render = (overrides = {}) =>
      renderToStaticMarkup(
        React.createElement(ProposalBar, {
          workbench: {
            data: snapshot(),
            native: true,
            busy: false,
            mode: 'geometry',
            model: { usable: true, proposalCurrent: true, differences: null },
            proposal: { id: 'proposal-1' },
            showProposal: true,
            protectedZones: [],
            ...overrides,
          },
        }),
      );
    const enabled = (html, label) => new RegExp(`<button(?![^>]*disabled)[^>]*>${label}`).test(html);
    const html = render();
    assert.match(html, /Proposition non appliquée/);
    assert.ok(enabled(html, 'Appliquer et réanalyser') && enabled(html, 'Abandonner la proposition'));
    assert.match(
      render({ proposal: { id: 'p', finding_repair: { code: 'CUTOUT_NECK', lifted: true } } }),
      /· constat levé/,
    );
    const stale = render({ model: { usable: true, proposalCurrent: false, differences: null } });
    assert.ok(!enabled(stale, 'Appliquer et réanalyser') && enabled(stale, 'Abandonner la proposition'));
    assert.match(render({ showProposal: false }), /Le dessin montre le motif actuel/);
    const traced = { id: 'p', operation: 'retrace', parameters: { corrections: 2 } };
    assert.match(render({ proposal: traced }), /2 corrections faites depuis l’import quitteront le dessin/);
    assert.match(render({ proposal: { ...traced, parameters: { corrections: 0 } } }), /Le dessin la montre/);
    assert.equal(render({ proposal: null }), '');
    assert.equal(render({ mode: 'mechanics' }), '');
    const search = render({ model: { differences: { purpose: 'screening_not_verified' } } });
    assert.match(search, /pas encore vérifiée/);
    assert.doesNotMatch(search, /<button/);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
