import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { Effect, Schema } from 'effect';
import {
  RequestContracts,
  ResponseContracts,
  WorkerProgress,
  decodeWorkerPayload,
  decodeWorkerResponse,
} from '../src/services/workerContracts.ts';
import { ProjectFile } from '../src/services/contracts/project.ts';
import { WorkerContractError } from '../src/services/workerErrors.ts';
import { createEffectWorkerTransport } from '../src/services/workerService.ts';

const repository = fileURLToPath(new URL('../../', import.meta.url));
const corpus = JSON.parse(
  execFileSync(
    process.env.ACIER_CORTEN_BASE_PYTHON || repository + '.venv/bin/python',
    [repository + 'desktop/scripts/worker-contract-corpus.py'],
    { cwd: repository, maxBuffer: 20 * 1024 * 1024 },
  ).toString(),
);
const inventory = JSON.parse(
  execFileSync(
    process.env.ACIER_CORTEN_BASE_PYTHON || repository + '.venv/bin/python',
    ['-I', repository + 'desktop/scripts/worker-operation-inventory.py'],
    { encoding: 'utf8' },
  ),
);
const preview = JSON.parse(readFileSync(new URL('../public/preview-project.json', import.meta.url)));
const variants = JSON.parse(readFileSync(new URL('../public/preview-variants.json', import.meta.url)));

test('Operation contracts cover the real dispatcher; 126 operations decode real responses without JSON changes', async () => {
  assert.deepEqual(Object.keys(RequestContracts).sort(), inventory.operations);
  assert.deepEqual(Object.keys(ResponseContracts).sort(), inventory.operations);
  assert.equal(new Set(corpus.records.map((row) => row.request.operation)).size, 126);
  for (const { request, response, progress } of corpus.records) {
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request, request.operation + ': request');
    assert.deepEqual(
      await Effect.runPromise(decodeWorkerResponse(response, request.operation)),
      response,
      request.operation + ': response',
    );
    for (const event of progress) assert.deepEqual(Schema.decodeUnknownSync(WorkerProgress)(event), event);
  }
  // The remaining operations can read or start numerical work. Validate their
  // requests without launching a solver or inventing successful calculations.
  const left = { path: '/a', run_id: 'run-a', signature: 'a'.repeat(64) },
    right = { ...left, path: '/b', run_id: 'run-b' };
  for (const request of [
    { operation: 'calculate', path: '/a', panel: 1, solver: 'aster', study: false },
    { operation: 'launch_variant_study', path: '/a', study: 'batch' },
    { operation: 'resume_variant_study', path: '/a', study: 'batch' },
    { operation: 'variant_view', path: '/a', study: 'batch', index: 1 },
    { operation: 'compare_project_results', left, right, with_views: false },
    { operation: 'export_project_comparison', left, right, destination: '/export' },
  ])
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
});

test('damaged receipt recovery decodes real choices and refuses contradictions before IPC', async () => {
  const record = corpus.records.find((row) => row.request.operation === 'inspect_project_creation_repair');
  assert.equal(record.response.repair.state, 'needed');
  assert.equal(record.response.repair.can_recover, true);
  const response = structuredClone(record.response);
  response.repair.can_recover = false;
  await assert.rejects(
    Effect.runPromise(decodeWorkerResponse(response, 'inspect_project_creation_repair')),
    WorkerContractError,
  );
  const library = corpus.records.find(
    (row) => row.request.operation === 'list_drafts' && row.response.unreadable_creations?.some((item) => item.repair),
  );
  assert.ok(library);
  assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(library.response, 'list_drafts')), library.response);
  const repair = corpus.records.find((row) => row.request.operation === 'resolve_project_creation_repair').request;
  const { project_copy, ...missingCopy } = repair;
  await assert.rejects(Effect.runPromise(decodeWorkerPayload(missingCopy)), WorkerContractError);
  await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...repair, mode: 'stop' })), WorkerContractError);
  await assert.rejects(
    Effect.runPromise(decodeWorkerPayload({ ...repair, expected_repair_context: 'expired' })),
    WorkerContractError,
  );
});

