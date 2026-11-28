import { readFileSync, readdirSync } from 'node:fs';
import { dirname, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { API } from 'typescript/unstable/sync';
import { SyntaxKind as K } from 'typescript/unstable/ast';

const adapters = {
  'src/services/nativeWorker.ts': ['@tauri-apps/api/core', '@tauri-apps/api/event'],
  'src/services/desktopService.ts': [
    '@tauri-apps/api/core',
    '@tauri-apps/api/webview',
    '@tauri-apps/api/path',
    '@tauri-apps/plugin-dialog',
  ],
};
const capabilities = {
  fetch: [
    'src/services/demoResources.ts',
    'src/services/materialAssets.ts',
    'src/services/selfWeightResources.ts',
    'src/services/nonlinearWeightService.ts',
  ],
  localStorage: ['src/services/preferencesStore.ts'],
  sessionStorage: [],
  indexedDB: [],
  XMLHttpRequest: [],
  WebSocket: [],
  Worker: ['src/services/nonlinearWeightService.ts'],
  SharedWorker: [],
  FileReader: [],
  'navigator.clipboard': ['src/services/browserFiles.ts'],
  'navigator.storage': [],
  'URL.createObjectURL': ['src/services/browserFiles.ts'],
  'URL.revokeObjectURL': ['src/services/browserFiles.ts'],
};
const roots = new Set(['window', 'globalThis', 'self']);
const globalNames = new Set([
  ...roots,
  ...Object.keys(capabilities).map((key) => key.split('.')[0]),
  'eval',
  'Function',
]);
function files(directory) {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = resolve(directory, entry.name);
    return entry.isDirectory() ? files(path) : /\.(?:[cm]?[jt]sx?)$/.test(entry.name) ? [path] : [];
  });
}
function unwrap(node) {
  while (
    node &&
    [K.ParenthesizedExpression, K.AsExpression, K.TypeAssertion, K.NonNullExpression, K.SatisfiesExpression].includes(
      node.kind,
    )
  )
    node = node.expression;
  return node;
}
function literal(node) {
  node = unwrap(node);
  if (!node) return null;
  if ([K.StringLiteral, K.NoSubstitutionTemplateLiteral].includes(node.kind)) return node.text;
  if (node.kind === K.BinaryExpression && node.operatorToken.kind === K.PlusToken) {
    const left = literal(node.left),
      right = literal(node.right);
    if (left !== null && right !== null) return left + right;
  }
  return null;
}

