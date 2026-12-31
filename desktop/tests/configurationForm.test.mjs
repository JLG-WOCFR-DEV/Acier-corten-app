import { test } from 'node:test';
import assert from 'node:assert/strict';
import { runIssue } from '../src/actionableError.ts';
import { panelFormatGroups } from '../src/panelFormats.ts';
import {
  ADVANCED_CALCUL_LABEL,
  CONFIGURATION_GROUPS,
  DEFAULT_GRADE_NOTE,
  INCOMPLETE_NUMBER,
  dimensionMessage,
  formIssuePlace,
  issueInParametersColumn,
  formatQuantity,
  isProportionRefusal,
  launchSummary,
  meshPreparation,
  perforatedResources,
  prepareMesh,
  proposedGradeNotice,
  resizeMesh,
  proportionNotice,
  readConfigurationNumber,
  referencePanelSize,
  resourceLimitText,
  restoredDraft,
  restoredProportions,
  ratiosDisagree,
} from '../src/configurationForm.ts';

const worker = "Rapport largeur/hauteur différent : recadrer explicitement l'image, sans déformation automatique.";

test('invalid numbers stay unsent and a comma is not parsed as a decimal', () => {
  assert.equal(readConfigurationNumber(Number.NaN), null);
  assert.equal(readConfigurationNumber(Number('1,5')), null);
  assert.equal(readConfigurationNumber(1.5), 1.5);
  assert.equal(readConfigurationNumber(0), 0);
  assert.equal(dimensionMessage(Number.NaN, true, 1), INCOMPLETE_NUMBER);
  assert.match(dimensionMessage(0, true, 1), /au moins 1/);
  assert.doesNotMatch(dimensionMessage(0, true, 1), /conversion/);
  assert.equal(dimensionMessage(Number.NaN, false, 0.001), null);
  assert.equal(dimensionMessage(3, true, 0.1), null);
  assert.equal(readConfigurationNumber(1500), 1500);
});

