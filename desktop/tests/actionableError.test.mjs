import { WorkerContractError } from '../src/services/workerErrors.ts';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseError, errorMessage, operationIssue, capabilityIssue, runIssue } from '../src/actionableError.ts';

test('raster conversion failures keep engine details secondary and suggest a usable import action', () => {
  for (const code of [
    'raster_invalid',
    'raster_limit',
    'vectorization_timeout',
    'vectorization_version',
    'vectorization_output',
    'vectorization_protocol',
    'vectorization_failed',
  ]) {
    const issue = operationIssue({
      kind: 'worker_error',
      code,
      operation: 'analyze',
      message: 'vtracer/PyO3 diagnostic /private/source.png',
    });
    assert.equal(issue.code, code);
    assert.equal(issue.detail, 'vtracer/PyO3 diagnostic /private/source.png');
    assert.match(issue.next, /importez|importez-la/);
    assert.doesNotMatch(issue.title + issue.consequence + issue.next, /PyO3|vtracer|private\/|schema/);
    assert.match(issue.consequence, /Aucun nouveau dessin accepté/);
  }
});

test('worker envelope and legacy failures retain original cause without executing its content', () => {
  const envelope = {
    kind: 'worker_error',
    message: '<script>bad()</script>',
    code: 'future_schema',
    operation: 'open_project',
  };
  assert.equal(parseError(JSON.stringify(envelope)).code, 'future_schema');
  assert.equal(errorMessage(envelope), envelope.message);
  assert.equal(errorMessage(new Error('ancien message')), 'ancien message');
  assert.equal(errorMessage('{invalid'), '{invalid');
  assert.equal(errorMessage('null'), 'null');
  assert.equal(operationIssue(JSON.stringify(envelope)).title, 'Version du projet plus récente');
});
test('import failures and explicit recovery retain distinct guidance', () => {
  const envelope = (operation, code, message) => JSON.stringify({ kind: 'worker_error', operation, code, message });
  assert.equal(operationIssue(envelope('analyze', null, 'Chemin SVG ouvert')).title, 'Contour ouvert');
  assert.equal(
    operationIssue(
      envelope(
        'analyze',
        null,
        "Rapport largeur/hauteur différent : recadrer explicitement l'image, sans déformation automatique.",
      ),
    ).title,
    'Proportions refusées',
  );
  assert.match(
    operationIssue(envelope('analyze', null, 'Rapport largeur/hauteur différent')).next,
    /Largeur et Hauteur/,
  );
  assert.match(operationIssue(envelope('analyze', null, 'Chemin SVG ouvert')).detail, /Chemin SVG ouvert/);
  assert.equal(operationIssue(envelope('new_project', 'file_missing', 'source.png')).title, 'Fichier introuvable');
  assert.equal(
    operationIssue(envelope('export_review', 'permission_denied', 'dossier')).title,
    'Accès au fichier refusé',
  );
  assert.match(operationIssue('Reprise explicite : recover_project.').title, /Récupération/);
  assert.equal(operationIssue(envelope('open_project', 'schema', 'Projet refusé')).title, 'Format refusé');
  // A value out of range in the comparison dialog is a field to correct, not a project to reopen.
  for (const operation of ['preview_import', 'prepare_import_candidate'])
    assert.deepEqual(operationIssue(envelope(operation, 'schema', 'Réglage hors limites')).next, 'Corrigez les champs signalés.');
});
test('a format the drawing does not fit is a choice to change, not an interrupted operation', () => {
  for (const [code, next] of [
    ['format_opening_too_large', /Recadrer/],
    ['format_contact', /autre façon d’adapter/],
    ['format_no_room', /format plus grand/],
  ]) {
    const issue = operationIssue(
      JSON.stringify({ kind: 'worker_error', operation: 'preview_format', code, message: 'Refus précis' }),
    );
    assert.notEqual(issue.title, 'Opération interrompue');
    assert.match(issue.next, next);
    assert.match(issue.detail, /Refus précis/);
  }
});
test('availability failures remain distinct and do not request automatic solver substitution', () => {
  assert.equal(capabilityIssue('available', 'ok'), null);
  for (const reason of ['docker_unavailable', 'image_missing', 'native_linux_x86_required']) {
    const issue = capabilityIssue(reason, 'cause conservée');
    assert.equal(issue.detail, 'cause conservée');
    assert.ok(issue.next);
  }
  assert.notEqual(capabilityIssue('docker_unavailable', '').title, capabilityIssue('image_missing', '').title);
});
test('run diagnostics prioritize integrity and the verified execution state', () => {
  assert.equal(runIssue({ execution_status: 'completed' }), null);
  assert.match(runIssue({ execution_status: 'completed', read_error: 'Empreinte incorrecte' }).title, /refusée/);
  const issue = runIssue({
    execution_status: 'completed',
    data: { execution_status: 'timed_out', reason: 'Délai de 360 s' },
  });
  assert.equal(issue.title, 'Délai de calcul dépassé');
  assert.equal(issue.detail, 'Délai de 360 s');
  assert.equal(runIssue({ execution_status: 'failed' }).title, 'Calcul échoué');
  assert.equal(runIssue({ execution_status: 'cancelled' }).title, 'Calcul annulé');
  assert.equal(runIssue(null), null);
});
test('structured mechanical failures keep causes distinct and never override integrity or success', () => {
  const titles = {
    mesh_resource_limit: 'Maillage trop volumineux',
    mesh_quality_refused: 'Qualité du maillage insuffisante',
    solver_feature_unavailable: 'Méthode indisponible dans le solveur',
    solver_precision_refused: 'Précision du solveur insuffisante',
    solver_matrix_singular: 'Système de calcul presque singulier',
    solver_not_converged: 'Résolution sans convergence',
    supports_insufficient: 'Appuis insuffisants',
    panel_in_pieces: 'Panneau en plusieurs morceaux',
  };
  for (const [code, title] of Object.entries(titles)) {
    const data = {
      execution_status: 'failed',
      failure_diagnostic: { schema_version: 1, code, message: 'Cause mesurée', action: 'Examinez le cas' },
    };
    assert.equal(runIssue({ data }).title, title);
    assert.equal(runIssue({ data }).detail, 'Cause mesurée');
    assert.ok(runIssue({ data }).next);
    assert.equal(runIssue({ data }).recordedAction, 'Examinez le cas');
    assert.equal(runIssue({ data: { ...data, execution_status: 'completed' } }), null);
    assert.match(runIssue({ data, read_error: 'corrompu' }).title, /refusée/);
  }
  assert.equal(
    runIssue({ execution_status: 'failed', failure_diagnostic: { schema_version: 1, code: 'constructor' } }).title,
    'Calcul échoué',
  );
});

