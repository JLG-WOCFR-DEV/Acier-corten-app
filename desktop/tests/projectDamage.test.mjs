import './sourceLoader.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
const { projectDamage } = await import('../src/projectDamage.ts');
const { default: LocalProjects } = await import('../src/LocalProjects.tsx');
const { IssueBlock } = await import('../src/shell/IssueBlock.tsx');

const TRUNCATED =
  'project.json illisible (Unterminated string starting at: line 1 column 23 (char 22)). Le dernier état cohérent n’est pas remplacé automatiquement. Reprise explicite : recover_project.';

test('a damaged project leads to its recovery, a newer one never promises any', () => {
  assert.equal(projectDamage(TRUNCATED).action, 'Récupérer');
  const newer = projectDamage(
    'Version de projet future conservée. Elle n’est pas remplacée par une copie plus ancienne.',
  );
  assert.equal(newer.action, 'Examiner');
  assert.match(newer.state, /plus récent/);
  for (const error of ['Projet refusé : Épaisseur incompatible', 'Dossier de projet introuvable', ''])
    assert.equal(projectDamage(error).action, 'Examiner');
});

test('a damaged row can be opened and keeps the raw cause under its details', () => {
  const drafts = [{ path: '/p/abime', name: 'abime', state: 'incomplete', error: TRUNCATED }];
  const html = renderToStaticMarkup(React.createElement(LocalProjects, { drafts, busy: false, onOpen: () => {} }));
  const [visible, details] = html.split('<details>');
  assert.doesNotMatch(visible, /recover_project|Unterminated/);
  assert.match(details, /recover_project/);
  assert.match(html, /<button aria-label="Récupérer abime">Récupérer<\/button>/);
  assert.match(html, /<input type="checkbox" disabled=""/);
});

test('without a valid copy the refusal says so instead of offering an absent choice', () => {
  const render = (recovery, error = TRUNCATED) =>
    renderToStaticMarkup(
      React.createElement(IssueBlock, {
        error,
        native: true,
        busy: false,
        unsaved: false,
        data: null,
        unconfirmedProject: false,
        managedCreationInterrupted: false,
        creationOffer: null,
        repairOffer: { path: '/p', recovery },
        recoveryPath: '/p',
        perform: async () => undefined,
      }),
    );
  const none = render({ state: 'needed', context_sha256: 'a', can_current: false, can_previous: false });
  assert.match(none, /Aucune copie valide/);
  assert.doesNotMatch(none, /Récupérer/);
  const newer = JSON.stringify({ kind: 'worker_error', code: 'future_schema', message: 'Version future conservée.' });
  assert.doesNotMatch(
    render({ state: 'needed', context_sha256: 'a', can_current: false, can_previous: false }, newer),
    /Aucune copie valide/,
  );
  const some = render({ state: 'needed', context_sha256: 'a', can_current: false, can_previous: true });
  assert.match(some, /Récupérer la copie précédente/);
  assert.doesNotMatch(some, /Aucune copie valide/);
});
