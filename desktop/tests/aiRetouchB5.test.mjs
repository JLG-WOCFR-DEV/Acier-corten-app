import './sourceLoader.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'vite';
import react from '@vitejs/plugin-react';
import { operationIssue } from '../src/actionableError.ts';

test('B5 targeted failure codes and interruption keep the drawing unchanged with actionable recovery', () => {
  const cases = [
    ['ai_retouch_inverted', /inversée/i, /Noir = métal/i],
    ['ai_retouch_aspect', /Proportions/i, /rapport largeur\/hauteur/i],
    ['ai_retouch_tangent_seam', /Couture tangente/i, /Décalez/i],
    ['ai_retouch_empty', /sans effet/i, /seuil/i],
  ];
  for (const [code, titleRe, nextRe] of cases) {
    const issue = operationIssue({
      kind: 'worker_error',
      code,
      operation: 'reinsert_ai_retouch',
      message: 'Détail moteur',
    });
    assert.equal(issue.consequence, 'Le dessin est inchangé.');
    assert.match(issue.title, titleRe);
    assert.match(issue.next, nextRe);
  }

  const interrupted = operationIssue({
    kind: 'worker_error',
    code: 'cancelled',
    operation: 'reinsert_ai_retouch',
    message: 'Délai dépassé',
  });
  assert.equal(interrupted.consequence, 'Le dessin est inchangé.');
  assert.match(interrupted.next, /paramètres.*conservés/i);
});

test('B5 AiRetouchPanel exposes reopen archive verification, offline note and recovery controls without outbound calls', async () => {
  const directory = mkdtempSync(fileURLToPath(new URL('../.b5-retouch-test-', import.meta.url)));
  try {
    await build({
      root: fileURLToPath(new URL('../', import.meta.url)),
      configFile: false,
      cacheDir: directory + '/cache',
      logLevel: 'silent',
      plugins: [react()],
      build: {
        ssr: fileURLToPath(new URL('../src/AiRetouchPanel.tsx', import.meta.url)),
        outDir: directory,
        emptyOutDir: false,
        rollupOptions: { output: { entryFileNames: 'panel.mjs' } },
      },
    });
    const { default: AiRetouchPanel } = await import(directory + '/panel.mjs');
    const calls = [];
    const html = renderToStaticMarkup(
      React.createElement(AiRetouchPanel, {
        path: '/tmp/project',
        panel: 1,
        widthMm: 900,
        heightMm: 1800,
        native: true,
        busy: false,
        usable: true,
        archives: [
          {
            proposal_id: 'proposal-abc123',
            provider: 'chatgpt_image',
            created_utc: '2026-12-21T14:00:00Z',
            source_name: 'retouch.png',
            source_sha256: 'a'.repeat(64),
            geometry_sha256: 'b'.repeat(64),
            status: 'verified',
            detail: 'Empreintes SHA-256 vérifiées.',
            is_active: true,
          },
          {
            proposal_id: 'proposal-bad999',
            provider: 'comfyui',
            created_utc: '2026-12-21T14:05:00Z',
            source_name: 'edited.png',
            source_sha256: 'c'.repeat(64),
            geometry_sha256: 'd'.repeat(64),
            status: 'mismatch',
            detail: 'empreinte SHA-256 du fichier archivé modifiée.',
            is_active: false,
          },
        ],
        preserved: [],
        onPreservedChange() {},
        perform: async (payload) => {
          calls.push(payload);
          return undefined;
        },
        onSelectProposal() {},
        onKeepOriginal() {},
      }),
    );
    assert.equal(calls.length, 0);
    assert.match(html, /Aucun envoi externe automatique/);
    assert.match(html, /Préparer gabarit, masque et divulgation/);
    assert.match(html, /Noir = métal/);
    assert.match(html, /Décaler la zone/);
    assert.match(html, /Empreinte SHA-256 vérifiée/);
    assert.match(html, /Empreinte modifiée/);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
