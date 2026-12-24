import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { decimals, number } from '../src/workbench/display.ts';

test('significant digits and decimals are two different things', () => {
  assert.equal(number(24.27, 3), '24,3');
  assert.equal(decimals(24.27, 1), '24,3');
  assert.equal(decimals(1234.6, 0).replace(/\s/g, ' '), '1 235');
  assert.equal(decimals(Number.NaN, 1), '—');
  assert.throws(() => number(5, 0), RangeError);
});

test('no view asks for zero or one significant digit', () => {
  const root = fileURLToPath(new URL('../src/', import.meta.url));
  const files = readdirSync(root, { recursive: true }).filter((name) => /\.tsx?$/.test(name));
  assert.ok(files.length > 100);
  const wrong = files.filter((name) =>
    /(?<![\w.])number\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*, [01]\)/.test(readFileSync(join(root, name), 'utf8')),
  );
  assert.deepEqual(wrong, []);
});