test('cutting examination and accepted API fixtures remain bound and never authorize export', async () => {
  const examined = corpus.records.find((row) => row.request.operation === 'examine_cutting_item');
  const accepted = corpus.records.find((row) => row.request.operation === 'accept_cutting_review');
  assert.ok(examined && accepted);
  assert.equal(accepted.response.cutting_review.status, 'accepted');
  assert.equal(accepted.response.cutting_review.authorizes_export, false);
  for (const mutate of [
    (review) => {
      review.authorizes_export = true;
    },
    (review) => {
      review.can_accept = true;
    },
    (review) => {
      review.items.push(structuredClone(review.items[0]));
    },
    (review) => {
      review.journal_id = 'foreign';
    },
    (review) => {
      review.epoch = true;
    },
    (review) => {
      review.decision = null;
    },
  ]) {
    const value = structuredClone(accepted.response);
    mutate(value.cutting_review);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(value, 'accept_cutting_review')), WorkerContractError);
  }
  const value = structuredClone(accepted.response);
  value.project.cutting_review_history[0].decision.authorizes_export = true;
  await assert.rejects(Effect.runPromise(decodeWorkerResponse(value, 'accept_cutting_review')), WorkerContractError);
});

test('cutting mutations reject incomplete review bindings and nonboolean examination before IPC', async () => {
  const row = corpus.records.find((row) => row.request.operation === 'examine_cutting_item');
  for (const mutate of [
    (request) => {
      delete request.review_context_sha256;
    },
    (request) => {
      request.review_epoch = -1;
    },
    (request) => {
      request.examined = 1;
    },
    (request) => {
      request.item_ids = [];
    },
    (request) => {
      request.item_ids = [request.item_ids[0], request.item_ids[0]];
    },
    (request) => {
      request.review_context_sha256 = 'unknown';
    },
  ]) {
    const request = structuredClone(row.request);
    mutate(request);
    await assert.rejects(Effect.runPromise(decodeWorkerPayload(request)), WorkerContractError);
  }
});

test('real project journal bindings remain lossless and reject incompatible epochs and identities', async () => {
  const row = corpus.records.find((row) => row.response.project?.review_journal);
  assert.ok(row);
  assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(row.response, row.request.operation)), row.response);
  const changes = [
    (binding) => {
      binding.schema_version = 2;
    },
    (binding) => {
      binding.journal_id = 'unknown';
    },
    (binding) => {
      delete binding.transaction_id;
    },
    (binding) => {
      binding.intent_sequence = 0;
    },
    (binding) => {
      binding.epochs.cutting = true;
    },
    (binding) => {
      binding.epochs.dossier = Number.MAX_SAFE_INTEGER + 1;
    },
    (binding) => {
      binding.extra = 'unknown';
    },
  ];
  for (const change of changes) {
    const response = structuredClone(row.response);
    change(response.project.review_journal);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(response, row.request.operation)), WorkerContractError);
  }
});

test('restoration and workshop save carry fresh review bindings rather than an inferred approval', async () => {
  const restoration = corpus.records.find((row) => row.request.operation === 'restore_project');
  const profile = corpus.records.find((row) => row.request.operation === 'save_workshop_profile');
  assert.ok(restoration && profile);
  assert.equal(restoration.response.review_status, 'revalidation_required');
  assert.equal(profile.response.project_snapshot.path, profile.request.path);
  for (const [row, change] of [
    [
      restoration,
      (r) => {
        delete r.review_epochs;
      },
    ],
    [
      restoration,
      (r) => {
        r.review_status = 'approved';
      },
    ],
    [
      profile,
      (r) => {
        delete r.project_snapshot;
      },
    ],
    [
      profile,
      (r) => {
        r.project_snapshot.project.review_journal.epochs.dossier = true;
      },
    ],
  ]) {
    const response = structuredClone(row.response);
    change(response);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(response, row.request.operation)), WorkerContractError);
  }
});

test('recorded numerical examples retain their results, 3D faces, envelopes and variant contexts', async () => {
  // Existing repository examples are solver results recorded before this test.
  // This check establishes contract compatibility, not physical qualification.
  for (const snapshot of [preview, variants])
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(snapshot, 'open_project')), snapshot);
  for (const value of Object.values(preview.preview_3d))
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(value, 'view_3d')), value);
  for (const value of Object.values(variants.preview_variant_views))
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(value, 'variant_view')), value);
  for (const value of Object.values(variants.preview_variant_comparisons))
    assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(value, 'variant_comparison')), value);
});

