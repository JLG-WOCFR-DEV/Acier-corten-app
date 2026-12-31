import './sourceLoader.mjs';
import assert from 'node:assert/strict';
const { test } = await import('node:test');
const { isMissingProjectsFolderError, operationIssue } = await import('../src/actionableError.ts');
const { formatFindingsDelta } = await import('../src/comparisonDisplay.ts');
const { shellShortcut } = await import('../src/hooks/useShellCommands.ts');
const { createProjectActions } = await import('../src/hooks/useProjectActions.ts');

test('A4: formatFindingsDelta produces readable French wording instead of "constats -1"', () => {
  assert.equal(formatFindingsDelta(-1), '1 constat de moins');
  assert.equal(formatFindingsDelta(-3), '3 constats de moins');
  assert.equal(formatFindingsDelta(0), 'même nombre de constats');
  assert.equal(formatFindingsDelta(1), '1 constat de plus');
  assert.equal(formatFindingsDelta(2), '2 constats de plus');
});

test('A4: missing Documents folder surfaces its cause directly and resumes import without re-selecting the file', async () => {
  const raw = JSON.stringify({
    operation: 'documents_dir',
    code: 'native_shell',
    message: 'Dossier Documents introuvable. Choisissez le dossier des projets dans Paramètres.',
  });
  assert.equal(isMissingProjectsFolderError(raw), true);
  const issue = operationIssue(raw);
  assert.equal(issue.title, 'Dossier Documents introuvable');
  assert.match(issue.next, /Choisir un dossier/);

  const calls = [];
  let folder = '';
  let lastError = '';
  const pendingImport = { current: null };
  const store = new Map();
  const actions = createProjectActions(
    {
      native: true,
      busy: false,
      data: null,
      config: null,
      unsaved: false,
      unconfirmedProject: false,
      perform: async (payload) => {
        calls.push(payload);
        return { path: payload.path, project: {} };
      },
      beginSelection: () => ({ id: 1 }),
      selectionMatches: () => true,
      adopt: () => true,
      goStep: () => {},
      mode: 'geometry',
      view: '2d',
      runChoice: '',
      panel: 1,
      panelRuns: [],
      solver: 'calculix',
      study: false,
      correction: 'bridge',
      points: { x: 0, y: 0, x2: 10, y2: 10, width: 8, radius: 20, amount: 2 },
      contourTolerance: 0.1,
      protectedZones: [],
      proposal: null,
      livePreview: null,
      quantityDraft: null,
      proportions: null,
      parsedIssue: null,
      setConfig: () => {},
      setUnsaved: () => {},
      setError: (e) => {
        lastError = e;
      },
      setMessages: () => {},
      setRecoveryPath: () => {},
      setMode: () => {},
      setView: () => {},
      setRunChoice: () => {},
      setCorrection: () => {},
      setPoints: () => {},
      setProposal: () => {},
      setShowProposal: () => {},
      setLivePreview: () => {},
      setFinding: () => {},
      setCorrectionsOpen: () => {},
      setMotifsOpen: () => {},
      setFramingOpen: () => {},
      setImportPreviewOpen: () => {},
      setVariantDialog: () => {},
    },
    {
      projectsFolder: folder,
      setProjectsFolder: (v) => {
        folder = v;
      },
      drafts: [],
      setDrafts: () => {},
      preparations: [],
      setPreparations: () => {},
      unreadableCreations: [],
      setUnreadableCreations: () => {},
      pendingImport,
    },
    {
      open: async (opts) => (opts?.directory ? '/home/user/MesProjets' : '/tmp/bambou.svg'),
      saveDialog: async () => null,
      documentsDir: async () => {
        throw new Error('Dossier Documents introuvable.');
      },
      loadDemoProject: async () => ({}),
      preferencesStorage: {
        getItem: (k) => store.get(k) ?? null,
        setItem: (k, v) => store.set(k, v),
        removeItem: (k) => store.delete(k),
      },
    },
  );

  // First import fails because Documents is missing, keeping /tmp/bambou.svg pending.
  assert.equal(await actions.create(), false);
  assert.match(lastError, /Dossier Documents introuvable/);
  assert.equal(calls.length, 0);

  // Choosing a folder retries the pending import directly without re-asking for the source file.
  await actions.chooseProjectsFolder(true);
  assert.equal(folder, '/home/user/MesProjets');
  assert.equal(calls.length, 1);
  assert.equal(calls[0].operation, 'new_project');
  assert.equal(calls[0].source, '/tmp/bambou.svg');
  assert.ok(calls[0].path.startsWith('/home/user/MesProjets/'));
});

test('A4: Alt+3 works from a closed select, but never fires inside a dialog, open listbox or text input', () => {
  const ctx = { active: true, dialogOpen: false, palette: false, motifsOpen: false, hasProject: true };
  const closedSelect = { tagName: 'SELECT', getAttribute: () => null, closest: () => null };
  assert.equal(
    shellShortcut({ key: '3', altKey: true, ctrlKey: false, metaKey: false, target: closedSelect }, ctx),
    'dossier',
  );

  const openSelect = { tagName: 'SELECT', getAttribute: (a) => (a === 'aria-expanded' ? 'true' : null), closest: () => null };
  assert.equal(
    shellShortcut({ key: '3', altKey: true, ctrlKey: false, metaKey: false, target: openSelect }, ctx),
    null,
  );

  const insideListbox = {
    tagName: 'DIV',
    getAttribute: () => null,
    closest: (sel) => (sel.includes('listbox') ? {} : null),
  };
  assert.equal(
    shellShortcut({ key: '3', altKey: true, ctrlKey: false, metaKey: false, target: insideListbox }, ctx),
    null,
  );

  const textInput = { tagName: 'INPUT', getAttribute: () => null, closest: () => null };
  assert.equal(
    shellShortcut({ key: '3', altKey: true, ctrlKey: false, metaKey: false, target: textInput }, ctx),
    null,
  );

  const previousElement = globalThis.Element;
  try {
    globalThis.Element = class {
      tagName = 'SELECT';
      getAttribute() {
        return null;
      }
      closest(sel) {
        return sel.includes('dialog') ? {} : null;
      }
    };
    assert.equal(
      shellShortcut({ key: '3', altKey: true, ctrlKey: false, metaKey: false, target: new Element() }, ctx),
      null,
    );
  } finally {
    if (previousElement === undefined) delete globalThis.Element;
    else globalThis.Element = previousElement;
  }
});