test('internal and transport errors guide verification without claiming rollback', () => {
  for (const code of ['internal', 'worker_terminated', 'worker_io', 'worker_protocol']) {
    const issue = operationIssue(
      JSON.stringify({ kind: 'worker_error', code, operation: 'analyze', message: 'Opération interrompue' }),
    );
    assert.match(issue.next, /Rouvrez le projet/);
    assert.doesNotMatch(issue.consequence, /nouvelle géométrie contrôlée|restauré|annulé/);
    assert.equal(issue.detail, 'Opération interrompue');
  }
});

test('an Error wrapping a worker envelope keeps its code and action metadata', () => {
  const error = new Error(
    JSON.stringify({
      kind: 'worker_error',
      code: 'worker_cancel',
      operation: 'cancel',
      message: 'request_id is obsolete',
    }),
  );
  const issue = operationIssue(error);
  assert.equal(issue.title, 'Annulation non confirmée');
  assert.equal(issue.code, 'worker_cancel');
  assert.equal(issue.operation, 'cancel');
  assert.equal(issue.detail, 'request_id is obsolete');
  assert.doesNotMatch(issue.next, /request_id/);
});

test('cancellation of a write never masquerades as a completed calculation or a rollback', () => {
  const issue = operationIssue({
    kind: 'worker_error',
    code: 'cancelled',
    operation: 'apply_correction',
    message: 'Signal reçu après publication possible.',
  });
  assert.equal(issue.title, 'Action interrompue');
  assert.match(issue.next, /Rouvrez/);
  assert.doesNotMatch(issue.consequence, /pas démarré|annulée|restauré|calcul/);
  assert.equal(issue.detail, 'Signal reçu après publication possible.');
});

test('a cancelled analysis stays unconfirmed: the signal can follow the new revision', () => {
  // analyze_project writes revisions/<id> then project.json; the interruption can land after either.
  const issue = operationIssue({
    kind: 'worker_error',
    code: 'cancelled',
    operation: 'analyze',
    message: 'Opération annulée',
  });
  assert.equal(issue.title, 'Action interrompue');
  assert.match(issue.consequence, /pas confirmé/);
  assert.doesNotMatch(issue.title, /annulée/);
});