test('future statuses, schema versions, wrong units, non-finite values and incomplete files fail closed', async () => {
  const altered = (change) => {
    const copy = structuredClone(preview);
    change(copy);
    return copy;
  };
  for (const input of [
    altered((d) => {
      delete d.project.source.sha256;
    }),
    altered((d) => {
      d.project.schema_version = 2;
    }),
    altered((d) => {
      d.runs[0].execution_status = 'future_success';
    }),
    altered((d) => {
      d.runs[0].results.units = 'm,kN,Pa,s';
    }),
    altered((d) => {
      d.runs[0].data.case.units = 'm,kN,Pa,s';
    }),
    altered((d) => {
      d.runs[0].results.max_von_mises_MPa = NaN;
    }),
    altered((d) => {
      d.panels[0].geometry_status = 'safe';
    }),
    altered((d) => {
      d.project.settings.panel_width_mm = Infinity;
    }),
  ])
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(input, 'open_project')), WorkerContractError);
  const result = structuredClone(Object.values(preview.preview_3d).find((v) => v.kind === 'result'));
  result.stress.units = 'Pa';
  await assert.rejects(Effect.runPromise(decodeWorkerResponse(result, 'view_3d')), WorkerContractError);
  result.stress.units = 'MPa';
  result.triangles[0][0] = result.positions_mm.length;
  await assert.rejects(Effect.runPromise(decodeWorkerResponse(result, 'view_3d')), WorkerContractError);
  assert.throws(() => Schema.decodeUnknownSync(ProjectFile)({ ...preview.project, kind: 'OtherProject' }));
  assert.throws(() => Schema.decodeUnknownSync(WorkerProgress)({ stage: 'unknown-stage', message: 'ok' }));
});

test('invalid requests never reach IPC; incomplete editing values can be saved but cannot be configured', async () => {
  let calls = 0;
  const transport = createEffectWorkerTransport(
    {
      request: async () => {
        calls++;
        return {};
      },
      listen: async () => () => {},
      cancel: async () => {},
    },
    () => {},
  );
  transport.mount();
  try {
    const draft = corpus.records.find((row) => row.request.operation === 'save_settings_draft').request;
    assert.equal(draft.values.settings.thickness_mm, null);
    assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(draft)), draft);
    for (const invalid of [
      { operation: 'unknown_operation' },
      { operation: 'analyze' },
      { operation: 'open_project', path: '/a', misspelled_option: true },
      { operation: 'configure', path: draft.path, ...draft.values },
      { operation: 'calculate', path: '/a', panel: 1, solver: 'future_solver' },
      { operation: 'preview_correction', path: '/a', panel: 1, correction: 'bridge', parameters: { center: [1, 1] } },
      { operation: 'create_variant_study', path: '/a', panel: 1, solver: 'aster', mode: 'run', thicknesses: [1, 1] },
    ])
      await assert.rejects(transport.request(invalid), WorkerContractError);
    assert.equal(calls, 0);
  } finally {
    transport.dispose();
  }
});

test('exports require their own proof and never accept an arbitrary JSON success object', async () => {
  for (const operation of [
    'export_panel_dxf',
    'export_cutting_package',
    'export_project_comparison',
    'export_variant_study',
  ])
    await assert.rejects(Effect.runPromise(decodeWorkerResponse({ success: true }, operation)), WorkerContractError);
  const recipe = corpus.records.find((row) => row.request.operation === 'adopt_recipe').response;
  const future = structuredClone(recipe);
  future.recipe.steps[0].version = 2;
  await assert.rejects(Effect.runPromise(decodeWorkerResponse(future, 'adopt_recipe')), WorkerContractError);
  const marked = structuredClone(recipe);
  marked.recipe = { id: recipe.recipe.id, status: 'future', reason: 'Version conservée' };
  assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(marked, 'open_project')), marked);
});

