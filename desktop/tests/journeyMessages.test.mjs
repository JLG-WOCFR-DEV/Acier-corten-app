import assert from 'node:assert/strict';
import test from 'node:test';
import {
  findingCodesText,
  findingMessage,
  findingSummary,
  journeyStatus,
  dossierReadiness,
  operationLabel,
  projectNeedsVerification,
} from '../src/journeyMessages.ts';
import { operationIssue, unchangedRefusal, KNOWN_ISSUE_CODES } from '../src/actionableError.ts';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const python =
  process.env.ACIER_CORTEN_BASE_PYTHON ?? fileURLToPath(new URL('../../.venv/bin/python', import.meta.url));
const ready = {
  native: true,
  busy: false,
  hasProject: true,
  error: false,
  unsaved: false,
  dirty: false,
  hasRevision: true,
  pendingPreview: false,
  canExport: true,
  packagePanelsReady: true,
  packageQuantityReady: true,
  step: 'dossier',
  operation: 'undo',
  observations: 0,
};
test('a ready dossier never overrides stale data, a preview, missing panel checks or quantity errors', () => {
  assert.equal(journeyStatus(ready).text, 'Dossier prêt pour revue');
  for (const [patch, text] of [
    [{ dirty: true }, 'Analyse à refaire'],
    [{ unsaved: true }, 'Saisie à enregistrer'],
    [{ pendingPreview: true }, 'Aperçu non appliqué'],
    [{ packagePanelsReady: false }, 'Panneaux à vérifier'],
    [{ packageQuantityReady: false }, 'Quantités à enregistrer'],
    [{ packageQuantityReady: false, packageQuantityInvalid: true }, 'Quantité à corriger'],
    [{ error: true }, 'Action interrompue'],
  ])
    assert.equal(journeyStatus({ ...ready, ...patch }).text, text);
  assert.match(journeyStatus({ ...ready, observations: 3 }).text, /3 observations/);
  assert.equal(journeyStatus({ ...ready, step: 'cutting', observations: 1 }).text, '1 observation à examiner');
  assert.equal(journeyStatus({ ...ready, native: false }).text, 'Aperçu en lecture seule');
});
test('old raw progress can never become an idle status, and unknown operations remain readable', () => {
  assert.equal(journeyStatus({ ...ready, busy: true, operation: 'undo' }).text, 'Restauration et analyse…');
  assert.equal(journeyStatus({ ...ready, busy: true, operation: 'ERROR_PRIV_PATH' }).text, 'Action en cours…');
  assert.equal(operationLabel('export_cutting_package'), 'Préparation des fichiers…');
  assert.equal(journeyStatus({ ...ready, mode: 'results' }).text, 'Résultats à examiner');
});
test('whole dossier readiness depends on all panels and the quantity, while observations remain visible', () => {
  const state = { canExport: true, title: 'Fichiers prêts', next: '', tone: 'neutral' };
  assert.equal(dossierReadiness(state, false, true, 0).canExport, false);
  assert.equal(dossierReadiness(state, true, false, 0).canExport, false);
  assert.equal(dossierReadiness(state, true, false, 0).title, 'Quantités à enregistrer');
  assert.equal(dossierReadiness(state, true, false, 0, true).title, 'Quantité à corriger');
  assert.match(dossierReadiness(state, true, true, 2).next, /2 observations/);
  const rejected = { ...state, canExport: false, title: 'Découpe à corriger' };
  assert.equal(dossierReadiness(rejected, true, true, 0), rejected);
});
test('new, prototype-named and known findings do not leak their code in the primary message', () => {
  for (const code of ['DISCONNECTED_METAL', 'CLOSE_CUTS', 'UNKNOWN_INTERNAL_CODE', 'constructor', '__proto__']) {
    const message = findingMessage(code);
    assert.ok(message.next);
    assert.doesNotMatch(Object.values(message).join(' '), new RegExp(code));
  }
  assert.equal(findingMessage('constructor').title, 'Observation à examiner');
  // Metal that stops before the support is not a bending problem: neither message speaks of it.
  assert.equal(findingMessage('EDGE_GAP').title, 'Métal absent au bord d’appui');
  assert.equal(findingMessage('NO_LOAD_PATH').title, 'Panneau non porté');
  assert.equal(findingMessage('CORNER_PLACEMENT').title, 'Tenue au vent incertaine');
});
test('every known service/business code gives an action without echoing raw diagnostic data', () => {
  for (const code of KNOWN_ISSUE_CODES) {
    const issue = operationIssue({
      kind: 'worker_error',
      code,
      operation: 'open_project',
      message: 'request_id /private/example sha256 SECRET_TAG',
    });
    assert.ok(issue.title && issue.next, code);
    assert.doesNotMatch(
      [issue.title, issue.consequence, issue.next].join(' '),
      /request_id|sha256|SECRET_TAG|\/private/,
    );
    assert.equal(issue.detail, 'request_id /private/example sha256 SECRET_TAG');
    assert.equal(issue.code, code);
  }
});
test('literal Python business error codes remain covered without importing or executing the worker', () => {
  const inventory = spawnSync(
    python,
    [
      '-c',
      "import ast,json;from pathlib import Path;print(json.dumps(sorted({k.value.value for p in Path('../src/oxypanel').rglob('*.py') for n in ast.walk(ast.parse(p.read_text())) if isinstance(n,ast.Call) for k in n.keywords if k.arg=='code' and isinstance(k.value,ast.Constant) and isinstance(k.value.value,str)})))",
    ],
    { encoding: 'utf8' },
  );
  assert.equal(inventory.status, 0, inventory.stderr);
  for (const code of JSON.parse(inventory.stdout)) assert.ok(KNOWN_ISSUE_CODES.includes(code), code);
});

