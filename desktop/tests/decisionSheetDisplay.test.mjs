import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  decisionActionInDossier,
  decisionActionLabel,
  decisionCountSummary,
  decisionIcon,
  decisionTone,
} from '../src/decisionSheetDisplay.ts';

test('decision sheet display preserves worst-status tones and counts without averaging', () => {
  assert.equal(decisionIcon('blocked'), '●');
  assert.equal(decisionTone('blocked'), 'danger');
  assert.equal(decisionIcon('missing'), '○');
  assert.equal(decisionTone('missing'), 'warning');
  assert.equal(decisionIcon('ready'), '✓');
  assert.equal(decisionTone('ready'), 'neutral');

  assert.equal(
    decisionCountSummary({ blocked: 1, missing: 2, review: 1, ready: 1 }),
    '1 bloqué · 2 preuves manquantes · 1 à revoir · 1 réunie',
  );
  assert.equal(decisionActionLabel('cutting'), 'Voir la découpe');
  assert.equal(decisionActionLabel(null), null);
});

test('after the transmission, the next step names the reply, its reservations or its rules', () => {
  assert.equal(decisionActionLabel('transmit'), 'Préparer la transmission');
  assert.equal(decisionActionLabel('record_reply'), 'Enregistrer la réponse d’Oxymax');
  assert.equal(decisionActionLabel('lift_reservations'), 'Lever les réserves avec Oxymax');
  assert.equal(decisionActionLabel('apply_rules'), 'Reporter les règles au profil atelier');
  for (const action of ['transmit', 'record_reply', 'lift_reservations', 'apply_rules']) {
    assert.equal(decisionActionInDossier(action), true, action);
  }
  assert.equal(decisionActionInDossier('cutting'), false);
  assert.equal(decisionActionInDossier(null), false);
});
