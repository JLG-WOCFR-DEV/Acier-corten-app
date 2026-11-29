// Use the installed compiler for TSX and Vite's extensionless source imports.
// Only asset URLs/globs and CSS are adapted; application functions run unchanged.
import { registerHooks, stripTypeScriptTypes } from 'node:module';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { transformSync } from 'rolldown/utils';
const sourceRoot = new URL('../src/', import.meta.url).href;
registerHooks({
  resolve(specifier, context, next) {
    if (specifier.startsWith('.') && context.parentURL?.startsWith(sourceRoot)) {
      const url = new URL(specifier, context.parentURL);
      for (const extension of ['.ts', '.tsx', '.json']) {
        if (existsSync(fileURLToPath(url) + extension)) return next(url.href + extension, context);
      }
    }
    return next(specifier, context);
  },
  load(url, context, next) {
    if (url.endsWith('.json?url&no-inline')) {
      const content=readFileSync(new URL(url),'utf8');
      return {format:'module',source:'export default '+JSON.stringify('data:application/json,'+encodeURIComponent(content)),shortCircuit:true};
    }
    if (url.endsWith('.css')) return { format: 'module', source: '', shortCircuit: true };
    if (url.endsWith('.json'))
      return {
        format: 'module',
        source: 'export default ' + readFileSync(new URL(url), 'utf8'),
        shortCircuit: true,
      };
    if (url.startsWith(sourceRoot) && /\.tsx?$/.test(url)) {
      let source = readFileSync(new URL(url), 'utf8');
      if (url.endsWith('/motifLibrary.ts')) {
        const directory = new URL('../../src/oxypanel/data/motifs/sources/', sourceRoot);
        const assets = Object.fromEntries(
          readdirSync(directory).map((name) => ['../../src/oxypanel/data/motifs/sources/' + name, '/assets/' + name]),
        );
        source = 'import.meta.glob = () => (' + JSON.stringify(assets) + ');\n' + source;
      }
      return {
        format: 'module',
        shortCircuit: true,
        source: url.endsWith('.tsx')
          ? transformSync(fileURLToPath(url), source, { jsx: { runtime: 'automatic' } }).code
          : stripTypeScriptTypes(source, { mode: 'strip' }),
      };
    }
    return next(url, context);
  },
});
