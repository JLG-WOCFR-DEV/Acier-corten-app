import './sourceLoader.mjs';
const { test } = await import('node:test');
import assert from 'node:assert/strict';
const { shellModel } = await import('../src/shell/shellModel.ts');
const { workbenchModel } = await import('../src/shell/workbenchModel.ts');
import { modelInput } from './modelFixture.mjs';
const shell = (overrides = {}) => {
  const input = modelInput(overrides);
  return shellModel({
    ...input,
    journeyStep: 'motif',
    currentOperation: '',
    capabilities: null,
    model: workbenchModel(input),
    ...overrides,
  });
};
const command = (value, id) => value.commandList.find((row) => row.id === id);
test('an empty shell invites a motif and explains unavailable project commands', () => {
  const value = shell({ data: null, config: null });
  assert.equal(value.primary.id, 'create-project');
  assert.equal(value.footerStatus.text, 'Choisissez un motif');
  for (const id of ['analyze', 'go-results', 'backup-project', 'go-variants']) {
    assert.equal(command(value, id).enabled, false);
    assert.match(command(value, id).reason, /Ouvrez|Enregistrez/);
  }
});
test('an unsaved copy makes recording the primary action in every workbench mode', () => {
  for (const mode of ['geometry', 'results', 'variants']) {
    const value = shell({ mode, unsaved: true });
    assert.equal(value.primary.id, 'save-config');
    assert.equal(value.footerStatus.text, 'Saisie à enregistrer');
    assert.equal(command(value, 'analyze').enabled, false);
    assert.match(command(value, 'analyze').reason, /Enregistrez/);
  }
});
test('the recovery copy of the entry leaves the status on the entry', () => {
  assert.equal(shell({ unsaved: true, busy: true }).footerStatus.text, 'Action en cours…');
  const copying = shell({ unsaved: true, busy: true, saving: true });
  assert.equal(copying.footerStatus.text, 'Saisie à enregistrer');
  assert.equal(command(copying, 'analyze').enabled, false);
});
test('the recovery copy never greys the button that saves the entry', () => {
  for (const mode of ['geometry', 'results', 'variants']) {
    const copying = shell({ mode, unsaved: true, busy: true, saving: true });
    for (const save of [copying.primary, command(copying, 'save-config')])
      assert.deepEqual([save.id, save.enabled, save.reason], ['save-config', true, '']);
    const running = shell({ mode, unsaved: true, busy: true });
    for (const save of [running.primary, command(running, 'save-config')]) {
      assert.equal(save.enabled, false);
      assert.match(save.reason, /en cours/);
    }
  }
  // Without an entry, the primary action is another one: it waits for the worker.
  assert.equal(shell({ busy: true, saving: true, journeyStep: 'cutting' }).primary.enabled, false);
});
test('read only, busy and missing solver states keep precise disabled reasons', () => {
  assert.match(command(shell({ native: false }), 'calculate').reason, /lecture seule/);
  assert.match(command(shell({ busy: true }), 'calculate').reason, /en cours/);
  const calc = shell({ mode: 'mechanics', calculating: true });
  assert.equal(calc.primary.enabled, false);
  assert.equal(command(calc, 'calculate').enabled, false);
  assert.match(command(calc, 'calculate').reason, /Calcul mécanique en cours/);
  const value = shell({ mode: 'results', capabilities: { solvers: { calculix: { available: false } } } });
  assert.equal(value.primary.enabled, false);
  assert.match(value.primary.reason, /Solveur indisponible/);
  assert.equal(command(value, 'calculate').enabled, false);
});
test('results and variants derive their own primary action and status', () => {
  assert.equal(shell({ mode: 'results' }).primary.id, 'calculate');
  const value = shell({ mode: 'variants' });
  assert.equal(value.primary.id, 'variants-view');
  assert.equal(value.primary.enabled, false);
  assert.match(value.footerStatus.text, /épaisseur/);
});
test('cutting advances to the dossier and dossier export requires every panel and quantity', () => {
  const data = modelInput().data;
  data.dossier_inputs = { quantity_state: 'current' };
  assert.equal(shell({ data, journeyStep: 'cutting' }).primary.id, 'go-dossier');
  assert.equal(shell({ data, journeyStep: 'dossier' }).primary.enabled, true);
  data.panels[2].dxf_roundtrip.passed = false;
  assert.match(shell({ data, journeyStep: 'dossier' }).primary.reason, /tous les panneaux/);
  data.panels[2].dxf_roundtrip.passed = true;
  const waiting = (invalid, path = data.path) =>
    shell({ data, journeyStep: 'dossier', quantityDraft: { path, dirty: true, invalid } });
  assert.equal(waiting(false).primary.reason, 'Enregistrez les quantités.');
  assert.equal(waiting(false).footerStatus.text, 'Quantités à enregistrer');
  assert.equal(waiting(true).primary.reason, 'Corrigez la quantité.');
  assert.equal(waiting(true).footerStatus.text, 'Quantité à corriger');
  // The entry of another project never speaks for this one.
  data.dossier_inputs = { quantity_state: 'missing' };
  assert.equal(waiting(true, '/other').primary.reason, 'Enregistrez les quantités.');
});
test('the palette reaches every Tools menu entry with the same label and conditions', () => {
  const value = shell({});
  for (const state of [value, shell({ busy: true }), shell({ native: false }), shell({ data: null, config: null })])
    for (const tool of state.tools.filter((row) => row.id !== 'commands')) {
      const { shortcut, ...entry } = command(state, tool.id);
      assert.deepEqual(entry, { id: tool.id, label: tool.label, enabled: tool.enabled, reason: tool.reason });
    }
  assert.equal(command(value, 'workshop-profile').label, 'Profil atelier');
  assert.equal(command(value, 'debug-log').shortcut, 'Alt+D');
  assert.equal(command(shell({ data: null, config: null }), 'site-mounting').enabled, false);
});