test('comparison response families decode descriptive fixtures and reject invented qualification', async () => {
  // Presentation fixture only: values are copied from recorded examples; this
  // does not represent a newly exported package or a solver execution.
  const rows = preview.runs.slice(0, 2).map((run) => ({
    id: run.id,
    panel: run.panel,
    revision: run.revision,
    solver: run.solver,
    study: run.study,
    created_utc: run.created_utc,
    execution_status: run.execution_status,
    numerical_status: run.numerical_status,
    qualification_status: 'not_evaluated',
    usable: true,
    reason: null,
    signature: 'a'.repeat(64),
    case: run.data.case,
    thickness_mm: run.data.case.thickness_mm,
    stress_method: run.results.stress_method,
    current: run.current,
    metrics: Object.fromEntries(
      ['mass_kg', 'max_displacement_mm', 'min_uz_mm', 'max_uz_mm', 'max_von_mises_MPa'].map((k) => [k, run.results[k]]),
    ),
  }));
  const comparison = {
    schema_version: 1,
    kind: 'ProjectResultComparison',
    results: rows,
    compatible: false,
    differences: ['Présentation de deux résultats enregistrés'],
    delta_b_minus_a: null,
    views: null,
    view_reasons: [],
    shared_stress_max_MPa: null,
    qualification_status: 'not_evaluated',
    policy: 'Fixture de contrat',
  };
  assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(comparison, 'compare_project_results')), comparison);
  const exported = {
    package: '/fixture',
    report_path: '/fixture/index.html',
    inspection: {
      status: 'verified',
      kind: 'ProjectComparisonPackage',
      compatible: false,
      calculations: 2,
      files: 10,
      qualification_status: 'not_evaluated',
      purpose: 'review_only_not_approved_for_manufacturing',
    },
  };
  assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(exported, 'export_project_comparison')), exported);
  await assert.rejects(
    Effect.runPromise(
      decodeWorkerResponse({ ...comparison, qualification_status: 'approved' }, 'compare_project_results'),
    ),
    WorkerContractError,
  );
});

test('interrupted native commands decode recovery choices and reject malformed flags', async () => {
  const row = corpus.records.find((row) => row.response.pending_command);
  assert.ok(row);
  assert.equal(row.request.operation, 'open_project');
  assert.equal(row.response.pending_command.publication_pending, false);
  await Effect.runPromise(decodeWorkerResponse(row.response, 'open_project'));
  for (const update of [{ can_finish: 'yes' }, { publication_pending: 1 }, { request_id: 'bad id' }]) {
    const value = structuredClone(row.response);
    Object.assign(value.pending_command, update);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(value, 'open_project')));
  }
  assert.deepEqual(
    await Effect.runPromise(
      decodeWorkerPayload({
        operation: 'resolve_command',
        path: '/owned',
        command_id: 'request-owned',
        mode: 'finish',
      }),
    ),
    { operation: 'resolve_command', path: '/owned', command_id: 'request-owned', mode: 'finish' },
  );
  await assert.rejects(
    Effect.runPromise(
      decodeWorkerPayload({ operation: 'resolve_command', path: '/owned', command_id: 'request-owned', mode: 'rerun' }),
    ),
  );
});

test('journal repair contracts expose explicit copies and reject invalid choices or contexts', async () => {
  const row = corpus.records.find((row) => row.request.operation === 'inspect_journal_recovery');
  assert.ok(row?.response.recovery);
  assert.equal(row.response.recovery.state, 'needed');
  for (const update of [{ state: 'automatic' }, { can_current: 'yes' }, { context_sha256: 'bad' }]) {
    const value = structuredClone(row.response);
    Object.assign(value.recovery, update);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(value, 'inspect_journal_recovery')));
  }
  const request = {
    operation: 'repair_journal',
    path: '/owned',
    expected_repair_context: row.response.recovery.context_sha256,
    project_copy: 'previous',
  };
  assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(request)), request);
  await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...request, project_copy: 'automatic' })));
  await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...request, expected_repair_context: 'bad' })));
});

