import './sourceLoader.mjs';
import assert from 'node:assert/strict';
const { test } = await import('node:test');
const { createProjectActions, saveOnceCopied } = await import('../src/hooks/useProjectActions.ts');
import { snapshot, points } from './modelFixture.mjs';
function fixture(overrides = {}, responses = []) {
  const data = snapshot(),
    calls = [],
    dialogs = [],
    state = { error: '', messages: [], points: { ...points } };
  const deps = {
    native: true,
    busy: false,
    data,
    config: structuredClone(data.project),
    unsaved: false,
    unconfirmedProject: false,
    mode: 'geometry',
    view: '2d',
    runChoice: 'geometry',
    panel: 2,
    panelRuns: [],
    solver: 'calculix',
    study: false,
    correction: 'bridge',
    points,
    contourTolerance: 0.2,
    protectedZones: [],
    proposal: null,
    livePreview: null,
    quantityDraft: null,
    proportions: null,
    parsedIssue: null,
    beginSelection: () => ({}),
    selectionMatches: () => true,
    adopt: () => true,
    goStep: (value) => (state.step = value),
    onAbandon: () => (state.abandoned = (state.abandoned ?? 0) + 1),
    perform: async (payload) => {
      calls.push(payload);
      return responses.shift();
    },
    ...overrides,
  };
  for (const key of [
    'Config',
    'Unsaved',
    'Error',
    'Messages',
    'RecoveryPath',
    'Mode',
    'View',
    'RunChoice',
    'Correction',
    'Points',
    'Proposal',
    'ShowProposal',
    'LivePreview',
    'Finding',
    'CorrectionsOpen',
    'MotifsOpen',
    'FramingOpen',
    'ImportPreviewOpen',
    'VariantDialog',
  ])
    deps['set' + key] = (value) => {
      const field = key[0].toLowerCase() + key.slice(1);
      state[field] = typeof value === 'function' ? value(state[field]) : value;
    };
  const library = {
    projectsFolder: '/projects',
    drafts: [],
    preparations: [],
    unreadableCreations: [],
    setProjectsFolder() {},
    setDrafts() {},
    setPreparations() {},
    setUnreadableCreations() {},
  };
  const service = {
    open: async (options) => {
      dialogs.push(options);
      return '/chosen';
    },
    saveDialog: async (options) => {
      dialogs.push(options);
      return '/export.zip';
    },
    documentsDir: async () => '/documents',
    loadDemoProject: async () => data,
    preferencesStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  };
  return { deps, calls, dialogs, state, service, make: () => createProjectActions(deps, library, service) };
}
test('recording sends the editable settings and abandoning restores an independent saved copy', async () => {
  const f = fixture();
  f.deps.config.settings.thickness_mm = 7;
  await f.make().save();
  assert.equal(f.calls[0].operation, 'configure');
  assert.equal(f.calls[0].settings.thickness_mm, 7);
  f.make().abandon();
  assert.equal(f.state.config.settings.thickness_mm, 3);
  assert.equal(f.state.unsaved, false);
  assert.equal(f.state.abandoned, 1);
  f.state.config.settings.thickness_mm = 99;
  assert.equal(f.deps.data.project.settings.thickness_mm, 3);
});
test('saving asked during the recovery copy sends what the entry holds once it is written', async () => {
  const asked = async (change) => {
    const f = fixture();
    let written;
    const copy = new Promise((resolve) => (written = resolve));
    f.deps.config.settings.thickness_mm = 7;
    f.deps.unsaved = true;
    const entry = () => ({ path: f.deps.data.path, unsaved: f.deps.unsaved, save: f.make().save });
    const saves = [saveOnceCopied(() => copy, entry)];
    await Promise.resolve();
    assert.equal(f.calls.length, 0);
    change(f.deps);
    written();
    await Promise.all(saves);
    return f.calls;
  };
  const calls = await asked((deps) => (deps.config.settings.thickness_mm = 8));
  assert.deepEqual(
    calls.map((call) => [call.operation, call.settings.thickness_mm]),
    [['configure', 8]],
  );
  assert.deepEqual(await asked((deps) => (deps.unsaved = false)), []);
  assert.deepEqual(await asked((deps) => (deps.data = { ...deps.data, path: '/other' })), []);
});
test('unsaved guards stop actions before either a worker call or a native dialog', async () => {
  for (const [name, args] of [
    ['analyze', []],
    ['calculate', []],
    ['exportPanel', ['dxf']],
    ['prepareBridge', []],
    ['prepareBridges', []],
    ['backupProject', []],
    ['restoreProject', []],
    ['duplicateProject', ['variant']],
    ['create', []],
    ['create', [undefined, '/drop/motif.svg']],
    ['openProject', []],
    ['startMotif', ['id', {}]],
    ['resumeDraft', ['/draft']],
    ['createGenerated', ['<svg/>', {}, 'idea']],
    ['exportCuttingPackage', []],
  ]) {
    const f = fixture({ unsaved: true });
    await f.make()[name](...args);
    assert.equal(f.calls.length, 0, name);
    assert.equal(f.dialogs.length, 0, name);
    assert.match(f.state.error, /Enregistrez/, name);
  }
});
test('analysis uses the selected project and failed calculations preserve the current view', async () => {
  const f = fixture({}, [{}, undefined]);
  await f.make().analyze();
  assert.deepEqual(f.calls[0], { operation: 'analyze', path: f.deps.data.path });
  await f.make().calculate();
  assert.equal(f.state.view, undefined);
  assert.equal(f.state.runChoice, undefined);
});
test('completed calculations open their own 3D result; interrupted attempts keep the previous map', async () => {
  for (const status of ['completed', 'cancelled', 'failed']) {
    const f = fixture({}, [
      {
        runs: [
          { id: 'other', panel: 1, execution_status: 'completed', results: {} },
          { id: 'new', panel: 2, execution_status: status, ...(status === 'completed' ? { results: {} } : {}) },
        ],
      },
    ]);
    await f.make().calculate();
    assert.deepEqual(f.calls[0], {
      operation: 'calculate',
      path: f.deps.data.path,
      panel: 2,
      solver: 'calculix',
      study: false,
    });
    assert.equal(f.state.mode, 'results');
    assert.equal(f.state.view, status === 'completed' ? '3d' : '2d');
    assert.equal(f.state.runChoice, status === 'completed' ? 'new' : 'geometry');
  }
});
test('panel export carries the captured revision and selected panel and keeps review qualification', async () => {
  const f = fixture({}, [{ panel: 2, file: '/panel.dxf', findings: [{}] }]);
  await f.make().exportPanel('dxf');
  assert.deepEqual(f.calls[0], {
    operation: 'export_panel_dxf',
    path: f.deps.data.path,
    panel: 2,
    destination: '/export.zip',
    expected_revision: f.deps.data.project.active_revision,
  });
  assert.match(f.state.messages[0], /Revue atelier à confirmer/);
  for (const override of [{ proposal: {} }, { livePreview: {} }]) {
    const blocked = fixture(override);
    await blocked.make().exportPanel('svg');
    assert.equal(blocked.calls.length + blocked.dialogs.length, 0);
  }
});
test('the STEP export names its purpose and sends the cutter back to the DXF', async () => {
  const f = fixture({}, [{ panel: 2, file: '/panel.step', findings: [] }]);
  await f.make().exportPanel('step');
  assert.equal(f.calls[0].operation, 'export_panel_step');
  assert.match(f.state.messages[0], /assemblage 3D ; découper avec le DXF/);
  assert.doesNotMatch(f.state.messages[0], /Revue atelier/);
});
test('panel export without a reread revision or a checked DXF stops before opening a destination', async () => {
  const noRevision = fixture();
  noRevision.deps.data.project.active_revision = null;
  await noRevision.make().exportPanel('dxf');
  assert.equal(noRevision.dialogs.length + noRevision.calls.length, 0);
  assert.match(noRevision.state.error, /Analyse à refaire/);
  const unchecked = fixture();
  unchecked.deps.data.panels.find((p) => p.index === 2).dxf_roundtrip.passed = false;
  await unchecked.make().exportPanel('svg');
  assert.equal(unchecked.dialogs.length + unchecked.calls.length, 0);
  assert.match(unchecked.state.error, /Contours à vérifier/);
});
test('bridge preparation replaces a proposal and clears live preview and finding only after success', async () => {
  const response = { parameters: { start: [1, 2], end: [3, 4], width_mm: 9 } };
  const f = fixture({ proposal: { old: true } }, [response]);
  await f.make().prepareBridge([5, 6]);
  assert.equal(f.calls[0].expected_revision, f.deps.data.project.active_revision);
  assert.deepEqual(f.calls[0].center, [5, 6]);
  assert.equal(f.state.proposal, response);
  assert.equal(f.state.livePreview, null);
  assert.equal(f.state.finding, null);
  assert.equal(f.state.correctionsOpen, true);
  assert.equal(f.state.step, 'cutting');
  assert.deepEqual(f.state.points, { ...points, x: 1, y: 2, x2: 3, y2: 4, width: 9 });
  const failed = fixture({ proposal: response }, [undefined]);
  await failed.make().prepareBridge();
  assert.equal(failed.state.proposal, undefined);
  assert.equal(failed.deps.proposal, response);
});
test('correction previews preserve the old proposal on failure and send the right geometry parameters', async () => {
  const response = { preview_svg: '<svg/>' };
  const f = fixture({ correction: 'simplify_contours' }, [response]);
  await f.make().previewCorrection();
  assert.deepEqual(f.calls[0].parameters, { tolerance_mm: 0.2 });
  assert.equal(f.state.proposal, response);
  assert.equal(f.state.view, '2d');
  const failed = fixture({ proposal: response });
  await failed.make().previewCorrection();
  assert.equal(failed.state.proposal, undefined);
  assert.equal(failed.deps.proposal, response);
});
test('tracing the image again selects its tool and sends no parameter of another one', async () => {
  const response = { operation: 'retrace', preview_svg: '<svg/>' };
  const f = fixture({ correction: 'bridge', protectedZones: [[1, 2, 3, 4]] }, [response]);
  await f.make().prepareRetrace();
  assert.equal(f.calls[0].correction, 'retrace');
  assert.deepEqual(f.calls[0].parameters, {});
  assert.deepEqual(f.calls[0].preserved_zones, [[1, 2, 3, 4]]);
  assert.equal(f.state.correction, 'retrace');
  assert.equal(f.state.proposal, response);
  const unsaved = fixture({ unsaved: true });
  await unsaved.make().prepareRetrace();
  assert.equal(unsaved.calls.length, 0);
});
test('correction previews honor the unsaved guard, bridge groups included', async () => {
  for (const correction of ['bridge', 'simplify_contours', 'bridge_group']) {
    const f = fixture({ unsaved: true, correction });
    await f.make().previewCorrection();
    assert.equal(f.calls.length, 0, correction);
    assert.notEqual(f.state.error, '', correction);
  }
});
test('backups, restore then reopen and independent duplication retain their operation boundaries', async () => {
  const backup = fixture({}, [{ archive: '/backup', files: 5 }]);
  await backup.make().backupProject();
  assert.equal(backup.calls[0].operation, 'backup_project');
  assert.match(backup.state.messages[0], /5 fichiers/);
  const restore = fixture({}, [{ directory: '/restored' }, {}]);
  await restore.make().restoreProject();
  assert.equal(restore.calls[0].operation, 'restore_project');
  assert.match(restore.calls[0].destination, /^\/chosen\/Acier-restaure-\d+$/);
  assert.deepEqual(restore.calls[1], { operation: 'open_project', path: '/restored' });
  const duplicate = fixture({}, [{}]);
  await duplicate.make().duplicateProject('Independent variant');
  assert.deepEqual(duplicate.calls[0], {
    operation: 'duplicate_project',
    path: duplicate.deps.data.path,
    expected_updated_utc: duplicate.deps.data.project.updated_utc,
    name: 'Independent variant',
  });
  assert.equal(duplicate.state.variantDialog, false);
  assert.equal(duplicate.state.step, 'motif');
  assert.equal(duplicate.state.runChoice, '');
});
test('a kept composition becomes a project in the projects folder, never over an unsaved entry', async () => {
  const entry = { id: 'comp-0123456789ab', title: 'Bambou · graine 1' };
  const f = fixture({}, [{}]);
  await f.make().createFromComposition(entry);
  const { destination, ...request } = f.calls[0];
  assert.deepEqual(request, {
    operation: 'create_project_from_composition',
    entry_id: entry.id,
    title: entry.title,
  });
  assert.match(destination, /^\/projects\/Bambou · graine 1 \d{4}-\d\d-\d\d /);
  assert.equal(f.state.step, 'motif');
  assert.match(f.state.messages[0], /précédent est inchangé/);
  const refused = fixture({}, [undefined]);
  await refused.make().createFromComposition(entry);
  assert.equal(refused.state.step, undefined);
  for (const blocked of [{ unsaved: true }, { busy: true }, { native: false }]) {
    const g = fixture(blocked);
    await g.make().createFromComposition(entry);
    assert.equal(g.calls.length, 0, JSON.stringify(blocked));
  }
});
test('cancelled native dialogs launch nothing and rejected dialogs expose the error', async () => {
  for (const name of ['backupProject', 'restoreProject', 'exportPanel']) {
    const f = fixture();
    f.service.open = f.service.saveDialog = async () => null;
    await f.make()[name]('svg');
    assert.equal(f.calls.length, 0);
    f.service.open = f.service.saveDialog = async () => {
      throw Error('Destination unavailable');
    };
    await f.make()[name]('svg');
    assert.match(f.state.error, /Destination unavailable/);
  }
});