test('an interrupted write requires verification, but busy, pre-start cancellation and optional calculation errors do not', () => {
  for (const op of ['configure', 'calculate', 'apply_correction', 'undo', 'redo'])
    assert.equal(projectNeedsVerification(op, 'worker_io', 'transport lost'), true);
  for (const op of ['rename_variant_study', 'create_variant_study', 'save_settings_draft', 'dismiss_settings_draft'])
    assert.equal(projectNeedsVerification(op, 'review_journal_conflict', 'stale context'), true);
  assert.equal(projectNeedsVerification('calculate', 'solver_failed', 'solver result'), false);
  assert.equal(projectNeedsVerification('analyze', 'file_missing', 'source.svg'), true);
  for (const op of ['export_cutting_package', 'doctor'])
    assert.equal(projectNeedsVerification(op, 'worker_io', 'transport lost'), false);
  assert.equal(projectNeedsVerification('apply_correction', 'worker_busy', 'busy'), false);
  for (const op of ['open_project', 'analyze', 'apply_correction'])
    assert.equal(projectNeedsVerification(op, 'project_busy', 'writer lease held'), false);
  assert.equal(projectNeedsVerification('apply_correction', 'cancelled', 'Opération annulée avant démarrage.'), false);
  assert.equal(journeyStatus({ ...ready, unconfirmed: true }).text, 'Projet à vérifier');
  for (const code of ['review_journal', 'review_journal_pending', 'review_journal_conflict', 'review_request_conflict'])
    assert.equal(projectNeedsVerification('configure', code, 'details'), true);
});
test('grouped gaps read as one zone with their range, single findings keep their explanation', () => {
  const zone = { code: 'CLOSE_CUTS', evidence: { count: 128, min_gap_mm: 2.94, max_gap_mm: 3.8 } };
  assert.equal(findingSummary(zone), '128 écarts entre 2,9 et 3,8 mm dans cette zone.');
  assert.equal(
    findingSummary({ code: 'CLOSE_CUTS', evidence: { count: 4, min_gap_mm: 5.2, max_gap_mm: 5.2 } }),
    '4 écarts de 5,2 mm dans cette zone.',
  );
  assert.equal(
    findingSummary({ code: 'CLOSE_CUTS_MORE', evidence: { count: 900, zones: 40, min_gap_mm: 6, max_gap_mm: 7.5 } }),
    '900 autres écarts entre 6 et 7,5 mm, dans 40 zones moins serrées.',
  );
  assert.equal(
    findingSummary({ code: 'CLOSE_CUTS', evidence: { measured_gap_mm: 4 } }),
    findingMessage('CLOSE_CUTS').explanation,
  );
  assert.equal(findingMessage('CLOSE_CUTS_MORE').title, 'Autres découpes proches');
});

test('photo warnings distinguish a measured ligament from a nominal bridge threshold', () => {
  const gap = findingSummary({
    code: 'CLOSE_CUTS',
    evidence: {
      measured_gap_mm: 2.5,
      measured_metal_px: 1.25,
      source_mm_per_pixel: 2,
    },
  });
  assert.match(gap, /2,5 mm/);
  assert.match(gap, /photo ou le DXF/);
  const island = findingSummary({
    code: 'DISCONNECTED_METAL',
    evidence: {
      bridge_threshold_px: 1.5,
      source_mm_per_pixel: 2,
    },
  });
  assert.match(island, /seuil de pont représente 1,5 px/);
  assert.match(findingSummary({ code: 'CUT_DENSITY', evidence: { rule_status: 'provisional' } }), /repère provisoire/);
});

test('finding codes of a search result read as French titles with their count, never as raw codes', () => {
  assert.equal(findingCodesText([]), 'aucun');
  const text = findingCodesText(['CUTOUT_NECK', 'CUTOUT_NECK', 'SMALL_CUTOUT']);
  assert.equal(text, `${findingMessage('CUTOUT_NECK').title} × 2 · ${findingMessage('SMALL_CUTOUT').title}`);
  assert.doesNotMatch(text, /[A-Z]{3,}_/);
});

test('a refusal that wrote nothing is not called an interrupted action in the status bar', () => {
  const searchRefused = JSON.stringify({
    code: null,
    kind: 'worker_error',
    message: 'Aucun renfort candidat ne réduit la flèche d’au moins 2 %.',
    operation: 'search_reinforcements',
  });
  const repairRefused = JSON.stringify({
    code: 'finding_repair',
    kind: 'worker_error',
    message: 'Aucune correction automatique ne convient pour ce constat (5 essayées).',
    operation: 'repair_finding',
  });
  const conflict = JSON.stringify({
    code: 'review_journal_conflict',
    kind: 'worker_error',
    message: 'Le projet a changé. Rouvrez-le avant de modifier ses données.',
    operation: 'analyze',
  });
  assert.equal(unchangedRefusal(searchRefused), 'Aucune proposition');
  assert.equal(unchangedRefusal(repairRefused), 'Aucune correction automatique');
  assert.equal(unchangedRefusal(conflict), null);
  assert.equal(unchangedRefusal(''), null);
  const status = journeyStatus({ ...ready, error: true, refusal: unchangedRefusal(searchRefused) });
  assert.deepEqual(status, { text: 'Aucune proposition · dessin inchangé', tone: 'warning' });
  assert.equal(journeyStatus({ ...ready, error: true, refusal: null }).text, 'Action interrompue');
});