test('typed contract errors keep the default protocol code for direct rendering', () => {
  const issue = operationIssue(
    new WorkerContractError({ operation: 'preview_correction', message: 'source_sha256 incompatible' }),
  );
  assert.equal(issue.code, 'worker_protocol');
  assert.equal(issue.title, 'Réponse incompatible');
  assert.match(issue.next, /Rouvrez/);
  assert.equal(issue.detail, 'source_sha256 incompatible');
});

test('legacy source-change errors give a file recovery action instead of contour advice', () => {
  const issue = operationIssue({
    kind: 'worker_error',
    code: null,
    operation: 'analyze',
    message: 'Source du projet modifiée : réimporter comme nouvelle variante',
  });
  assert.equal(issue.title, 'Source à vérifier');
  assert.match(issue.consequence, /absent ou a changé/);
  assert.match(issue.next, /Rétablissez.*vérifiez le projet/);
  assert.doesNotMatch(issue.next, /contours/);
  assert.equal(issue.detail, 'Source du projet modifiée : réimporter comme nouvelle variante');
});

test('a refused finding repair shows its reason, not a generic interruption', () => {
  // Recette 2.4: the refusal read « Opération interrompue … rouvrez le projet ».
  const reason = 'Ce constat ne se corrige pas en modifiant le dessin.';
  const issue = operationIssue(
    JSON.stringify({ kind: 'worker_error', code: 'finding_repair', message: reason, operation: 'repair_finding' }),
  );
  assert.equal(issue.title, 'Aucune correction automatique');
  assert.equal(issue.consequence, 'Le dessin est inchangé.');
  assert.equal(issue.next, reason);
});

test('a refused reinforcement search or junction shows its reason, not a generic interruption', () => {
  // Recette 2.4: the search on the bamboo ended on « Opération interrompue … rouvrez le projet ».
  const reason =
    'Aucun renfort candidat ne réduit la flèche d’au moins 2 % (0.0910 mm au départ) et aucun constat de découpe n’est corrigeable.';
  for (const operation of ['search_reinforcements', 'propose_junction_variants', 'propose_correction']) {
    // The worker sends no code; the typed transport then supplies `input` (seen in the app).
    for (const code of [null, 'input']) {
      const issue = operationIssue(JSON.stringify({ kind: 'worker_error', code, message: reason, operation }));
      assert.equal(issue.title, 'Aucune proposition', `${operation} ${code}`);
      assert.equal(issue.consequence, 'Le dessin est inchangé.');
      assert.equal(issue.next, reason);
    }
  }
  // An internal failure keeps the cautious message: its outcome is not known.
  const internal = operationIssue(
    JSON.stringify({ kind: 'worker_error', code: 'internal', message: 'x', operation: 'search_reinforcements' }),
  );
  assert.notEqual(internal.title, 'Aucune proposition');
  // A mutation refused without a code is not described as harmless.
  const mutation = operationIssue(
    JSON.stringify({ kind: 'worker_error', code: null, message: 'x', operation: 'calculate' }),
  );
  assert.notEqual(mutation.title, 'Aucune proposition');
});

test('a search refused for lack of memory keeps the figures of the worker in the message', () => {
  const message = 'Mémoire libre insuffisante pour ce calcul : il demande environ 4,5 Go, 2,0 Go sont libres.';
  const issue = operationIssue(
    JSON.stringify({ kind: 'worker_error', code: 'search_memory', message, operation: 'search_reinforcements' }),
  );
  assert.equal(issue.title, 'Mémoire libre insuffisante');
  assert.equal(issue.consequence, 'Le dessin est inchangé.');
  assert.equal(issue.next, message);
});

test('a refused coupon photo shows the reason given by the worker', () => {
  const message = 'Cette photo est déjà jointe à ce coupon.';
  const issue = operationIssue(
    JSON.stringify({ kind: 'worker_error', code: 'coupon_photo', message, operation: 'add_coupon_photo' }),
  );
  assert.equal(issue.title, 'Photo du coupon');
  assert.equal(issue.next, message);
});

test('an abandoned search says the drawing is unchanged and what a new launch will reuse', () => {
  const issue = operationIssue(
    JSON.stringify({
      kind: 'worker_error',
      code: 'cancelled',
      message: 'Opération annulée',
      operation: 'search_reinforcements',
    }),
  );
  assert.equal(issue.title, 'Recherche arrêtée');
  assert.equal(issue.consequence, 'Le dessin est inchangé.');
  assert.match(issue.next, /repris si vous relancez/);
});