test('PNG import sends the selected brief and keeps the whole image at its intended size', async () => {
  const f = fixture({}, [{ input_metadata: { format: 'raster' }, original_image: 'data:image/png;base64,...' }]);
  f.service.open = async (options) => {
    assert.deepEqual(options.filters[0].extensions, ['png']);
    return '/images/ramures.png';
  };
  const { initialCuttingSpec } = await import('../src/cuttingPrompt.ts');
  const mask = { spec: initialCuttingSpec(), prompt: 'Métal noir', description: 'Ramures', target: 42, tolerance: 5 };
  assert.equal(await f.make().create(mask), true);
  assert.deepEqual(f.calls[0].image_brief, mask);
  assert.equal(f.calls[0].source, '/images/ramures.png');
  assert.equal(f.state.step, 'motif');
  assert.ok(!f.state.framingOpen);
});

test('dropped files use the selected source directly and pasted PNGs retain the brief', async () => {
  for (const ext of ['svg', 'dxf', 'png']) {
    const f = fixture({}, [{}]);
    assert.equal(await f.make().create(undefined, '/drop/motif.' + ext), true);
    assert.equal(f.calls[0].source, '/drop/motif.' + ext);
    assert.equal(f.dialogs.length, 0);
  }
  const f = fixture({}, [{}]);
  const mask = { prompt: 'Métal noir', target: 45 };
  await f.make().create(mask, '/cache/image.png');
  assert.deepEqual(f.calls[0].image_brief, mask);
  assert.equal(f.dialogs.length, 0);
});
test('the library lists the projects folder where imports are saved, chosen or by default', async () => {
  // Recette of 17 December 2026 (D22): an imported project was missing from "Vos projets".
  const f = fixture();
  assert.deepEqual(await f.make().libraryRequest(), { operation: 'list_drafts', folders: ['/projects'] });
  const library = {
    projectsFolder: '',
    drafts: [],
    preparations: [],
    unreadableCreations: [],
    setProjectsFolder() {},
    setDrafts() {},
    setPreparations() {},
    setUnreadableCreations() {},
  };
  const byDefault = createProjectActions(f.deps, library, f.service);
  assert.deepEqual(await byDefault.libraryRequest(), {
    operation: 'list_drafts',
    folders: ['/documents/Acier Corten'],
  });
  const missing = async () => {
    throw new Error('Dossier Documents introuvable');
  };
  const noDocuments = createProjectActions(f.deps, library, { ...f.service, documentsDir: missing });
  assert.deepEqual(await noDocuments.libraryRequest(), { operation: 'list_drafts' });
});
test('a one-click repair sends the protected zones of the open panel, and none when there are none', async () => {
  // Recette of 20 December 2026 (A1): without the zones, the engine bridged a protected leaf of the bamboo.
  const finding = { code: 'CUTOUT_NECK', position_mm: [121.5, 118.25] };
  const proposal = { finding_repair: { chosen: 'Pont', lifted: true } };
  const leaf = [115, 110, 25, 25];
  const protectedRepair = fixture({ protectedZones: [leaf] }, [proposal]);
  await protectedRepair.make().prepareRepair(finding);
  assert.deepEqual(protectedRepair.calls, [
    {
      operation: 'repair_finding',
      path: protectedRepair.deps.data.path,
      panel: 2,
      code: 'CUTOUT_NECK',
      position_mm: [121.5, 118.25],
      preserved_zones: [leaf],
    },
  ]);
  assert.equal(protectedRepair.state.proposal, proposal);
  const free = fixture({}, [proposal]);
  await free.make().prepareRepair(finding);
  assert.equal('preserved_zones' in free.calls[0], false);
  // A refusal leaves the screen as it was: no proposal, no step change.
  const refused = fixture({ protectedZones: [leaf] }, [undefined]);
  await refused.make().prepareRepair(finding);
  assert.equal(refused.state.proposal, undefined);
  assert.equal(refused.state.step, undefined);
});
test('A2: bridge, bridge_group, thicken and manual correction previews send active protected zones', async () => {
  const leaf = [115, 110, 25, 25];
  const bridgeResp = { parameters: { start: [10, 20], end: [30, 20], width_mm: 8 }, preserved_zones: [leaf] };
  const f1 = fixture({ protectedZones: [leaf] }, [bridgeResp]);
  await f1.make().prepareBridge([15, 20]);
  assert.deepEqual(f1.calls[0].preserved_zones, [leaf]);

  const groupResp = { parameters: { bridges: [{ start: [10, 20], end: [30, 20], width_mm: 8 }] }, preserved_zones: [leaf] };
  const f2 = fixture({ protectedZones: [leaf] }, [groupResp]);
  await f2.make().prepareBridges(8);
  assert.deepEqual(f2.calls[0].preserved_zones, [leaf]);

  const f3 = fixture({ protectedZones: [leaf] }, [{ id: 'proposal-1', preserved_zones: [leaf] }]);
  await f3.make().prepareThicken({ code: 'THIN_LIGAMENT', position_mm: [40, 50] });
  assert.deepEqual(f3.calls[0].preserved_zones, [leaf]);

  const f4 = fixture({ protectedZones: [leaf], correction: 'simplify_contours' }, [{ id: 'proposal-2', preserved_zones: [leaf] }]);
  await f4.make().previewCorrection();
  assert.deepEqual(f4.calls[0].preserved_zones, [leaf]);

  // Without zones, the field is omitted so requests stay minimal.
  const f5 = fixture({ protectedZones: [], correction: 'simplify_contours' }, [{ id: 'proposal-3' }]);
  await f5.make().previewCorrection();
  assert.equal('preserved_zones' in f5.calls[0], false);
});
