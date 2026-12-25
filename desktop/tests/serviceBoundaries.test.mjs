import { test } from 'node:test';
import assert from 'node:assert/strict';
import { copyFileSync, mkdtempSync, mkdirSync, writeFileSync, rmSync, readFileSync, readdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync, spawnSync } from 'node:child_process';
import { inspectServiceBoundaries } from '../scripts/check-service-boundaries.mjs';
import { checkWorkerOperations } from '../scripts/check-worker-operations.mjs';
const desktop = fileURLToPath(new URL('../', import.meta.url));
const repo = resolve(desktop, '..'),
  python = process.env.ACIER_CORTEN_BASE_PYTHON ?? join(repo, '.venv/bin/python');
function fixture(files, options = {}) {
  const root = mkdtempSync(join(tmpdir(), 'acier-boundary-witness-'));
  writeFileSync(
    join(root, 'tsconfig.json'),
    JSON.stringify({
      compilerOptions: { target: 'ES2022', module: 'ESNext', strict: true, noEmit: true, ...options },
      include: ['src/**/*'],
    }),
  );
  for (const [name, text] of Object.entries(files)) {
    mkdirSync(join(root, name, '..'), { recursive: true });
    writeFileSync(join(root, name), text);
  }
  return { root, dispose: () => rmSync(root, { recursive: true, force: true }) };
}

test('production AST scan accepts only declared adapters and keeps services strict', () => {
  const result = inspectServiceBoundaries(desktop);
  assert.equal(result.passed, true, JSON.stringify(result.violations));
  assert.ok(result.files_checked >= 128);
});

test('native imports, aliases, reexports, dynamic imports and new arbitrary adapters are rejected', () => {
  const f = fixture({
    'src/Component.tsx': "import {invoke as send} from '@tauri-apps/api/core'; send('request');",
    'src/Other.ts':
      "export * from '@tauri-apps/plugin-dialog';\nimport('@tauri-apps/api/event');\nconst target='@tauri-apps/api/core'; import(target);",
    'src/services/unreviewed.ts': "import {invoke} from '@tauri-apps/api/core';",
  });
  try {
    const result = inspectServiceBoundaries(f.root);
    assert.equal(result.passed, false);
    assert.equal(result.violations.filter((v) => v.rule === 'native-import').length, 4);
    assert.ok(result.violations.some((v) => v.rule === 'dynamic-module'));
  } finally {
    f.dispose();
  }
});

test('storage/fetch aliases, computed globals, clipboard, object URLs and browser file methods cannot bypass services', () => {
  const f = fixture({
    'src/Bad.ts': `const globals=globalThis; const store=globals['local'+'Storage']; store.getItem('draft');
 const {fetch:read}=window; read('/x'); globalThis.window.localStorage.clear();
 navigator.clipboard.writeText('x'); URL.createObjectURL(new Blob(['x']));
 const file=new File(['x'],'name'); const text=file.text; text();
 const link=document.createElement('a'); link.download='file.json';
 const key=String(Date.now()); window[key];`,
  });
  try {
    const result = inspectServiceBoundaries(f.root);
    assert.equal(result.passed, false);
    for (const rule of ['direct-io', 'direct-file-read', 'direct-download', 'dynamic-global'])
      assert.ok(
        result.violations.some((v) => v.rule === rule),
        rule,
      );
  } finally {
    f.dispose();
  }
});

test('comments, source strings, local fetch functions and transport listener forwarding are allowed', () => {
  const f = fixture({
    'src/Good.ts': `export {};
// localStorage.getItem('comment'); import('@tauri-apps/api/core')
 const example="fetch('/documentation')";const fetch=(text:string)=>text; fetch(example);
 const data={localStorage:'domain value'}; data.localStorage;
 interface Transport {listen:(receive:(value:unknown)=>void)=>void}
 const receive=(transport:Transport)=>transport.listen(value=>console.log(value));`,
  });
  try {
    const result = inspectServiceBoundaries(f.root);
    assert.equal(result.passed, true, JSON.stringify(result.violations));
  } finally {
    f.dispose();
  }
});