test('incompatible proportions cite the dimensions and the available correction', () => {
  const accepted = { widthMm: 900, heightMm: 1800, source: 'revision' };
  const notice = proportionNotice(600, 1800, accepted, worker);
  assert.equal(notice.restore, true);
  assert.match(notice.text, /600 mm/);
  assert.match(notice.text, new RegExp(formatQuantity(1800).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
  assert.match(notice.text, /900 mm/);
  assert.match(notice.text, /rétablir/);
  assert.match(notice.text, /sans déformation/);
  assert.doesNotMatch(notice.text, /Cause :/);
  assert.equal(isProportionRefusal(worker), true);
  assert.equal(isProportionRefusal('Chemin SVG ouvert'), false);
  const same = proportionNotice(450, 900, { widthMm: 900, heightMm: 1800, source: 'revision' }, null);
  assert.equal(same, null);
  assert.equal(ratiosDisagree(100, 100.5, 100, 100), true);
  assert.equal(ratiosDisagree(100, 100 + 1e-10, 100, 100), false);
  assert.equal(ratiosDisagree(100, 100.6, 100, 100), true);
  const catalog = proportionNotice(600, 1800, { widthMm: 900, heightMm: 1800, source: 'catalog' }, null);
  assert.match(catalog.text, /origine du motif/);
  const bare = proportionNotice(600, 1800, null, worker);
  assert.equal(bare.restore, false);
  assert.match(bare.text, /Cadrer l’image/);
  const kept = restoredProportions({ widthMm: 600, heightMm: 1800, thicknessMm: 3 }, accepted);
  assert.deepEqual(kept, { widthMm: 900, heightMm: 1800, thicknessMm: 3 });
});

test('abandon returns the recorded project and leaves the source unchanged', () => {
  const saved = { settings: { panel_width_mm: 900, panel_height_mm: 1800, thickness_mm: 3 } };
  const draft = structuredClone(saved);
  draft.settings.panel_width_mm = 600;
  const restored = restoredDraft(saved);
  assert.equal(restored.unsaved, false);
  assert.equal(restored.values.settings.panel_width_mm, 900);
  assert.equal(saved.settings.panel_width_mm, 900);
  restored.values.settings.panel_width_mm = 100;
  assert.equal(saved.settings.panel_width_mm, 900);
  assert.equal(draft.settings.panel_width_mm, 600);
});

test('worker refusals and resource limits stay next to the configuration they concern', () => {
  assert.equal(formIssuePlace('analyze'), 'parameters');
  assert.equal(formIssuePlace('configure'), 'parameters');
  assert.equal(formIssuePlace('calculate'), 'parameters');
  assert.equal(formIssuePlace('open_project'), 'banner');
  assert.equal(issueInParametersColumn({ shown: true, operation: 'analyze' }), true);
  assert.equal(issueInParametersColumn({ shown: true, operation: 'propose_correction' }), false);
  // Recette of 17 December 2026: a refused analysis went into a closed pane, unseen.
  assert.equal(issueInParametersColumn({ shown: false, operation: 'analyze' }), false);
  const limit = runIssue({
    data: {
      execution_status: 'failed',
      failure_diagnostic: {
        schema_version: 1,
        code: 'mesh_resource_limit',
        message: 'Mémoire dépassée',
        action: 'Réduisez le maillage',
      },
    },
  });
  assert.equal(limit.title, 'Maillage trop volumineux');
  assert.equal(limit.detail, 'Mémoire dépassée');
  assert.match(resourceLimitText(2, 3072, 360), /2 CPU/);
  assert.match(resourceLimitText(2, 3072, 360), /360 s maximum/);
  assert.match(resourceLimitText(2, 3072, 360), /Aucun changement automatique de solveur/);
  assert.deepEqual(CONFIGURATION_GROUPS, ['Dimensions', 'Matière', 'Appuis', 'Charges', 'Calcul']);
  assert.equal(ADVANCED_CALCUL_LABEL, 'Réglages avancés');
});

test('the launch summary names the recorded panel and does not send unsaved values', () => {
  const text = launchSummary({
    panel: 2,
    panels: 3,
    widthMm: 900,
    heightMm: 1800,
    thicknessMm: 3,
    material: 'Acier renseigné',
    support: 'clamped_perimeter',
    pressureMPa: 0.00001,
    gravity: [0, 0, -9.81],
    solver: 'aster',
    study: true,
    unsaved: true,
  });
  assert.match(text, /ne sont pas envoyées/);
  assert.match(text, /panneau 2 sur 3/);
  assert.match(text, /900 ×/);
  assert.match(text, /épaisseur 3 mm/);
  assert.match(text, /Pourtour encastré/);
  assert.match(text, /Code_Aster/);
  assert.match(text, /étude de convergence/);
  assert.match(text, /m\/s²/);
  assert.match(text, /poids de référence n’est pas une charge/);
  assert.doesNotMatch(text, /600/);
  const outside = launchSummary({
    panel: 3,
    panels: 1,
    widthMm: 100,
    heightMm: 100,
    thicknessMm: 1,
    material: 'Démo',
    support: 'clamped_bottom',
    pressureMPa: 0.1,
    gravity: [0, 0, 0],
    solver: 'calculix',
    study: false,
    unsaved: false,
  });
  assert.match(outside, /hors des 1 panneaux enregistrés/);
  assert.match(outside, /calcul isolé/);
  assert.match(outside, /CalculiX/);
  const reference = referencePanelSize([{ settings: { panel_width_mm: 100, panel_height_mm: 100 } }], {
    widthMm: 900,
    heightMm: 1800,
  });
  assert.deepEqual(reference, { widthMm: 100, heightMm: 100, source: 'revision' });
  assert.equal(referencePanelSize([], { widthMm: 900, heightMm: 1800 }).source, 'catalog');
  assert.equal(referencePanelSize([], null), null);
});

test('the grade proposed at creation says it awaits Oxymax until its source is replaced', () => {
  const proposed = {
    yield_strength_source: `${DEFAULT_GRADE_NOTE}. EN 10025-5:2019, S355J2W, ReH minimale pour t ≤ 16 mm`,
  };
  assert.match(proposedGradeNotice(proposed) ?? '', /proposées par défaut.*à confirmer avec Oxymax/);
  assert.equal(proposedGradeNotice({ yield_strength_source: 'Certificat 3.1 de la coulée 1234' }), null);
  assert.equal(proposedGradeNotice({ yield_strength_source: null }), null);
  assert.equal(proposedGradeNotice({}), null);
});

test('market presets use exact millimetres, including the measured assembled screen width', () => {
  const [europe, usa] = panelFormatGroups;
  assert.deepEqual(
    europe.formats.map(({ size }) => size),
    [
      [600, 1200],
      [500, 1800],
      [800, 1800],
      [850, 1800],
      [900, 1800],
      [1050, 1800],
      [1080, 1800],
      [1100, 1800],
    ],
  );
  assert.deepEqual(
    usa.formats.map(({ size }) => size),
    [
      [609.6, 1219.2],
      [914.4, 1219.2],
      [914.4, 1828.8],
      [1193.8, 1828.8],
    ],
  );
  assert.match(usa.formats[3].label, /47 × 72 po.*assemblé/);
});

test('mesh preparation switches the three settings together and keeps the others', () => {
  const historical = { size_mm: 40, local_size_mm: null, algorithm: 5, contour_order: 'canonical_v1' };
  const perforated = prepareMesh(historical, 'perforated');
  assert.deepEqual(perforated, {
    ...historical,
    local_size_mm: 10,
    size_source_policy: 'background_field',
    contour_detail: 'simplified_v1',
  });
  assert.equal(meshPreparation(perforated), 'perforated');
  assert.deepEqual(resizeMesh(perforated, 8), { ...perforated, size_mm: 8, local_size_mm: 2 });
  assert.deepEqual(prepareMesh(perforated, 'historical'), historical);
  assert.deepEqual(resizeMesh(historical, 8), { ...historical, size_mm: 8 });
  assert.equal(meshPreparation({ ...historical, local_size_mm: 5 }), 'custom');
  assert.deepEqual(perforatedResources({ cpus: 2, memory_mb: 3072 }), { cpus: 2, memory_mb: 4096 });
  assert.equal(perforatedResources({ memory_mb: 8192 }).memory_mb, 8192);
});
