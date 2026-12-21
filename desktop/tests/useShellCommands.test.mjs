import './sourceLoader.mjs';
import assert from 'node:assert/strict';
const { test } = await import('node:test');
const { shellShortcut, runShellCommand } = await import('../src/hooks/useShellCommands.ts');
const { isTypingTarget } = await import('../src/commands.ts');
const context = { active: true, dialogOpen: false, palette: false, motifsOpen: true, hasProject: true };
const event = (key, overrides = {}) => ({
  key,
  altKey: false,
  ctrlKey: false,
  metaKey: false,
  target: null,
  ...overrides,
});
test('Ctrl and Command K toggle the palette, including from a text input', () => {
  for (const modifier of ['ctrlKey', 'metaKey'])
    assert.equal(
      shellShortcut(event('K', { [modifier]: true, target: { tagName: 'INPUT' } }), context),
      'toggle-palette',
    );
  assert.equal(shellShortcut(event('k'), context), null);
});
test('Alt 1 through 4 navigate only with an open project and no competing keyboard owner', () => {
  for (const [key, target] of [
    ['1', 'motif'],
    ['2', 'cutting'],
    ['3', 'dossier'],
    ['4', 'variants'],
  ]) {
    const press = event(key, { altKey: true });
    assert.equal(shellShortcut(press, context), target);
    for (const override of [{ active: false }, { dialogOpen: true }, { palette: true }, { hasProject: false }])
      assert.equal(shellShortcut(press, { ...context, ...override }), null);
    for (const modifier of ['ctrlKey', 'metaKey'])
      assert.equal(shellShortcut({ ...press, [modifier]: true }, context), null);
  }
});
test('Escape closes the palette before the gallery, and keeps an empty library open', () => {
  assert.equal(shellShortcut(event('Escape'), { ...context, palette: true }), 'close-palette');
  assert.equal(shellShortcut(event('Escape'), context), 'close-gallery');
  assert.equal(shellShortcut(event('Escape'), { ...context, hasProject: false }), null);
  assert.equal(shellShortcut(event('Escape'), { ...context, motifsOpen: false }), null);
});
test('typing and dialog targets retain the keyboard and diagnostic shortcuts need no project', () => {
  for (const target of [
    { tagName: 'INPUT' },
    { tagName: 'TEXTAREA' },
    { isContentEditable: true },
  ]) {
    assert.equal(isTypingTarget(target), true);
    assert.equal(shellShortcut(event('1', { altKey: true, target }), context), null);
  }
  // A4: a closed <select> keeps predictable Alt+1..4 step navigation; an open dropdown blocks it.
  assert.equal(isTypingTarget({ tagName: 'SELECT' }), true);
  assert.equal(shellShortcut(event('3', { altKey: true, target: { tagName: 'SELECT' } }), context), 'dossier');
  assert.equal(
    shellShortcut(
      event('3', { altKey: true, target: { tagName: 'SELECT', getAttribute: (a) => (a === 'aria-expanded' ? 'true' : null) } }),
      context,
    ),
    null,
  );
  for (const target of [null, {}, { tagName: 'BUTTON' }]) assert.equal(isTypingTarget(target), false);
  // The production predicate uses instanceof Element; install only that browser capability.
  const previous = globalThis.Element;
  try {
    globalThis.Element = class {
      closest(selector) {
        assert.equal(selector, 'dialog,[role="dialog"]');
        return {};
      }
    };
    assert.equal(shellShortcut(event('1', { altKey: true, target: new Element() }), context), null);
  } finally {
    if (previous === undefined) delete globalThis.Element;
    else globalThis.Element = previous;
  }
  assert.equal(shellShortcut(event('d', { altKey: true }), { ...context, hasProject: false }), 'toggle-debug');
});
function fixture(overrides = {}) {
  const calls = [],
    state = {},
    actions = {};
  for (const method of [
    'exportCuttingPackage',
    'showLibrary',
    'create',
    'openProject',
    'exportReview',
    'backupProject',
    'restoreProject',
    'analyze',
    'save',
    'calculate',
  ])
    actions[method] = () => calls.push(method);
  actions.requireSaved = () => true;
  const input = { ...context, data: {}, native: true, busy: false, actions, goStep: (value) => (state.step = value) };
  for (const name of [
    'MotifsOpen',
    'Mode',
    'View',
    'Error',
    'DebugOpen',
    'CapOpen',
    'WorkshopOpen',
    'SiteOpen',
    'CuttingOpen',
    'VariantDialog',
  ])
    input['set' + name] = (value) => (state[name] = value);
  Object.assign(input, overrides);
  return { calls, state, run: (id) => runShellCommand(id, input, () => (state.palette = true)) };
}
test('palette commands share action dispatch and the expected results/mechanics/variants views', () => {
  const f = fixture();
  for (const [id, action] of [
    ['analyze', 'analyze'],
    ['save-config', 'save'],
    ['calculate', 'calculate'],
    ['backup-project', 'backupProject'],
    ['restore-project', 'restoreProject'],
    ['import-file', 'create'],
    ['open-project', 'openProject'],
    ['export-cutting-package', 'exportCuttingPackage'],
  ]) {
    f.run(id);
    assert.equal(f.calls.at(-1), action);
  }
  f.run('go-results');
  assert.equal(f.state.Mode, 'results');
  assert.equal(f.state.View, '3d');
  f.run('go-mechanics');
  assert.equal(f.state.Mode, 'mechanics');
  assert.equal(f.state.View, '2d');
  f.run('go-variants');
  assert.equal(f.state.Mode, 'variants');
  f.run('go-cutting');
  assert.equal(f.state.step, 'cutting');
  f.run('commands');
  assert.equal(f.state.palette, true);
});
test('dialog commands enforce busy/native/saved conditions at dispatch', () => {
  const preview = fixture({ native: false });
  preview.run('workshop-profile');
  assert.equal(preview.state.WorkshopOpen, undefined);
  preview.run('site-mounting');
  assert.equal(preview.state.SiteOpen, true);
  const busy = fixture({ busy: true });
  for (const id of ['workshop-profile', 'site-mounting', 'cutting-prompt', 'duplicate-project']) busy.run(id);
  assert.deepEqual(busy.state, {});
  const refused = fixture({ actions: { requireSaved: () => false } });
  refused.run('duplicate-project');
  assert.deepEqual(refused.state, {});
});