test('weakening compiler strictness, introducing service any, or leaving production JS unparsed fails the gate', () => {
  const f = fixture(
    {
      'src/services/Bad.ts': 'export const unchecked=(input:any)=>input as any;',
      'src/Bypass.js': 'window.localStorage.clear();',
    },
    { noImplicitAny: false },
  );
  try {
    const result = inspectServiceBoundaries(f.root);
    for (const rule of ['strict-services', 'service-any', 'unchecked-service-cast', 'unparsed-source'])
      assert.ok(
        result.violations.some((v) => v.rule === rule),
        rule,
      );
  } finally {
    f.dispose();
  }
});

test('a forbidden import witness produces a failing CLI exit without changing production source', () => {
  const f = fixture({ 'src/Witness.ts': "import {open} from '@tauri-apps/plugin-dialog';" });
  try {
    const result = spawnSync(process.execPath, [join(desktop, 'scripts/check-service-boundaries.mjs'), f.root], {
      encoding: 'utf8',
    });
    assert.equal(result.status, 1);
    assert.match(result.stderr, /native-import/);
    assert.equal(JSON.parse(result.stdout).passed, false);
  } finally {
    f.dispose();
  }
});

test('even an allowed native adapter cannot assert a successful response through an invoke alias', () => {
  const f = fixture({
    'src/services/desktopService.ts':
      "import {invoke as send} from '@tauri-apps/api/core';\nconst ask=send; ask<{success:true}>('runtime_identity');",
  });
  try {
    const result = inspectServiceBoundaries(f.root);
    assert.ok(result.violations.some((issue) => issue.rule === 'unchecked-native-response'));
  } finally {
    f.dispose();
  }
});

test('live Python dispatch and request/response contracts match; new operations or dynamic routing fail closed', () => {
  const source = join(repo, 'src/oxypanel/desktop_worker.py');
  assert.equal(checkWorkerOperations(source, python).passed, true);
  const root = mkdtempSync(join(tmpdir(), 'acier-operation-witness-')),
    path = join(root, 'worker.py');
  // The declared operations are read beside the dispatcher.
  const domain = readFileSync(join(repo, 'src/oxypanel/workshop_operations.py'), 'utf8');
  try {
    copyFileSync(join(repo, 'src/oxypanel/operation_registry.py'), join(root, 'operation_registry.py'));
    for (const name of readdirSync(join(repo, 'src/oxypanel')).filter((name) => name.endsWith('_operations.py')))
      copyFileSync(join(repo, 'src/oxypanel', name), join(root, name));
    writeFileSync(
      path,
      readFileSync(source, 'utf8').replace(
        'raise InputError("Commande worker inconnue"',
        'if operation == "uncontracted_witness":\n        return {}\n    raise InputError("Commande worker inconnue"',
      ),
    );
    const result = checkWorkerOperations(path, python);
    assert.equal(result.passed, false);
    assert.deepEqual(result.missing_requests, ['uncontracted_witness']);
    assert.deepEqual(result.missing_responses, ['uncontracted_witness']);
    writeFileSync(path, readFileSync(source, 'utf8'));
    writeFileSync(
      join(root, 'workshop_operations.py'),
      domain + '\n\n@operation(writes=READS)\ndef declared_witness(request):\n    return {}\n',
    );
    const declared = checkWorkerOperations(path, python);
    assert.deepEqual(declared.missing_requests, ['declared_witness']);
    assert.deepEqual(declared.missing_responses, ['declared_witness']);
    assert.deepEqual(declared.obsolete_requests, []);
    rmSync(join(root, 'workshop_operations.py'));
    assert.throws(() => checkWorkerOperations(path, python), /workshop_operations/);
    writeFileSync(
      path,
      'def dispatch(request):\n    operation=request["operation"]\n    return handlers[operation](request)\n',
    );
    assert.throws(() => checkWorkerOperations(path, python), /Dynamic operation table/);
    assert.equal(
      JSON.parse(
        execFileSync(python, ['-I', join(desktop, 'scripts/worker-operation-inventory.py'), source], {
          encoding: 'utf8',
        }),
      ).execution,
      false,
    );
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});
