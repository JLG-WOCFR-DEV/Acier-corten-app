// macOS and Windows volumes are usually case-insensitive. There, `./ViewSheet` can resolve to
// `viewSheet.ts` instead of `ViewSheet.tsx`, so two script modules whose names differ only in
// casing break the build there while Linux stays green.
import assert from 'node:assert/strict';
import { readdirSync } from 'node:fs';
import { join, relative } from 'node:path';
import test from 'node:test';

const root = new URL('../src/', import.meta.url).pathname;
const script = /\.(ts|tsx|mts|js|jsx|mjs)$/;

function modules(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return modules(path);
    return script.test(entry.name) && !entry.name.endsWith('.d.ts') ? [relative(root, path)] : [];
  });
}

test('no two source modules differ only in casing', () => {
  const seen = new Map();
  const clashes = [];
  for (const path of modules(root)) {
    const key = path.replace(script, '').toLowerCase();
    const other = seen.get(key);
    if (other && other.replace(script, '') !== path.replace(script, '')) clashes.push(`${other} / ${path}`);
    else seen.set(key, path);
  }
  assert.deepEqual(clashes, []);
});