/** Compiler AST and symbol origins: comments, strings and local names are not I/O. */
export function inspectServiceBoundaries(desktopDirectory) {
  const root = resolve(desktopDirectory),
    config = resolve(root, 'tsconfig.json');
  const api = new API({ cwd: root });
  let snapshot;
  const violations = [],
    visited = [];
  try {
    const settings = api.parseConfigFile(config).options;
    if (settings.strict !== true)
      violations.push({
        file: 'tsconfig.json',
        line: 1,
        rule: 'strict-services',
        message: 'compilerOptions.strict doit rester true.',
      });
    for (const option of [
      'noImplicitAny',
      'noImplicitThis',
      'strictNullChecks',
      'strictFunctionTypes',
      'strictBindCallApply',
      'strictPropertyInitialization',
      'alwaysStrict',
      'useUnknownInCatchVariables',
    ])
      if (settings[option] === false)
        violations.push({
          file: 'tsconfig.json',
          line: 1,
          rule: 'strict-services',
          message: `${option} ne doit pas désactiver le typage strict.`,
        });
    snapshot = api.updateSnapshot({ openProject: config });
    const project = snapshot.getProject(config);
    if (!project) throw Error('Projet TypeScript absent du contrôle des services.');
    for (const filename of files(resolve(root, 'src'))) {
      const file = relative(root, filename).replaceAll('\\', '/'),
        source = project.program.getSourceFile(filename);
      if (!source) {
        violations.push({
          file,
          line: 1,
          rule: 'unparsed-source',
          message: 'Ce fichier de production doit être inclus dans le projet TypeScript.',
        });
        continue;
      }
      visited.push(file);
      const add = (node, rule, message) => {
        const line = source.text.slice(0, node.getStart(source)).split('\n').length;
        if (!violations.some((value) => value.file === file && value.line === line && value.rule === rule))
          violations.push({ file, line, rule, message });
      };
      function symbol(node) {
        return project.checker.getSymbolAtLocation(node);
      }
      function nativeInvoke(expression, seen = new Set()) {
        const node = unwrap(expression);
        if (!node || seen.has(node)) return false;
        seen.add(node);
        const reference = node.kind === K.PropertyAccessExpression ? node.name : node;
        return (symbol(reference)?.declarations ?? []).some((handle) => {
          const declaration = handle.resolve(project);
          if (declaration?.kind === K.VariableDeclaration) return nativeInvoke(declaration.initializer, seen);
          if (declaration?.kind === K.ImportSpecifier) {
            const imported = (declaration.propertyName ?? declaration.name).getText();
            let parent = declaration.parent;
            while (parent && parent.kind !== K.ImportDeclaration) parent = parent.parent;
            return imported === 'invoke' && literal(parent?.moduleSpecifier) === '@tauri-apps/api/core';
          }
          return /\/\@tauri-apps\/api\/core\.d\.ts$/.test(handle.path) && declaration?.name?.getText() === 'invoke';
        });
      }
      function paths(expression, seen = new Set()) {
        const node = unwrap(expression);
        if (!node || seen.has(node)) return [];
        seen.add(node);
        if (node.kind === K.Identifier) {
          const name = node.getText(source),
            value = symbol(node);
          if (
            globalNames.has(name) &&
            (!value ||
              value.declarations.length === 0 ||
              value.declarations.every((decl) => /\/lib\.[^/]+\.d\.ts$/.test(decl.path)))
          )
            return [name];
          return (value?.declarations ?? []).flatMap((handle) => {
            const declaration = handle.resolve(project);
            if (declaration?.kind === K.VariableDeclaration) return paths(declaration.initializer, new Set(seen));
            if (declaration?.kind === K.BindingElement && declaration.parent?.kind === K.ObjectBindingPattern) {
              const parent = declaration.parent.parent;
              const key = declaration.propertyName
                ? declaration.propertyName.getText(source).replace(/^['"]|['"]$/g, '')
                : declaration.name.getText(source);
              return paths(parent?.initializer, new Set(seen)).map((base) => `${base}.${key}`);
            }
            return [];
          });
        }
        if ([K.PropertyAccessExpression, K.ElementAccessExpression].includes(node.kind)) {
          const key =
            node.kind === K.PropertyAccessExpression ? node.name.getText(source) : literal(node.argumentExpression);
          const bases = paths(node.expression, new Set(seen));
          if (key === null && bases.some((base) => roots.has(base)))
            add(node, 'dynamic-global', 'Un accès global calculé doit passer par un adaptateur explicite.');
          return key === null ? [] : bases.map((base) => `${base}.${key}`);
        }
        return [];
      }
      function moduleAccess(node, specifier, reexport = false) {
        const name = literal(specifier);
        if (name === null) {
          add(node, 'dynamic-module', 'Les imports dynamiques doivent utiliser un chemin littéral contrôlable.');
          return;
        }
        if (name.startsWith('@tauri-apps/') && (reexport || !(adapters[file] ?? []).includes(name)))
          add(node, 'native-import', 'Importer le service Effect, pas le SDK natif ou sa réexportation.');
        if (name.startsWith('node:'))
          add(node, 'node-production-import', 'Les accès Node ne font pas partie du frontend de production.');
      }
      function walk(node) {
        if (node.kind === K.ImportDeclaration) moduleAccess(node, node.moduleSpecifier);
        if (node.kind === K.ExportDeclaration && node.moduleSpecifier) moduleAccess(node, node.moduleSpecifier, true);
        if (node.kind === K.ImportEqualsDeclaration && node.moduleReference?.expression)
          moduleAccess(node, node.moduleReference.expression);
        if (
          node.kind === K.CallExpression &&
          (node.expression.kind === K.ImportKeyword || node.expression.getText(source) === 'require')
        )
          moduleAccess(node, node.arguments[0]);
        if ([K.Identifier, K.PropertyAccessExpression, K.ElementAccessExpression].includes(node.kind)) {
          for (let path of paths(node)) {
            while (roots.has(path.split('.')[0]) && path.includes('.')) path = path.slice(path.indexOf('.') + 1);
            for (const [capability, allowed] of Object.entries(capabilities))
              if ((path === capability || path.startsWith(capability + '.')) && !allowed.includes(file))
                add(node, 'direct-io', `${capability} doit passer par son service Effect.`);
            if (['eval', 'Function'].includes(path))
              add(node, 'dynamic-code', 'Le code dynamique empêche le contrôle des frontières.');
          }
          const property =
            node.kind === K.PropertyAccessExpression
              ? node.name
              : node.kind === K.ElementAccessExpression
                ? node.argumentExpression
                : null;
          if (property) {
            const declarations = symbol(property)?.declarations ?? [];
            const method = node.kind === K.PropertyAccessExpression ? node.name.getText(source) : literal(property);
            const owners = declarations
              .filter((decl) => /\/lib\.dom\.d\.ts$/.test(decl.path))
              .map((decl) => decl.resolve(project)?.parent?.name?.getText());
            if (
              ['text', 'arrayBuffer', 'bytes', 'stream'].includes(method) &&
              owners.some((owner) => ['Blob', 'File', 'Response', 'Body'].includes(owner))
            ) {
              // A response body belongs to the adapter declared for fetch that received it.
              const allowed = owners.some((owner) => ['Blob', 'File'].includes(owner))
                ? ['src/services/browserFiles.ts']
                : capabilities.fetch;
              if (!allowed.includes(file))
                add(node, 'direct-file-read', 'Lire le contenu à travers le service de fichiers ou de ressources.');
            }
            if (
              method === 'download' &&
              owners.includes('HTMLAnchorElement') &&
              file !== 'src/services/browserFiles.ts'
            )
              add(
                node,
                'direct-download',
                'Le téléchargement et sa durée de vie appartiennent au service de fichiers.',
              );
          }
        }
        if (file.startsWith('src/services/') && node.kind === K.AnyKeyword)
          add(node, 'service-any', 'Utiliser unknown puis le schéma attendu dans les services.');
        if (
          file.startsWith('src/services/') &&
          [K.AsExpression, K.TypeAssertion].includes(node.kind) &&
          node.type.kind === K.AnyKeyword
        )
          add(node, 'unchecked-service-cast', 'Une assertion any ne valide pas une réponse.');
        if (
          node.kind === K.CallExpression &&
          (node.expression.getText(source) === 'invoke' || nativeInvoke(node.expression)) &&
          node.typeArguments?.some((type) => type.kind !== K.UnknownKeyword)
        )
          add(node, 'unchecked-native-response', 'La réponse native entre comme unknown avant décodage.');
        node.forEachChild((child) => {
          walk(child);
        });
      }
      walk(source);
    }
    return { passed: violations.length === 0, files_checked: visited.length, files: visited, violations };
  } finally {
    snapshot?.dispose();
    api.close();
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const result = inspectServiceBoundaries(process.argv[2] ?? resolve(dirname(fileURLToPath(import.meta.url)), '..'));
    for (const issue of result.violations)
      process.stderr.write(`${issue.file}:${issue.line} [${issue.rule}] ${issue.message}\n`);
    process.stdout.write(JSON.stringify(result) + '\n');
    process.exitCode = result.passed ? 0 : 1;
  } catch (error) {
    process.stderr.write(`Contrôle des services impossible : ${error.message}\n`);
    process.exitCode = 1;
  }
}