test('creation receipts expose explicit finish and preservation choices without a rerun mode', async () => {
  const row = corpus.records.find((row) => row.request.operation === 'inspect_project_creation');
  assert.equal(row.response.creation.state, 'prepared');
  assert.equal(row.response.creation.can_finish, true);
  for (const update of [
    { state: 'automatic' },
    { can_finish: 'yes' },
    { context_sha256: 'bad' },
    { operation: 'calculate' },
  ]) {
    const changed = structuredClone(row.response);
    Object.assign(changed.creation, update);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(changed, 'inspect_project_creation')));
  }
  const body = {
    operation: 'resolve_project_creation',
    path: row.response.path,
    expected_creation_context: row.response.creation.context_sha256,
    mode: 'finish',
  };
  assert.deepEqual(await Effect.runPromise(decodeWorkerPayload(body)), body);
  await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...body, mode: 'rerun' })));
  const abandoned = { path: row.response.path, state: 'abandoned' };
  assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(abandoned, 'resolve_project_creation')), abandoned);
});

test('the library decodes real managed preparations and rejects inconsistent recovery choices', async () => {
  const row = corpus.records.find(
    (row) => row.request.operation === 'list_drafts' && row.response.pending_creations?.length,
  );
  assert.ok(row);
  const offer = row.response.pending_creations[0];
  assert.equal(offer.creation.operation, 'create_motif_draft');
  assert.equal(offer.creation.state, 'prepared');
  assert.equal(offer.creation.can_finish, true);
  assert.deepEqual(await Effect.runPromise(decodeWorkerResponse(row.response, 'list_drafts')), row.response);
  for (const update of [
    { can_finish: 'yes' },
    { state: 'published' },
    { state: 'pending' },
    { context_sha256: 'bad' },
  ]) {
    const changed = structuredClone(row.response);
    Object.assign(changed.pending_creations[0].creation, update);
    await assert.rejects(Effect.runPromise(decodeWorkerResponse(changed, 'list_drafts')));
  }
  const native = corpus.records.filter((row) =>
    ['create_motif_draft', 'create_generated_svg_draft', 'duplicate_project'].includes(row.request.operation),
  );
  for (const operation of ['create_motif_draft', 'create_generated_svg_draft', 'duplicate_project']) {
    assert.ok(
      native.some(
        (row) => row.request.operation === operation && row.response.path.includes('.project-creations') === false,
      ),
    );
  }
});

test('modal display decodes three normalized fields bound to the indexed mesh', async () => {
  const mesh = {
    status: 'completed',
    panel: 1,
    run_id: 'static',
    revision_id: 'rev',
    qualification: 'experimental',
    convergence: 'single_mesh',
    factors: [2, 5, 6],
    points_mm: [
      [0, 0],
      [1, 0],
      [0, 1],
    ],
    triangles: [[0, 1, 2]],
    normal_modes: [
      [0, -1, 0],
      [0, 0, 1],
      [1, 0, 0],
    ],
  };
  const decode = (value) => Effect.runPromise(decodeWorkerResponse(value, 'stability_modes'));
  assert.deepEqual(await decode(mesh), mesh);
  for (const patch of [
    { factors: [2, -1, 5] },
    { factors: [2, 5] },
    { triangles: [[0, 1, 3]] },
    { normal_modes: [[1], [0, 1, 0], [1, 0, 0]] },
    { normal_modes: [[0, 0, 0], ...mesh.normal_modes.slice(1)] },
  ])
    await assert.rejects(decode({ ...mesh, ...patch }), WorkerContractError);
});

test('multi-mesh modes require ordered refinements and evidence for the reported convergence', async () => {
  const mesh = {
    status: 'completed',
    panel: 1,
    run_id: 'static',
    revision_id: 'rev',
    qualification: 'experimental',
    convergence: 'converged',
    factors: [2, 5, 6],
    points_mm: [
      [0, 0],
      [1, 0],
      [0, 1],
    ],
    triangles: [[0, 1, 2]],
    normal_modes: [
      [0, -1, 0],
      [0, 0, 1],
      [1, 0, 0],
    ],
    factor_tolerance: 0.05,
    minimum_mac: 0.95,
  };
  const decode = (value) => Effect.runPromise(decodeWorkerResponse(value, 'stability_modes'));
  const comparisons = Array(3).fill({ change: 0.01, mac: 0.99, passed: true });
  const levels = [4, 2, 1].map((size_mm, i) => ({
    triangles: 4 ** (i + 1),
    size_mm,
    local_size_mm: null,
    factors: mesh.factors,
    source_mesh_sha256: 'a'.repeat(64),
    study_sha256: 'b'.repeat(64),
    ...(i ? { comparisons } : {}),
  }));
  assert.deepEqual((await decode({ ...mesh, levels })).levels, levels);
  await assert.rejects(decode(mesh));
  await assert.rejects(decode({ ...mesh, levels: levels.slice().reverse() }));
  await assert.rejects(decode({ ...mesh, levels, convergence: 'not_converged' }));
  const failed = [
    ...levels.slice(0, 2),
    { ...levels[2], comparisons: Array(3).fill({ change: 0.01, mac: null, passed: false }) },
  ];
  await assert.rejects(decode({ ...mesh, levels: failed }));
  assert.equal((await decode({ ...mesh, levels: failed, convergence: 'not_converged' })).convergence, 'not_converged');
});

test('elastic cycle requires ordered meshes, balanced load and unload, and a consistent verdict', async () => {
  const { cases } = JSON.parse(readFileSync(repository + 'benchmarks/claustras-oxymax/cycle-multimaillage.json'));
  const decode = (value) => Effect.runPromise(decodeWorkerResponse(value, 'stability_cycle'));
  for (const sample of cases) {
    const report = { ...sample, status: 'completed', panel: 1, revision_id: 'current', run_id: 'static' };
    assert.equal((await decode(report)).convergence, 'converged');
    await assert.rejects(decode({ ...report, convergence: 'not_converged' }));
    await assert.rejects(decode({ ...report, levels: [...report.levels].reverse() }));
    const unbalanced = structuredClone(report);
    unbalanced.levels[1].phases.unloaded.force_balanced = false;
    await assert.rejects(decode(unbalanced));
    const failed = structuredClone(report);
    failed.levels.at(-1).comparisons.unloaded.vector_error_mm = 1;
    await assert.rejects(decode(failed));
    failed.levels.at(-1).comparisons.unloaded.passed = false;
    assert.equal((await decode({ ...failed, convergence: 'not_converged' })).convergence, 'not_converged');
  }
});

test('stress evidence distinguishes displacement convergence, missing pairs and unstable peaks', async () => {
  const { cases } = JSON.parse(readFileSync(repository + 'benchmarks/claustras-oxymax/cycle-multimaillage.json'));
  const check = {
    peak_change_MPa: 0.2,
    field_rms_error_MPa: 0.01,
    peak_limit_MPa: 0.1,
    field_limit_MPa: 0.1,
    passed: false,
  };
  const peak = { peak_MPa: 2, element: 1, gauss_point: 9, element_center_mm: [10, 20] };
  const report = {
    ...cases[0],
    status: 'completed',
    panel: 1,
    revision_id: 'current',
    run_id: 'static',
    stress_convergence: 'not_converged',
  };
  const decode = () => Effect.runPromise(decodeWorkerResponse(report, 'stability_cycle'));
  for (const [i, row] of report.levels.entries()) {
    row.stress_peaks = { loaded: peak, unloaded: peak };
    if (i) row.stress_checks = { loaded: check, unloaded: { ...check, peak_change_MPa: 0, passed: true } };
  }
  assert.equal((await decode()).stress_convergence, 'not_converged');
  report.stress_convergence = 'converged';
  await assert.rejects(decode());
  check.peak_change_MPa = 0;
  check.passed = true;
  assert.equal((await decode()).stress_convergence, 'converged');
  report.levels[1].stress_checks = null;
  await assert.rejects(decode());
  report.stress_convergence = 'not_evaluated';
  assert.equal((await decode()).stress_convergence, 'not_evaluated');
});
test('an option left undefined is absent, as it is once sent', async () => {
  // « Relier les îlots » asks without a width: the check refused the whole request as « Format refusé ».
  const request = { operation: 'suggest_bridges', path: '/projet', panel: 1, expected_revision: 'revision-1' };
  const sent = await Effect.runPromise(decodeWorkerPayload({ ...request, width_mm: undefined }));
  assert.deepEqual(sent, request);
  assert.equal('width_mm' in sent, false);
  await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...request, width_mm: NaN })), WorkerContractError);
  await assert.rejects(Effect.runPromise(decodeWorkerPayload({ ...request, panel: undefined })), WorkerContractError);
});
